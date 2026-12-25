"""The tools. Each has a typed argument model and only reaches Windows through ctx.os."""
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import quote_plus

from pydantic import Field, model_validator

from .errors import AgentError
from .gate import Risk, visible
from .registry import Args, Context, Plan, ToolResult, tool
from .safety import check_can_type_into, check_openable, normalise_url

SEARCH_URLS = {
    "google": "https://www.google.com/search?q=",
    "bing": "https://www.bing.com/search?q=",
    "duckduckgo": "https://duckduckgo.com/?q=",
    "youtube": "https://www.youtube.com/results?search_query=",
}
MAX_SEARCH_SECONDS = 5


def ok(message: str, **data) -> ToolResult:
    return ToolResult(ok=True, message=message, data=data)


# --- Apps ---

class AppArgs(Args):
    app: str = Field(min_length=1, max_length=60, description="Friendly app name from list_apps, e.g. 'Chrome'")


@tool("list_apps", read_only=True, risk=Risk.LOW)
def list_apps(args: Args, ctx: Context) -> ToolResult:
    """List the apps that may be opened and closed, and whether each is installed."""
    apps = {app.name: ctx.os.is_installed(app.exe, app.aumid) for app in ctx.apps.apps}
    lines = [name if installed else f"{name} (not installed)" for name, installed in apps.items()]
    return ok("\n".join(lines), apps=apps)


@tool("open_app", AppArgs, risk=Risk.LOW)
def open_app(args: AppArgs, ctx: Context) -> ToolResult:
    """Open an app from the allowlist by its friendly name."""
    app = ctx.apps.get(args.app)
    if not ctx.os.launch(app.exe, app.aumid):
        raise AgentError(f"{app.name} isn't installed.")
    return ok(f"Opening {app.name}.")


@tool("close_app", AppArgs, risk=Risk.LOW)
def close_app(args: AppArgs, ctx: Context) -> ToolResult:
    """Ask every window of an allowlisted app to close. The app can still prompt to save work."""
    app = ctx.apps.get(args.app)
    handles = [w.handle for w in ctx.os.list_windows() if app.owns(w)]
    if not handles:
        raise AgentError(f"{app.name} has no open windows.")
    for handle in handles:
        ctx.os.request_close(handle)
    left = ctx.os.wait_until_closed(handles)
    if left:
        raise AgentError(f"{len(left)} {app.name} window(s) are still open, possibly waiting for you to save.")
    return ok(f"Closed {app.name}.", windows=len(handles))


# --- Web ---

class WebsiteArgs(Args):
    site: str = Field(min_length=1, max_length=2000, description="A web address, or a saved name such as 'youtube'")


@tool("open_website", WebsiteArgs, risk=Risk.LOW, sends_data=True)
def open_website(args: WebsiteArgs, ctx: Context) -> ToolResult:
    """Open an http or https website in the default browser."""
    url = ctx.apps.website(args.site) or normalise_url(args.site)
    ctx.os.open_url(url)
    return ok(f"Opening {url}", url=url)


class SearchArgs(Args):
    query: str = Field(min_length=1, max_length=500)
    engine: Literal["google", "bing", "duckduckgo", "youtube"] = "google"


@tool("search_in_browser", SearchArgs, risk=Risk.LOW, sends_data=True)
def search_in_browser(args: SearchArgs, ctx: Context) -> ToolResult:
    """Show search results in the browser for the user to read. You don't see them."""
    url = SEARCH_URLS[args.engine] + quote_plus(args.query)
    ctx.os.open_url(url)
    return ok(f"Searching {args.engine} for '{args.query}'.", url=url)


# --- Sound and screen ---

class LevelArgs(Args):
    level: Optional[int] = Field(None, ge=0, le=100, description="Absolute percentage")
    change: Optional[int] = Field(None, ge=-100, le=100, description="Relative change, e.g. -10")

    @model_validator(mode="after")
    def _exactly_one(self):
        if (self.level is None) == (self.change is None):
            raise ValueError("give exactly one of level and change")
        return self

    def target(self, current: int) -> int:
        return self.level if self.level is not None else max(0, min(100, current + self.change))


