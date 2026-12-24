"""Rules that keep AI-supplied text away from anything that would execute it."""
import re
from pathlib import Path
from urllib.parse import urlsplit

from .errors import AgentError

# Typing into these is the same as running a command.
SHELL_PROCESSES = frozenset({
    "cmd.exe", "powershell.exe", "powershell_ise.exe", "pwsh.exe", "windowsterminal.exe", "wt.exe",
    "openconsole.exe", "conhost.exe", "wsl.exe", "wslhost.exe", "bash.exe", "mintty.exe", "git-bash.exe",
    "ubuntu.exe", "alacritty.exe", "wezterm-gui.exe", "putty.exe", "ssh.exe", "wscript.exe", "cscript.exe",
    "mshta.exe", "regedit.exe", "mmc.exe", "taskmgr.exe",
})
# Editors with a built-in terminal: we can't tell whether it has the focus.
EDITOR_PROCESSES = frozenset({
    "code.exe", "code - insiders.exe", "cursor.exe", "windsurf.exe", "antigravity.exe", "antigravity ide.exe",
    "devenv.exe", "pycharm64.exe", "idea64.exe", "webstorm64.exe", "studio64.exe", "claude.exe",
})
# Start menu search, the Run dialog and the Explorer address bar all launch what is typed.
LAUNCHER_PROCESSES = frozenset({
    "explorer.exe", "searchhost.exe", "searchapp.exe", "startmenuexperiencehost.exe",
    "shellexperiencehost.exe", "powertoys.powerlauncher.exe", "microsoft.cmdpal.ui.exe",
})
NO_TYPING_PROCESSES = SHELL_PROCESSES | EDITOR_PROCESSES | LAUNCHER_PROCESSES
# Any console program (e.g. python.exe) shows up under one of these window classes.
CONSOLE_CLASSES = frozenset({"consolewindowclass", "cascadia_hosting_window_class", "mintty"})

# Opening one of these shows it. Scripts, programs, shortcuts, HTML and macro documents are left out.
OPENABLE_EXTENSIONS = frozenset({
    ".txt", ".md", ".csv", ".log", ".pdf", ".rtf",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp",
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".heic", ".tif", ".tiff",
    ".mp3", ".wav", ".flac", ".m4a", ".ogg", ".mp4", ".mkv", ".mov", ".avi", ".webm",
})


def check_can_type_into(process: str, window_class: str) -> None:
    if not process:
        raise AgentError("Can't tell which app has the focus, so nothing was typed.")
    if process.lower() in NO_TYPING_PROCESSES or window_class.lower() in CONSOLE_CLASSES:
        raise AgentError(f"Typing into {process} is blocked because it could run the text as a command.")


def normalise_url(url: str) -> str:
    """Returns an absolute http(s) URL or raises."""
    url = url.strip()
    if re.search(r"[\x00-\x20\x7f\"'<>\\^`{|}]", url):
        raise AgentError("That web address contains characters that aren't allowed.")
    if "://" not in url:
        # 'example.com:8080' is a host with a port, 'javascript:...' is a scheme
        if re.match(r"[a-z][a-z0-9+.-]*:(?!\d+(/|$))", url, re.IGNORECASE):
            raise AgentError("Only http and https addresses can be opened.")
        url = "https://" + url
    try:
        parts = urlsplit(url)
        host, _ = parts.hostname, parts.port
    except ValueError:
        raise AgentError("That isn't a valid web address.") from None
    if parts.scheme.lower() not in ("http", "https"):
        raise AgentError("Only http and https addresses can be opened.")
    if parts.username is not None or parts.password is not None:
        raise AgentError("Web addresses containing a username or password can't be opened.")
    if not host or not ("." in host or host == "localhost" or ":" in host):
        raise AgentError("That isn't a valid web address.")
    return url


def check_openable(path: str, roots: list[Path]) -> Path:
    """Returns the real path if it is an existing document or media file inside one of the roots."""
    # Checked first: merely looking at a network path sends Windows credentials to that server
    if path.startswith(("\\\\", "//", "\\/", "/\\")):
        raise AgentError("Network paths can't be opened.")
    if ":" in path[2:]:
        raise AgentError("That isn't a valid file path.")
    candidate = Path(path)
    if not candidate.is_absolute():
        raise AgentError("The file path must be absolute.")
    if not any(candidate.is_relative_to(root) for root in roots):
        raise AgentError("Only files in your personal folders can be opened.")
    real = candidate.resolve()  # follow links before trusting the location or the extension
    if not any(real.is_relative_to(root.resolve()) for root in roots):
        raise AgentError("Only files in your personal folders can be opened.")
    if real.suffix.lower() not in OPENABLE_EXTENSIONS:
        raise AgentError(f"Files of type '{real.suffix or 'none'}' can't be opened by the agent.")
    if not real.is_file():
        raise AgentError("That file doesn't exist.")
    return real
