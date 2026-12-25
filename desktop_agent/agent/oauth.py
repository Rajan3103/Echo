"""OAuth sign-in for desktop apps: your own browser, PKCE, and a one-time answer to this laptop (RFC 8252)."""
import base64
import hashlib
import hmac
import secrets
import socket
import socketserver
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler
from typing import Any, Callable, Mapping, Optional
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from .errors import AgentError
from .paths import command
from .vault import Vault

SIGN_IN_SECONDS = 300


class NotSetUp(AgentError):
    """The integration has no sign-in or key. Never replaced by made-up data."""


@dataclass(frozen=True)
class Provider:
    name: str  # as in: python main.py --connect <name>
    title: str
    app: str  # which client ID it uses, 'google' or 'spotify'
    auth_url: str
    token_url: str
    scopes: tuple[str, ...]
    extra: Mapping[str, str] = field(default_factory=dict)


_PAGE = ("<!DOCTYPE html><meta charset=utf-8><title>Echo</title><body style='background:#0B101E;color:#f8fafc;"
         "font-family:Segoe UI;text-align:center;padding-top:20vh'><h1 style='color:#38bdf8'>Echo</h1><p>{}</p>")


class _Server(socketserver.TCPServer):
    allow_reuse_address = False

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)  # nobody else can share the port
        super().server_bind()

    def handle_error(self, request, client_address):
        pass  # a broken connection isn't an answer; keep waiting


def wait_for_answer(state: str, show: Callable[[str], None], cancel: threading.Event,
                    seconds: float = SIGN_IN_SECONDS) -> dict[str, str]:
    """Listens on 127.0.0.1 for the one request that carries our secret state. Everything else is refused.

    show gets the address to send the answer to, once the server is ready.
    """
    answer: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        timeout = 5

        def do_GET(self):
            parts = urlsplit(self.path)
            query = {key: values[0] for key, values in parse_qs(parts.query).items()}
            valid = (parts.path == "/callback" and self.headers.get("Host") == f"127.0.0.1:{port}"
                     and hmac.compare_digest(query.get("state", "").encode(), state.encode()))
            if valid and not answer:
                answer.update(query)
            page = _PAGE.format("You can close this tab and return to Echo." if valid else "This link isn't valid.")
            self.send_response(200 if valid else 403)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(page.encode())

        def log_message(self, *args):
            pass  # the address holds the sign-in code

    with _Server(("127.0.0.1", 0), Handler) as server:
        port = server.server_address[1]
        server.timeout = 0.2
        show(f"http://127.0.0.1:{port}/callback")
        deadline = time.monotonic() + seconds
        while not answer:
            if cancel.is_set():
                raise AgentError("The sign-in was cancelled.")
            if time.monotonic() > deadline:
                raise AgentError("The sign-in took too long. Please try again.")
            server.handle_request()
    return answer


def _problem(response: httpx.Response) -> tuple[str, str]:
    try:
        data = response.json()
        return str(data.get("error", "")), str(data.get("error_description", ""))[:200]
    except (ValueError, AttributeError):
        return "", ""


