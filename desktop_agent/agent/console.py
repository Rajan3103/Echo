"""Asks for confirmation in the console, optionally reading the action aloud."""
import msvcrt
import sys
import threading
import time
from typing import Optional

_SPOKEN_LIMIT = 200  # the prompt expires, so there's no time to read out a long text


def _drop_typed_ahead() -> None:
    """Keys pressed before the prompt appeared can't be an answer to it."""
    while msvcrt.kbhit():
        msvcrt.getwch()


def _read_line(seconds: float, stop: threading.Event) -> Optional[str]:
    """Like input(), but gives up after some seconds. Returns None if nothing was entered in time."""
    deadline = time.monotonic() + seconds
    text = ""
    while time.monotonic() < deadline and not stop.is_set():
        if not msvcrt.kbhit():
            time.sleep(0.02)
            continue
        char = msvcrt.getwch()
        if char in "\r\n":
            return text
        if char == "\x03":  # Ctrl+C
            return None
        if char in "\x00\xe0":  # arrow and function keys come in pairs
            msvcrt.getwch()
        elif char == "\b":
            if text:
                text = text[:-1]
                print("\b \b", end="", flush=True)
        elif char.isprintable():
            text += char
            print(char, end="", flush=True)
    return None


def _speak(text: str, finished: threading.Event) -> None:
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        voice.Speak(text, 1 | 16)  # in the background, and not as XML markup
        while not voice.WaitUntilDone(50):
            if finished.is_set():
                voice.Speak("", 1 | 2)  # silence
                return
    except Exception:
        pass  # the prompt is on screen either way


class ConsoleConfirmation:
    def __init__(self, speak: bool = False):
        self.speak = speak

    def __call__(self, action: str, seconds: float, stop: threading.Event) -> Optional[str]:
        # Input from a pipe or a script isn't a person agreeing
        if not sys.stdin.isatty():
            print(f"  Refused, because nobody can confirm here: {action}")
            return None
        finished = threading.Event()
        if self.speak:
            spoken = action if len(action) <= _SPOKEN_LIMIT else action[:_SPOKEN_LIMIT] + "... The rest is on screen."
            threading.Thread(target=_speak, args=(f"Please confirm. {spoken}", finished), daemon=True).start()
        print(f"\n  CONFIRM: {action}")
        _drop_typed_ahead()
        print(f"  Type yes and press Enter within {seconds:g} seconds. Anything else means no: ", end="", flush=True)
        try:
            return _read_line(seconds, stop)
        finally:
            finished.set()
            print()
