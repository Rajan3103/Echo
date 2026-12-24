"""The allowlist: friendly names mapped to launch targets that only apps.json can define."""
import difflib
import json
import re
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .errors import AgentError
from .safety import SHELL_PROCESSES, normalise_url

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "apps.json"


def _key(name: str) -> str:
    return " ".join(name.lower().split())


class App(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    aliases: list[str] = []
    # Exactly one launch target: a program registered under Windows "App Paths"
    # (or an absolute path), or the AppID shown by the PowerShell command Get-StartApps
    exe: Optional[str] = None
    aumid: Optional[str] = None
    # Which windows belong to the app, for closing and switching
    processes: list[str] = Field(min_length=1)
    window_class: Optional[str] = None
    # Store apps are shown by ApplicationFrameHost.exe, so they are recognised by title
    store_window_title: Optional[str] = None

    @field_validator("exe")
    @classmethod
    def _exe_is_a_program(cls, value):
        if value is not None and not re.fullmatch(r"([A-Za-z]:\\[^\"<>|*?]+\\)?[^\\/:\"<>|*?]+\.exe", value, re.IGNORECASE):
            raise ValueError("exe must be 'name.exe' or an absolute path to an .exe")
        return value

    @model_validator(mode="after")
    def _check(self):
        if (self.exe is None) == (self.aumid is None):
            raise ValueError(f"{self.name}: set exactly one of 'exe' and 'aumid'")
        programs = {p.lower() for p in self.processes}
        if self.exe:
            programs.add(self.exe.rsplit("\\", 1)[-1].lower())
        if programs & SHELL_PROCESSES:
            raise ValueError(f"{self.name}: shells and script hosts can't be allowlisted")
        return self

    def owns(self, window) -> bool:
        process = window.process.lower()
        if self.store_window_title and process == "applicationframehost.exe":
            return window.title == self.store_window_title
        if process not in {p.lower() for p in self.processes}:
            return False
        return self.window_class is None or window.class_name == self.window_class


class AppCatalog:
    def __init__(self, apps: list[App], websites: dict[str, str]):
        self.apps = apps
        self.websites = {_key(name): normalise_url(url) for name, url in websites.items()}
        self._by_name: dict[str, App] = {}
        for app in apps:
            for name in (app.name, *app.aliases):
                if _key(name) in self._by_name:
                    raise ValueError(f"'{name}' is used by two apps")
                self._by_name[_key(name)] = app

    @classmethod
    def load(cls, path: Path = DEFAULT_PATH) -> "AppCatalog":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls([App(**entry) for entry in data["apps"]], data.get("websites", {}))

    def find(self, name: str) -> Optional[App]:
        return self._by_name.get(_key(name))

    def get(self, name: str) -> App:
        app = self.find(name)
        if app is None:
            close = difflib.get_close_matches(_key(name), self._by_name, n=1)
            hint = f" Did you mean '{self._by_name[close[0]].name}'?" if close else ""
            raise AgentError(f"'{name}' isn't on the app allowlist.{hint}")
        return app

    def website(self, name: str) -> Optional[str]:
        return self.websites.get(_key(name))
