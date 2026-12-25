"""Announces reminders when they are due, while Echo is running. Missed ones follow at the next start."""
import threading
from datetime import datetime, timedelta
from typing import Callable

from .errors import AgentError
from .memory import Memory
from .when import describe


class ReminderClock:
    def __init__(self, memory: Memory, announce: Callable[[str], None], every: float = 1):
        self._memory, self._announce, self._every = memory, announce, every
        self._stopped = threading.Event()
        self._warned = False

    def start(self) -> None:
        threading.Thread(target=self._run, name="reminders", daemon=True).start()

    def stop(self) -> None:
        self._stopped.set()

    def _run(self) -> None:
        while not self._stopped.is_set():
            self.check()
            self._stopped.wait(self._every)

    def check(self) -> None:
        now = datetime.now()
        try:
            for reminder in self._memory.reminders():
                if reminder.due <= now and self._memory.claim(reminder, now):
                    late = f" This was due {describe(reminder.due)}." if now - reminder.due > timedelta(minutes=2) else ""
                    self._announce(f"Reminder: {reminder.text}.{late}")
            self._warned = False
        except AgentError as e:
            if not self._warned:
                self._warned = True
                self._announce(f"Reminders don't work right now. {e}")