@tool("get_volume", read_only=True, risk=Risk.LOW)
def get_volume(args: Args, ctx: Context) -> ToolResult:
    """Get the speaker volume."""
    level, muted = ctx.os.get_volume()
    return ok(f"Volume is {level}%{' (muted)' if muted else ''}.", level=level, muted=muted)


@tool("set_volume", LevelArgs, risk=Risk.LOW)
def set_volume(args: LevelArgs, ctx: Context) -> ToolResult:
    """Set or change the speaker volume."""
    level = args.target(ctx.os.get_volume()[0])
    ctx.os.set_volume(level)
    return ok(f"Volume set to {level}%.", level=level)


class MuteArgs(Args):
    muted: bool


@tool("set_mute", MuteArgs, risk=Risk.LOW)
def set_mute(args: MuteArgs, ctx: Context) -> ToolResult:
    """Mute or unmute the speakers."""
    ctx.os.set_mute(args.muted)
    return ok("Muted." if args.muted else "Unmuted.")


@tool("get_brightness", read_only=True, risk=Risk.LOW)
def get_brightness(args: Args, ctx: Context) -> ToolResult:
    """Get the screen brightness."""
    level = ctx.os.get_brightness()
    return ok(f"Brightness is {level}%.", level=level)


@tool("set_brightness", LevelArgs, risk=Risk.LOW)
def set_brightness(args: LevelArgs, ctx: Context) -> ToolResult:
    """Set or change the screen brightness."""
    level = args.target(ctx.os.get_brightness() if args.level is None else 0)
    ctx.os.set_brightness(level)
    return ok(f"Brightness set to {level}%.", level=level)


class MediaArgs(Args):
    action: Literal["play_pause", "next", "previous", "stop"]


@tool("media_key", MediaArgs, risk=Risk.LOW)
def media_key(args: MediaArgs, ctx: Context) -> ToolResult:
    """Press a media key: play/pause, next, previous or stop."""
    ctx.os.press_media_key(args.action)
    return ok(f"Pressed {args.action.replace('_', '/')}.")


@tool("take_screenshot", risk=Risk.LOW)
def take_screenshot(args: Args, ctx: Context) -> ToolResult:
    """Save a screenshot of all displays to Pictures\\Echo Screenshots."""
    path = ctx.os.pictures_folder() / "Echo Screenshots" / f"{datetime.now():%Y-%m-%d %H-%M-%S-%f}.png"
    ctx.os.screenshot(path)
    return ok(f"Saved {path}", path=str(path))


# --- Windows, typing, clipboard ---

def _find_window(name: str, ctx: Context):
    windows = ctx.os.list_windows()
    app = ctx.apps.find(name)
    if app:
        for window in windows:
            if app.owns(window):
                return window
    wanted = name.casefold()
    for matches in (str.__eq__, str.startswith, str.__contains__):
        for window in windows:  # front to back, so the most recently used wins
            if matches(window.title.casefold(), wanted):
                return window
    raise AgentError(f"No open window matches '{name}'.")


@tool("list_windows", read_only=True, risk=Risk.LOW, untrusted="window titles")
def list_windows(args: Args, ctx: Context) -> ToolResult:
    """List the open windows, front to back."""
    windows = ctx.os.list_windows()
    return ok("\n".join(f"{w.title}  [{w.process}]" for w in windows) or "No open windows.",
              windows=[{"title": w.title, "process": w.process} for w in windows])


class WindowArgs(Args):
    window: str = Field(min_length=1, max_length=300, description="App name or part of a window title")


@tool("switch_window", WindowArgs, risk=Risk.LOW)
def switch_window(args: WindowArgs, ctx: Context) -> ToolResult:
    """Bring an open window to the front."""
    window = _find_window(args.window, ctx)
    if not ctx.os.focus_window(window.handle):
        raise AgentError(f"Windows didn't allow switching to {window.process}.")
    # The title is left out: a website chooses its own, and this text goes to the AI
    return ok(f"Switched to {window.process}.")


