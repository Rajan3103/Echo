"""The safety gate: what is risky, how a yes is recognised, and a guard around Windows itself."""
import json
import threading
import time
from enum import Enum
from typing import Any, Callable, Optional

from .errors import AgentError

CONFIRM_SECONDS = 15
_YES = {"y", "yes"}  # anything else, including "yes but...", means no


class Risk(Enum):
    LOW = "low"  # runs immediately; every other level needs confirmation
    POWER = "power"
    TYPING = "typing"
    DELETE = "delete"
    CHANGE = "change"
    MESSAGE = "message"
    # No tool does this yet. Any that is added must use this level.
    TERMINAL = "terminal"


# Shows the prompt and returns the raw answer, or None. It gets the seconds left and an event that
# is set on emergency stop. It never decides anything, so a new one (e.g. voice) can't be too lenient.
Ask = Callable[[str, float, threading.Event], Optional[str]]


def visible(text: str, limit: Optional[int] = None) -> str:
    """Quotes text so that line breaks and invisible characters can't disguise the prompt."""
    if limit and len(text) > limit:
        text = text[:limit] + "..."
    quoted = json.dumps(text, ensure_ascii=False)
    return "".join(c if c.isprintable() else f"\\u{ord(c):04x}" for c in quoted)


def request_approval(ask: Optional[Ask], action: str, stop: threading.Event) -> str:
    """Returns 'approved', 'declined', 'expired' or 'stopped'. Everything but a clear, timely yes is a refusal."""
    if ask is None:
        return "declined"
    started = time.monotonic()
    try:
        answer = ask(action, CONFIRM_SECONDS, stop)
    except Exception:
        return "declined"
    # Measured here too, in case the channel ignores the limit
    if time.monotonic() - started >= CONFIRM_SECONDS:
        return "expired"
    if stop.is_set():
        return "stopped"
    if isinstance(answer, str) and answer.strip().rstrip(".!").casefold() in _YES:
        return "approved"
    return "declined"


# Every WindowsOS method a tool may call. One missing from both lists is refused, so a new method
# does nothing until somebody decides how risky it is.
SAFE_OS_METHODS = frozenset({
    "is_installed", "launch", "open_url", "open_file", "user_folders", "pictures_folder",
    "list_windows", "foreground_window", "focus_window", "request_close", "wait_until_closed",
    "press_media_key", "read_clipboard", "write_clipboard", "get_volume", "set_volume", "set_mute",
    "get_brightness", "set_brightness", "screenshot", "battery", "system_info", "lock", "cancel_shutdown",
})
RISKY_OS_METHODS = {"type_text": Risk.TYPING, "shutdown": Risk.POWER, "sleep": Risk.POWER}


# The same for the services in agent/services.py: the harmless methods and the risky ones
SERVICE_METHODS: dict[str, tuple[frozenset[str], dict[str, Risk]]] = {
    "memory": (frozenset({"add_fact", "set_preference", "add_reminder", "add_routine", "preferences", "facts",
                          "reminders", "routines", "items", "find"}), {"delete": Risk.DELETE, "clear": Risk.DELETE}),
    "search": (frozenset({"search"}), {}),
    "calendar": (frozenset({"list_events", "create_event"}), {"update_event": Risk.CHANGE, "delete_event": Risk.DELETE}),
    "gmail": (frozenset({"list_emails", "read_email"}), {"send": Risk.MESSAGE}),
    "spotify": (frozenset({"now_playing", "play", "control"}), {}),
}


class Guard:
    """What tools get instead of the real thing. A second barrier in case a tool is labelled wrongly."""

    def __init__(self, real: Any, approved: Optional[Risk], halted: Callable[[], bool], safe: frozenset[str],
                 risky: dict[str, Risk]):
        self._real, self._approved, self._halted, self._safe, self._risky = real, approved, halted, safe, risky

    def __getattr__(self, name: str) -> Callable:
        method = getattr(self._real, name)

        def call(*args, **kwargs):
            if self._halted():
                raise AgentError("Stopped before it finished.")
            if name not in self._safe and (self._approved is None or self._risky.get(name) is not self._approved):
                raise AgentError(f"Blocked: '{name}' needs your confirmation and didn't get it.")
            return method(*args, **kwargs)
        return call


class GuardedOS(Guard):
    def __init__(self, real: Any, approved: Optional[Risk], halted: Callable[[], bool]):
        super().__init__(real, approved, halted, SAFE_OS_METHODS, RISKY_OS_METHODS)
