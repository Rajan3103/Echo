"""Memory and the online services in one place, and connecting them."""
import os
import threading
from dataclasses import dataclass, replace
from typing import Any, Callable, Optional

import httpx

from . import gate, google_api, spotify
from .errors import AgentError
from .google_api import Calendar, Gmail
from .memory import Memory
from .oauth import Account
from .search import WebSearch
from .spotify import Spotify
from .vault import Vault, WindowsVault

ACCOUNTS = ("google_calendar", "gmail", "spotify")
TITLES = {"web_search": "Web search", "google_calendar": "Google Calendar", "gmail": "Gmail", "spotify": "Spotify"}
APPS = {"google_calendar": "google", "gmail": "google", "spotify": "spotify"}


@dataclass(frozen=True)
class Services:
    memory: Any
    search: Any
    calendar: Any
    gmail: Any
    spotify: Any

    def guarded(self, approved: Optional[gate.Risk], halted: Callable[[], bool]) -> "Services":
        """What tools get. The same second barrier as for Windows."""
        return replace(self, **{name: gate.Guard(getattr(self, name), approved, halted, *gate.SERVICE_METHODS[name])
                                for name in gate.SERVICE_METHODS})


class Connections:
    """Sets services up and removes them. Only you can: no tool reaches this."""

    def __init__(self, vault: Vault, http: httpx.Client, open_url: Callable[[str], None]):
        self._vault, self._http, self._open_url = vault, http, open_url
        self.search = WebSearch(vault, http)
        self.accounts = {p.name: Account(p, vault, http) for p in (google_api.CALENDAR, google_api.GMAIL, spotify.SPOTIFY)}

    def connected(self, name: str) -> bool:
        return self.search.connected if name == "web_search" else self.accounts[name].connected

    def missing(self) -> list[str]:
        return [title for name, title in TITLES.items() if not self.connected(name)]

    def client_id(self, app: str) -> str:
        return (self._vault.get(f"{app}-app") or {}).get("client_id", "")

    def save_app(self, app: str, client_id: str, client_secret: str = "") -> None:
        if not client_id.strip():
            raise AgentError("Enter the client ID first. INTEGRATIONS.md explains where to get it.")
        old = self._vault.get(f"{app}-app") or {}
        same = old.get("client_id") == client_id.strip()
        secret = client_secret.strip() or (old.get("client_secret", "") if same else "")
        self._vault.set(f"{app}-app", {"client_id": client_id.strip(), **({"client_secret": secret} if secret else {})})

    def connect(self, name: str, cancel: Optional[threading.Event] = None) -> None:
        self.accounts[name].connect(self._open_url, cancel)

    def disconnect(self, name: str) -> str:
        """Returns what else you may want to do."""
        if name == "web_search":
            self.search.forget()
            return "The key was removed from this laptop."
        token = self.accounts[name].forget()
        if name == "spotify":
            return "Removed from this laptop. You can also remove Echo at https://www.spotify.com/account/apps"
        if any(self.connected(other) for other in ("google_calendar", "gmail")):
            # Google withdraws access for the whole project, which would break the other one
            return "Removed from this laptop. Google itself forgets it once you disconnect the other Google service too."
        try:
            if token and self._http.post(google_api.REVOKE, data={"token": token}).is_success:
                return "Removed from this laptop, and withdrawn at Google."
        except httpx.HTTPError:
            pass
        return "Removed from this laptop. Also remove Echo at https://myaccount.google.com/connections"


def _open_in_browser(url: str) -> None:
    if not url.startswith("https://"):
        raise ValueError("not a web address")
    os.startfile(url)


def create_services() -> tuple[Services, Connections]:
    http = httpx.Client(timeout=15, follow_redirects=False)
    connections = Connections(WindowsVault(), http, _open_in_browser)
    accounts = connections.accounts
    return Services(Memory(), connections.search, Calendar(accounts["google_calendar"]), Gmail(accounts["gmail"]),
                    Spotify(accounts["spotify"])), connections