class TypeArgs(Args):
    text: str = Field(min_length=1, max_length=5000)
    window: Optional[str] = Field(None, min_length=1, max_length=300,
                                  description="App name or window title to switch to first. Default: the active window")


def _plan_typing(args: TypeArgs, ctx: Context) -> Plan:
    text = args.text.replace("\r\n", "\n")
    if any(ord(c) < 32 and c not in "\n\t" for c in text):
        raise AgentError("The text contains control characters.")
    target = _find_window(args.window, ctx) if args.window else ctx.os.foreground_window()
    if target is None:
        raise AgentError("No window is active.")
    check_can_type_into(target.process, target.class_name)
    enters = text.count("\n")
    warning = f" This presses Enter {enters} time(s), which can send a message." if enters else ""
    return Plan(f"Type {visible(text)} into {target.process}, window {visible(target.title, 100)}.{warning}", target)


@tool("type_text", TypeArgs, risk=Risk.TYPING, plan=_plan_typing, secret_args=frozenset({"text"}))
def type_text(args: TypeArgs, ctx: Context) -> ToolResult:
    """Type text into a window. Terminals, code editors and the Run dialog are blocked."""
    text = args.text.replace("\r\n", "\n")
    target = ctx.target  # the window that was confirmed
    if target not in ctx.os.list_windows():
        raise AgentError("That window was closed or changed since you confirmed, so nothing was typed.")
    check_can_type_into(target.process, target.class_name)
    if not ctx.os.focus_window(target.handle):
        raise AgentError(f"Windows didn't allow switching to {target.process}.")

    def still_focused() -> bool:
        if ctx.halted():
            return False
        current = ctx.os.foreground_window()
        return current is not None and current.handle == target.handle

    typed = ctx.os.type_text(text, still_focused)
    if typed < len(text):
        why = "it was stopped" if ctx.halted() else "the active window changed"
        raise AgentError(f"Stopped after {typed} of {len(text)} characters because {why}.")
    return ok(f"Typed {typed} characters into {target.process}.")


@tool("read_clipboard", read_only=True, risk=Risk.LOW, untrusted="the clipboard", secret_output=True)
def read_clipboard(args: Args, ctx: Context) -> ToolResult:
    """Read the text on the clipboard."""
    text = ctx.os.read_clipboard()
    return ok(text or "The clipboard has no text.", text=text)


class ClipboardArgs(Args):
    text: str = Field(max_length=100_000)


@tool("write_clipboard", ClipboardArgs, risk=Risk.LOW, secret_args=frozenset({"text"}))
def write_clipboard(args: ClipboardArgs, ctx: Context) -> ToolResult:
    """Replace the clipboard with text."""
    ctx.os.write_clipboard(args.text)
    return ok(f"Copied {len(args.text)} characters.")


# --- Files ---

class FindArgs(Args):
    name: str = Field(min_length=1, max_length=200, description="Words from the file name, in any order")
    limit: int = Field(20, ge=1, le=100)


def _find_files(name: str, limit: int, ctx: Context) -> tuple[list[Path], bool]:
    """Returns matches and whether the search stopped early."""
    words = name.casefold().split()
    deadline = time.monotonic() + MAX_SEARCH_SECONDS
    found: dict[Path, None] = {}  # personal folders can be nested in each other
    for root in ctx.os.user_folders():
        for folder, subfolders, files in os.walk(root):
            if time.monotonic() > deadline:
                return list(found), True
            subfolders[:] = [s for s in subfolders if not s.startswith((".", "$")) and s != "node_modules"]
            for file in files:
                if all(word in file.casefold() for word in words):
                    path = Path(folder, file)
                    if path not in found and len(found) == limit:
                        return list(found), True
                    found[path] = None
    return list(found), False


