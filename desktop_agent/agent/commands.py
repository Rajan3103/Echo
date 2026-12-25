"""Direct commands: turns a typed line into a tool call without the AI."""
import json
import re
from typing import Any, Optional

from .apps import AppCatalog
from .errors import AgentError
from .safety import OPENABLE_EXTENSIONS
from .when import split_reminder

SIMPLE: dict[str, tuple[str, dict[str, Any]]] = {
    "apps": ("list_apps", {}), "list apps": ("list_apps", {}),
    "windows": ("list_windows", {}), "list windows": ("list_windows", {}),
    "volume": ("get_volume", {}), "mute": ("set_mute", {"muted": True}), "unmute": ("set_mute", {"muted": False}),
    "brightness": ("get_brightness", {}),
    "play": ("media_key", {"action": "play_pause"}), "pause": ("media_key", {"action": "play_pause"}),
    "next": ("media_key", {"action": "next"}), "previous": ("media_key", {"action": "previous"}),
    "stop": ("media_key", {"action": "stop"}),
    "screenshot": ("take_screenshot", {}), "take screenshot": ("take_screenshot", {}),
    "take a screenshot": ("take_screenshot", {}),
    "clipboard": ("read_clipboard", {}), "paste": ("read_clipboard", {}),
    "battery": ("battery_status", {}), "system info": ("system_info", {}), "system": ("system_info", {}),
    "lock": ("lock_screen", {}), "sleep": ("sleep_computer", {}),
    "shutdown": ("shutdown_computer", {}), "shut down": ("shutdown_computer", {}),
    "cancel shutdown": ("cancel_shutdown", {}),
    "memory": ("list_memory", {}), "what do you remember": ("list_memory", {}),
    "what do you remember about me": ("list_memory", {}), "facts": ("list_memory", {"kind": "fact"}),
    "preferences": ("list_memory", {"kind": "preference"}), "reminders": ("list_memory", {"kind": "reminder"}),
    "routines": ("list_memory", {"kind": "routine"}), "forget everything": ("forget_everything", {}),
    "calendar": ("list_events", {"days": 7}), "calendar today": ("list_events", {}),
    "calendar tomorrow": ("list_events", {"day": "tomorrow"}),
    "emails": ("list_emails", {}), "unread emails": ("list_emails", {"search": "in:inbox is:unread"}),
    "now playing": ("spotify_now_playing", {}), "what's playing": ("spotify_now_playing", {}),
    "spotify pause": ("spotify_control", {"action": "pause"}), "spotify resume": ("spotify_control", {"action": "resume"}),
    "spotify next": ("spotify_control", {"action": "next"}),
    "spotify previous": ("spotify_control", {"action": "previous"}),
}
SECONDS = {"second": 1, "minute": 60, "hour": 3600}


