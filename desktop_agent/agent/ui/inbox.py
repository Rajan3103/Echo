"""Carries what you type and click from the window to the thread that runs Echo."""
import threading
import time
from collections import deque
from typing import Optional


class Inbox:
    """Stands in for the console keyboard.

    Requests and answers to a confirmation are kept apart. A click only counts for the confirmation it was made
    on, and something typed as a request can never become a yes.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._lines: deque[str] = deque()
        self._last_id = 0
        self._open_id: Optional[int] = None
        self._answer: Optional[str] = None
        self.leaving = threading.Event()  # makes poll() return at once, so that Echo notices

    def submit(self, line: str) -> None:
        with self._lock:
            self._lines.append(line)

    def answer(self, confirmation: int, text: str) -> None:
        with self._lock:
            if confirmation == self._open_id and self._answer is None:
                self._answer = text

    def open(self) -> int:
        with self._lock:
            self._last_id += 1
            self._open_id, self._answer = self._last_id, None
            return self._last_id

    def close(self) -> None:
        with self._lock:
            self._open_id = self._answer = None

    def waiting(self) -> bool:
        """Whether a request is waiting. It takes over from listening and speaking."""
        with self._lock:
            return self._open_id is None and (self.leaving.is_set() or bool(self._lines))

    def poll(self) -> Optional[str]:
        """The answer while a confirmation is open, otherwise the next request."""
        with self._lock:
            if self._open_id is not None:
                answer, self._answer = self._answer, None
                return answer
            if self.leaving.is_set():
                return ""
            return self._lines.popleft() if self._lines else None

    def clear(self) -> None:
        pass  # open() already forgot earlier answers, and waiting requests must stay

    def forget_requests(self) -> None:
        with self._lock:
            self._lines.clear()

    def wait(self, action: str, seconds: float, stop: threading.Event) -> Optional[str]:
        """Waits for a typed or clicked answer. The window already shows the action."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and not stop.is_set():
            if (answer := self.poll()) is not None:
                return answer
            time.sleep(0.02)
        return None
