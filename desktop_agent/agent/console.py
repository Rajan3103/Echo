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


class LineReader:
    """Reads a line from the console without blocking, so that something else can go on meanwhile."""

    def __init__(self):
        self._text = ""

    def clear(self) -> None:
        self._text = ""
        if sys.stdin.isatty():
            _drop_typed_ahead()

    def waiting(self) -> bool:
        """Whether a whole line is ready. Unknown here, so a typed line waits for the end of the conversation."""
        return False

    def poll(self) -> Optional[str]:
        """Handles the keys pressed so far. Returns the line once Enter was pressed."""
        if not sys.stdin.isatty():
            return None
        while msvcrt.kbhit():
            char = msvcrt.getwch()
            if char in "\r\n":
                text, self._text = self._text, ""
                print()
                return text
            if char == "\x03":  # Ctrl+C
                raise KeyboardInterrupt
            if char in "\x00\xe0":  # arrow and function keys come in pairs
                msvcrt.getwch()
            elif char == "\b":
                if self._text:
                    self._text = self._text[:-1]
                    print("\b \b", end="", flush=True)
            elif char.isprintable():
                self._text += char
                print(char, end="", flush=True)
        return None


def _read_line(seconds: float, stop: threading.Event) -> Optional[str]:
    """Like input(), but gives up after some seconds. Returns None if nothing was entered in time."""
    reader = LineReader()
    deadline = time.monotonic() + seconds
    try:
        while time.monotonic() < deadline and not stop.is_set():
            if (line := reader.poll()) is not None:
                return line
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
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