def parse(line: str, apps: AppCatalog) -> tuple[str, dict[str, Any]]:
    line = line.strip()
    simple = " ".join(line.lower().split())
    if simple in SIMPLE:
        name, arguments = SIMPLE[simple]
        return name, dict(arguments)

    def match(pattern: str) -> Optional[re.Match]:
        return re.fullmatch(pattern, line, re.IGNORECASE | re.DOTALL)

    if m := match(r"call\s+(\w+)\s*(.*)"):
        try:
            arguments = json.loads(m[2] or "{}")
        except json.JSONDecodeError as e:
            raise AgentError(f"The arguments aren't valid JSON: {e}") from None
        if not isinstance(arguments, dict):
            raise AgentError("The arguments must be a JSON object.")
        return m[1], arguments
    if m := match(r"(volume|brightness)\s+(?:to\s+)?(\d+)\s*%?"):
        return f"set_{m[1].lower()}", {"level": int(m[2])}
    if m := match(r"(volume|brightness)\s+(up|down)(?:\s+(?:by\s+)?(\d+)\s*%?)?"):
        step = int(m[3] or 10)
        return f"set_{m[1].lower()}", {"change": step if m[2].lower() == "up" else -step}
    if m := match(r"shut\s*down\s+in\s+(\d+)\s*(second|minute|hour)s?"):
        return "shutdown_computer", {"delay_seconds": int(m[1]) * SECONDS[m[2].lower()]}
    if m := match(r"look\s+up\s+(.+)"):
        return "web_search", {"query": m[1]}
    if m := match(r"remind\s+me\s+(.+)"):
        text, when = split_reminder(m[1])
        return "set_reminder", {"text": text, "when": when}
    if m := match(r"remember\s+(?:that\s+)?(.+)"):
        return "remember", {"text": m[1]}
    if m := match(r"preference\s+([^:]+):\s*(.+)"):
        return "set_preference", {"name": m[1].strip(), "value": m[2]}
    if m := match(r"forget\s+(?:the\s+)?(preference|fact|reminder|routine)\s+(.+)"):
        return "forget", {"kind": m[1].lower(), "item": m[2]}
    if m := match(r"forget\s+all\s+(preference|fact|reminder|routine)s"):
        return "forget_everything", {"kind": m[1].lower()}
    if m := match(r"forget\s+(?:that\s+)?(.+)"):
        return "forget", {"item": m[1]}
    if m := match(r"routine\s+([^:]+):\s*(.+)"):
        return "save_routine", {"name": m[1].strip(), "steps": [s.strip() for s in m[2].split(";") if s.strip()]}
    if m := match(r"run\s+(?:the\s+)?(?:routine\s+)?(.+)"):
        return "run_routine", {"name": m[1]}
    if m := match(r"play\s+(?:the\s+)?(?:(album|artist|playlist|track)\s+)?(.+?)\s+on\s+spotify"):
        return "spotify_play", {"query": m[2], "kind": (m[1] or "track").lower()}
    if m := match(r"read\s+emails?\s+(.+)"):
        return "read_email", {"search": m[1]}
    if m := match(r"email\s+(\S+@\S+)\s+(.+?)\s*\|\s*(.+)"):
        return "send_email", {"to": m[1], "subject": m[2], "body": m[3]}
    if m := match(r"search\s+(?:(google|bing|duckduckgo|youtube)\s+)?(?:for\s+)?(.+)"):
        return "search_in_browser", {"query": m[2], "engine": (m[1] or "google").lower()}
    if m := match(r"google\s+(.+)"):
        return "search_in_browser", {"query": m[1]}
    if m := match(r"(?:switch\s+to|switch|focus)\s+(.+)"):
        return "switch_window", {"window": m[1]}
    if m := match(r"type\s+(.+)\s+into\s+(.+)"):
        return "type_text", {"text": m[1], "window": m[2]}
    if m := match(r"type\s+(.+)"):
        return "type_text", {"text": m[1]}
    if m := match(r"copy\s+(.+)"):
        return "write_clipboard", {"text": m[1]}
    if m := match(r"find\s+(?:files?\s+)?(.+)"):
        return "find_files", {"name": m[1]}
    if m := match(r"(?:close|quit)\s+(.+)"):
        return "close_app", {"app": m[1]}
    if m := match(r"open\s+file\s+(.+)"):
        return "open_file", {"file": m[1]}
    if m := match(r"(?:open|launch|start)\s+(.+)"):
        target = m[1]
        if apps.find(target):
            return "open_app", {"app": target}
        if apps.website(target) or re.match(r"https?://", target, re.IGNORECASE):
            return "open_website", {"site": target}
        if re.search(r"[\\]", target) or target.lower().strip('"').endswith(tuple(OPENABLE_EXTENSIONS)):
            return "open_file", {"file": target}
        if re.fullmatch(r"[\w-]+(\.[\w-]+)+(:\d+)?(/\S*)?", target):
            return "open_website", {"site": target}
        return "open_app", {"app": target}
    raise AgentError("I don't understand that. Type 'help' for the commands.")
