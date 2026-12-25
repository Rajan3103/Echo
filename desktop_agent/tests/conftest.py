import os
from unittest.mock import create_autospec

import pytest

from agent import assembly  # noqa: F401 - registers the tools
from agent.apps import AppCatalog
from agent.google_api import Calendar, Gmail
from agent.memory import Memory
from agent.registry import Agent, Context
from agent.search import WebSearch
from agent.services import Services
from agent.spotify import Spotify
from agent.windows import Window, WindowsOS

NOTEPAD = Window(1, "notes.txt - Notepad", "Notepad.exe", "Notepad")
CHROME = Window(2, "Inbox - Google Chrome", "chrome.exe", "Chrome_WidgetWin_1")
CHROME_2 = Window(3, "News - Google Chrome", "chrome.exe", "Chrome_WidgetWin_1")
TERMINAL = Window(4, "PowerShell", "WindowsTerminal.exe", "CASCADIA_HOSTING_WINDOW_CLASS")


@pytest.fixture(autouse=True)
def no_real_launches(monkeypatch):
    """Safety net: no test may open anything for real."""
    def blocked(*args, **kwargs):
        raise AssertionError(f"a test tried to really open {args}")
    monkeypatch.setattr(os, "startfile", blocked)


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / "Documents"
    folder.mkdir()
    return folder


@pytest.fixture
def fake_os(home):
    fake = create_autospec(WindowsOS, instance=True, spec_set=True)
    fake.user_folders.return_value = [home]
    fake.pictures_folder.return_value = home
    fake.list_windows.return_value = [CHROME, NOTEPAD, CHROME_2, TERMINAL]
    fake.wait_until_closed.return_value = []
    fake.get_volume.return_value = (50, False)
    fake.get_brightness.return_value = 50
    fake.focus_window.return_value = True
    fake.foreground_window.return_value = NOTEPAD
    fake.type_text.side_effect = lambda text, still_allowed: len(text) if still_allowed() else 0
    return fake


@pytest.fixture
def catalog():
    return AppCatalog.load()


@pytest.fixture
def services(tmp_path):
    """Real memory in a temporary file, and online services that do nothing."""
    fake = {name: create_autospec(kind, instance=True, spec_set=True) for name, kind in (
        ("search", WebSearch), ("calendar", Calendar), ("gmail", Gmail), ("spotify", Spotify))}
    return Services(memory=Memory(tmp_path / "echo.db"), **fake)


@pytest.fixture
def agent(fake_os, catalog, services):
    return Agent(Context(fake_os, catalog, services))


@pytest.fixture
def yes_agent(agent):
    """An agent whose user confirms everything."""
    agent.ask = lambda action, seconds, stop: "yes"
    return agent
