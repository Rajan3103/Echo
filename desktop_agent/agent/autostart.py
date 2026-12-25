"""Starting Echo when you sign in to Windows. Only you can change this: no tool reaches it."""
import sys
import winreg
from pathlib import Path

from . import paths
from .errors import AgentError

_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
# Where Task Manager > Startup apps notes that you turned an entry off
_APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"


def _read(key: str):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            return winreg.QueryValueEx(handle, paths.NAME)[0]
    except OSError:
        return None


def _delete(key: str) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as handle:
            winreg.DeleteValue(handle, paths.NAME)
    except FileNotFoundError:
        pass


def available() -> bool:
    return paths.FROZEN


def enabled() -> bool:
    off = _read(_APPROVED)
    return _read(_RUN) is not None and not (isinstance(off, bytes) and off and off[0] & 1)


def set_enabled(on: bool) -> None:
    try:
        _delete(_APPROVED)
        if not on:
            _delete(_RUN)
            return
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN) as handle:
            program = Path(sys.executable).with_name("Echo.exe")
            winreg.SetValueEx(handle, paths.NAME, 0, winreg.REG_SZ, f'"{program}" --hidden')
    except OSError as e:
        raise AgentError(f"Windows didn't let Echo change its startup setting: {e.strerror}") from e
