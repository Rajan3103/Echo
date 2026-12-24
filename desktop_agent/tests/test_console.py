import threading
import time
from unittest.mock import Mock

import pytest

from agent import console, emergency
from agent.console import ConsoleConfirmation
from agent.emergency import parse_hotkey
from agent.errors import AgentError


class Keyboard:
    """Stands in for msvcrt. Keys appear once the prompt is reading."""

    def __init__(self, before="", after=""):
        self.keys, self.after = list(before), after

    def kbhit(self):
        return bool(self.keys)

    def getwch(self):
        return self.keys.pop(0)


@pytest.fixture
def ask(monkeypatch):
    def _ask(before="", after="", seconds=0.3, tty=True, stop=None, speak=False):
        keyboard = Keyboard(before)
        monkeypatch.setattr(console, "msvcrt", keyboard)
        monkeypatch.setattr(console.sys, "stdin", Mock(isatty=lambda: tty))
        drop = console._drop_typed_ahead
        monkeypatch.setattr(console, "_drop_typed_ahead", lambda: (drop(), keyboard.keys.extend(after)))
        return ConsoleConfirmation(speak)("Shut down.", seconds, stop or threading.Event())
    return _ask


@pytest.mark.parametrize("keys, answer", [
    ("yes\r", "yes"), ("nx\b\byes\r", "yes"), ("\xe0Hy\r", "y"), ("\r", ""), ("yes", None), ("yes\x03", None),
])
def test_answers(ask, keys, answer):
    assert ask(after=keys) == answer


def test_keys_pressed_before_the_prompt_do_not_count(ask):
    assert ask(before="yes\r") is None


def test_gives_up_in_time_and_on_stop(ask, capsys):
    started = time.monotonic()
    assert ask(seconds=0.1) is None
    stop = threading.Event()
    stop.set()
    assert ask(after="yes\r", seconds=5, stop=stop) is None
    assert time.monotonic() - started < 1
    assert "CONFIRM: Shut down." in capsys.readouterr().out


def test_a_pipe_can_not_confirm(ask):
    assert ask(after="yes\r", tty=False) is None


def test_the_action_is_spoken_if_wanted(ask, monkeypatch):
    spoken = Mock()
    monkeypatch.setattr(console, "_speak", spoken)
    ask(after="n\r")
    spoken.assert_not_called()
    ask(after="n\r", speak=True)
    assert "Shut down." in spoken.call_args.args[0]


@pytest.mark.parametrize("text, expected", [
    ("ctrl+alt+x", (3, 0x58)), ("Ctrl + Shift + F12", (6, 0x7B)), ("win+pause", (8, 0x13)),
])
def test_parse_hotkey(text, expected):
    assert parse_hotkey(text) == expected


@pytest.mark.parametrize("text", ["x", "", "ctrl", "ctrl+", "hyper+x", "ctrl+f99", "ctrl+é"])
def test_bad_hotkeys(text):
    with pytest.raises(AgentError):
        parse_hotkey(text)


def test_a_taken_hotkey_is_reported(monkeypatch):
    error = emergency.pywintypes.error(1409, "RegisterHotKey", "Hot key is already registered.")
    monkeypatch.setattr(emergency.win32gui, "RegisterHotKey", Mock(side_effect=error))
    with pytest.raises(AgentError, match="already registered"):
        emergency.start_hotkey("ctrl+alt+x", lambda: None)