class Account:
    """One connected service. The refresh token is in the vault, the short-lived access token only in memory."""

    def __init__(self, provider: Provider, vault: Vault, http: httpx.Client):
        self.provider, self._vault, self._http = provider, vault, http
        self._lock = threading.RLock()
        self._access: Optional[str] = None
        self._expires = 0.0

    @property
    def connected(self) -> bool:
        return self._vault.get(self.provider.name) is not None

    def _app(self) -> dict[str, str]:
        app = self._vault.get(f"{self.provider.app}-app")
        if not app or not app.get("client_id"):
            raise NotSetUp(f"{self.provider.title} isn't set up: it needs a client ID first. See INTEGRATIONS.md.")
        return {key: app[key] for key in ("client_id", "client_secret") if app.get(key)}

    def _token_request(self, form: dict[str, str]) -> httpx.Response:
        try:
            return self._http.post(self.provider.token_url, data=form)
        except httpx.HTTPError:
            raise AgentError(f"I can't reach {self.provider.title} to sign in. Is the internet working?") from None

    def connect(self, open_url: Callable[[str], None], cancel: Optional[threading.Event] = None) -> None:
        app, verifier, state = self._app(), secrets.token_urlsafe(64), secrets.token_urlsafe(32)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        redirect = []

        def show(address: str) -> None:
            redirect.append(address)
            open_url(self.provider.auth_url + "?" + urlencode({
                "client_id": app["client_id"], "redirect_uri": address, "response_type": "code", "state": state,
                "scope": " ".join(self.provider.scopes), "code_challenge": challenge, "code_challenge_method": "S256",
                **self.provider.extra}))
        answer = wait_for_answer(state, show, cancel or threading.Event())
        if "code" not in answer:
            declined = answer.get("error") == "access_denied"
            raise AgentError(f"You declined the access to {self.provider.title}." if declined else
                             f"{self.provider.title} refused the sign-in: {answer.get('error', 'no reason given')[:100]}")
        response = self._token_request({**app, "grant_type": "authorization_code", "code": answer["code"],
                                        "redirect_uri": redirect[0], "code_verifier": verifier})
        if response.status_code != 200:
            raise AgentError(f"{self.provider.title} refused the sign-in: {' '.join(_problem(response)) or response.status_code}")
        data = response.json()
        if not data.get("refresh_token"):
            raise AgentError(f"{self.provider.title} gave no lasting access. Please try again.")
        scopes = str(data.get("scope") or " ".join(self.provider.scopes)).split()
        with self._lock:
            self._vault.set(self.provider.name, {"refresh_token": data["refresh_token"], "scopes": scopes})
            self._keep(data)

    def _keep(self, data: dict[str, Any]) -> None:
        self._access = data["access_token"]
        self._expires = time.monotonic() + float(data.get("expires_in", 3600)) - 60

    def forget(self) -> Optional[str]:
        """Removes the sign-in from this laptop and returns the token, so that it can be revoked."""
        with self._lock:
            saved = self._vault.get(self.provider.name)
            self._vault.delete(self.provider.name)
            self._access = None
            return saved and saved.get("refresh_token")

    def _token(self, scope: Optional[str]) -> str:
        with self._lock:
            saved = self._vault.get(self.provider.name)
            if not saved:
                raise NotSetUp(f"{self.provider.title} isn't set up. Connect it in Settings > Connections, or with: "
                               f"{command('--connect ' + self.provider.name)}")
            if scope and scope not in saved.get("scopes", []):
                raise NotSetUp(f"{self.provider.title} is connected, but you didn't allow this part of it. "
                               "Connect it again and tick every box.")
            if self._access and time.monotonic() < self._expires:
                return self._access
            response = self._token_request({**self._app(), "grant_type": "refresh_token",
                                            "refresh_token": saved["refresh_token"]})
            if response.status_code == 200:
                data = response.json()
                if data.get("refresh_token"):  # Spotify may replace it, and the old one then stops working
                    self._vault.set(self.provider.name, {**saved, "refresh_token": data["refresh_token"]})
                self._keep(data)
                return self._access
            error, detail = _problem(response)
            if error == "invalid_grant":
                self.forget()
                raise NotSetUp(f"The {self.provider.title} sign-in has expired or was withdrawn. Please connect it again.")
            raise AgentError(f"{self.provider.title} refused the sign-in: {error} {detail or response.status_code}".strip())

    def request(self, method: str, url: str, scope: Optional[str] = None, **options: Any) -> httpx.Response:
        """One signed request. Only repeated if the first was refused as not signed in, so nothing happens twice."""
        for attempt in (1, 2):
            token = self._token(scope)
            try:
                response = self._http.request(method, url, headers={"Authorization": f"Bearer {token}"}, **options)
            except httpx.ConnectError:
                raise AgentError(f"I can't reach {self.provider.title}. Is the internet working?") from None
            except httpx.HTTPError:
                if method == "GET":
                    raise AgentError(f"{self.provider.title} didn't answer.") from None
                raise AgentError(f"{self.provider.title} didn't answer, so it may or may not have worked. "
                                 "Please check before trying again.") from None
            if response.status_code != 401 or attempt == 2:
                return response
            with self._lock:
                self._access = None
        raise AssertionError
