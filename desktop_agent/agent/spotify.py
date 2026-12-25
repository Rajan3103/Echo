"""Spotify playback through the official Web API. Needs Spotify Premium."""
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from .errors import AgentError
from .oauth import Account, Provider

_READ, _CONTROL = "user-read-playback-state", "user-modify-playback-state"
SPOTIFY = Provider("spotify", "Spotify", "spotify", "https://accounts.spotify.com/authorize",
                   "https://accounts.spotify.com/api/token", (_READ, _CONTROL))
KINDS = ("track", "album", "artist", "playlist")


@dataclass(frozen=True)
class Playing:
    title: str
    artist: str
    playing: bool


class Spotify:
    _URL = "https://api.spotify.com/v1"

    def __init__(self, account: Account):
        self.account = account

    def _call(self, method: str, path: str, scope: str, **options: Any) -> dict[str, Any]:
        response = self.account.request(method, self._URL + path, scope, **options)
        try:
            data = response.json() if response.content else {}
        except ValueError:
            data = {}  # some player commands answer with something else than JSON
        data = data if isinstance(data, dict) else {}
        if response.is_success:
            return data
        self._refuse(response, data.get("error"))

    @staticmethod
    def _refuse(response: httpx.Response, error: Any) -> None:
        reason, detail = (error.get("reason"), str(error.get("message", ""))[:200]) if isinstance(error, dict) else (None, "")
        if reason == "NO_ACTIVE_DEVICE" or response.status_code == 404:
            raise AgentError("Spotify isn't open on any device. Open Spotify first.")
        if reason == "PREMIUM_REQUIRED":
            raise AgentError("Spotify only allows this with a Premium account.")
        if response.status_code == 429:
            raise AgentError("Spotify wants fewer requests. Try again in a moment.")
        raise AgentError(f"Spotify reported an error (HTTP {response.status_code}). {detail}".strip())

    def now_playing(self) -> Optional[Playing]:
        data = self._call("GET", "/me/player", _READ)
        item = data.get("item")
        if not item:
            return None
        artists = ", ".join(a["name"] for a in item.get("artists", []))
        return Playing(item["name"], artists or (item.get("show") or {}).get("name", ""), bool(data.get("is_playing")))

    def _device(self) -> str:
        devices = [d for d in self._call("GET", "/me/player/devices", _READ).get("devices", [])
                   if d.get("id") and not d.get("is_restricted")]
        if not devices:
            raise AgentError("Spotify isn't open on any device. Open Spotify first.")
        # What is playing already, or else a computer
        return max(devices, key=lambda d: (bool(d.get("is_active")), d.get("type") == "Computer"))["id"]

    def play(self, query: str, kind: str) -> bool:
        """Plays the best match. Returns False if there is none."""
        found = self._call("GET", "/search", _READ, params={"q": query, "type": kind, "limit": 5})
        items = [i for i in (found.get(f"{kind}s") or {}).get("items", []) if i]
        if not items:
            return False
        uri = items[0]["uri"]
        self._call("PUT", "/me/player/play", _CONTROL, params={"device_id": self._device()},
                   json={"uris": [uri]} if kind == "track" else {"context_uri": uri})
        return True

    def control(self, action: str) -> None:
        method, path = {"pause": ("PUT", "/me/player/pause"), "resume": ("PUT", "/me/player/play"),
                        "next": ("POST", "/me/player/next"), "previous": ("POST", "/me/player/previous")}[action]
        self._call(method, path, _CONTROL, params={"device_id": self._device()})