@tool("find_files", FindArgs, read_only=True, risk=Risk.LOW, untrusted="file names")
def find_files(args: FindArgs, ctx: Context) -> ToolResult:
    """Find files by name in Desktop, Documents, Downloads, Pictures, Music and Videos."""
    if not args.name.split():
        raise AgentError("Give at least one word to look for.")
    files, stopped_early = _find_files(args.name, args.limit, ctx)
    message = "\n".join(map(str, files)) or "No files found."
    if stopped_early:
        message += "\n(The search stopped early; there may be more.)"
    return ok(message, files=[str(f) for f in files], stopped_early=stopped_early)


class OpenFileArgs(Args):
    file: str = Field(min_length=1, max_length=1000, description="Absolute path, or a file name to look for")


@tool("open_file", OpenFileArgs, risk=Risk.LOW, untrusted="file names")
def open_file(args: OpenFileArgs, ctx: Context) -> ToolResult:
    """Open a document, picture, song or video from your personal folders in its default app."""
    file = args.file.strip().strip('"')
    if not file:
        raise AgentError("Give a file name or path.")
    if "\\" not in file and "/" not in file and ":" not in file:
        matches, stopped_early = _find_files(file, 20, ctx)
        exact = [m for m in matches if file.casefold() in (m.name.casefold(), m.stem.casefold())]
        matches = exact or matches
        if not matches:
            raise AgentError(f"No file matches '{file}'.")
        if len(matches) > 1 or (stopped_early and not exact):
            listing = "\n".join(map(str, matches))
            raise AgentError(f"More than one file could match '{file}'. Use the full path:\n{listing}")
        file = str(matches[0])
    path = check_openable(file, ctx.os.user_folders())
    ctx.os.open_file(path)
    return ok(f"Opening {path}", path=str(path))


# --- System ---

@tool("battery_status", read_only=True, risk=Risk.LOW)
def battery_status(args: Args, ctx: Context) -> ToolResult:
    """Get the battery level and whether it is charging."""
    battery = ctx.os.battery()
    if battery is None:
        raise AgentError("No battery was found.")
    message = f"Battery is at {battery['percent']}%, {'plugged in' if battery['plugged_in'] else 'on battery'}."
    if battery["minutes_left"] is not None:
        message += f" About {battery['minutes_left'] // 60}h {battery['minutes_left'] % 60}m left."
    return ok(message, **battery)


@tool("system_info", read_only=True, risk=Risk.LOW)
def system_info(args: Args, ctx: Context) -> ToolResult:
    """Get Windows version, CPU, memory, disk and uptime."""
    info = ctx.os.system_info()
    return ok("\n".join(f"{key.replace('_', ' ')}: {value}" for key, value in info.items()), **info)


@tool("lock_screen", risk=Risk.LOW)
def lock_screen(args: Args, ctx: Context) -> ToolResult:
    """Lock the screen."""
    ctx.os.lock()
    return ok("Locked.")


@tool("sleep_computer", risk=Risk.POWER, plan=lambda args, ctx: Plan("Put this computer to sleep now."))
def sleep_computer(args: Args, ctx: Context) -> ToolResult:
    """Put the computer to sleep."""
    ctx.os.sleep()
    return ok("Going to sleep.")


class ShutdownArgs(Args):
    delay_seconds: int = Field(30, ge=10, le=86_400, description="Time left to cancel")


@tool("shutdown_computer", ShutdownArgs, risk=Risk.POWER,
      plan=lambda args, ctx: Plan(f"Shut this computer down in {args.delay_seconds} seconds."))
def shutdown_computer(args: ShutdownArgs, ctx: Context) -> ToolResult:
    """Shut the computer down after a delay. It can be cancelled until then."""
    ctx.os.shutdown(args.delay_seconds)
    return ok(f"Shutting down in {args.delay_seconds} seconds. Use 'cancel shutdown' to stop it.")


@tool("cancel_shutdown", risk=Risk.LOW)
def cancel_shutdown(args: Args, ctx: Context) -> ToolResult:
    """Cancel a pending shutdown."""
    ctx.os.cancel_shutdown()
    return ok("Shutdown cancelled.")
