"""A system-wide hotkey that works whatever has the focus."""
import ctypes
import threading
from ctypes import wintypes
from typing import Callable

import pywintypes
import win32gui

from .errors import AgentError

_MODIFIERS = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}
_NO_REPEAT = 0x4000
_WM_HOTKEY = 0x0312
_WM_QUIT = 0x0012
_NAMED_KEYS = {"end": 0x23, "home": 0x24, "delete": 0x2E, "pause": 0x13, "space": 0x20, "backspace": 0x08}


def parse_hotkey(text: str) -> tuple[int, int]:
    """'ctrl+alt+x' -> (modifier flags, virtual key)"""
    *modifiers, key = [part.strip().lower() for part in text.split("+")]
    if not modifiers or any(m not in _MODIFIERS for m in modifiers):
        raise AgentError(f"'{text}' isn't a valid hotkey. Example: ctrl+alt+x")
    if len(key) == 1 and key.isascii() and key.isalnum():
        code = ord(key.upper())
    elif key in _NAMED_KEYS:
        code = _NAMED_KEYS[key]
    elif key[:1] == "f" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        code = 0x6F + int(key[1:])
    else:
        raise AgentError(f"'{text}' isn't a valid hotkey. Example: ctrl+alt+x")
    return sum(_MODIFIERS[m] for m in set(modifiers)), code


def start_hotkey(hotkey: str, on_press: Callable[[], None], purpose: str = "emergency-stop") -> Callable[[], None]:
    """Calls on_press from a background thread whenever the hotkey is pressed. Raises if it is taken.

    Returns a function that gives the hotkey back.
    """
    modifiers, key = parse_hotkey(hotkey)
    ready = threading.Event()
    problems: list[str] = []

    def listen():
        try:
            win32gui.RegisterHotKey(None, 1, modifiers | _NO_REPEAT, key)
        except pywintypes.error as e:
            problems.append(e.strerror)
            return
        finally:
            ready.set()
        message = wintypes.MSG()
        while ctypes.windll.user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == _WM_HOTKEY:
                on_press()
        win32gui.UnregisterHotKey(None, 1)

    thread = threading.Thread(target=listen, name=purpose, daemon=True)
    thread.start()
    ready.wait(5)
    if problems or not ready.is_set():
        raise AgentError(f"The {purpose} hotkey {hotkey} couldn't be set up: {''.join(problems) or 'no answer'}")

    def release() -> None:
        ctypes.windll.user32.PostThreadMessageW(thread.native_id, _WM_QUIT, 0, 0)
        thread.join(2)
    return release
