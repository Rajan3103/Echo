"""Every call into Windows lives here, so tests can replace this one class.

Nothing in this file starts a shell. Programs are opened with os.startfile on a target that
comes from the allowlist, and everything else goes through Windows APIs.
"""
import ctypes
import os
import platform
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import psutil
import pythoncom
import pyperclip
import pywintypes
import screen_brightness_control as sbc
import win32api
import win32con
import win32gui
import win32process
import win32security
import winreg
from PIL import ImageGrab
from pycaw.pycaw import AudioUtilities
from win32com.shell import shell, shellcon

from .errors import AgentError

MEDIA_KEYS = {
    "play_pause": win32con.VK_MEDIA_PLAY_PAUSE,
    "next": win32con.VK_MEDIA_NEXT_TRACK,
    "previous": win32con.VK_MEDIA_PREV_TRACK,
    "stop": 0xB2,  # VK_MEDIA_STOP
}

_ULONG_PTR = ctypes.c_size_t
_KEYEVENTF_KEYUP = 0x0002
_KEYEVENTF_UNICODE = 0x0004
_DWMWA_CLOAKED = 14
_SC_MONITORPOWER = 0xF170


class _KeyboardInput(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", _ULONG_PTR)]


class _MouseInput(ctypes.Structure):  # only here to give the union its real size
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", _ULONG_PTR)]


class _InputUnion(ctypes.Union):
    _fields_ = [("ki", _KeyboardInput), ("mi", _MouseInput)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _InputUnion)]


@dataclass(frozen=True)
class Window:
    handle: int
    title: str
    process: str
    class_name: str


def _key_events(vk: int, scan: int = 0, flags: int = 0) -> list[_Input]:
    return [_Input(type=1, u=_InputUnion(ki=_KeyboardInput(vk, scan, flags | up, 0, 0)))
            for up in (0, _KEYEVENTF_KEYUP)]


def _send(events: list[_Input]) -> None:
    array = (_Input * len(events))(*events)
    if ctypes.windll.user32.SendInput(len(events), array, ctypes.sizeof(_Input)) != len(events):
        raise AgentError("Windows blocked the key press.")


class WindowsOS:
    def __init__(self):
        # Without this, screenshots are cropped on scaled displays
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except OSError:
            pass  # already set

    def prepare_thread(self) -> None:
        """Must run once on every thread that uses this class."""
        pythoncom.CoInitialize()

    # --- Apps, websites and files ---

    def _launch_target(self, exe: Optional[str], aumid: Optional[str]) -> Optional[str]:
        """Absolute launch target, or None if it isn't installed."""
        if aumid:
            target = f"shell:AppsFolder\\{aumid}"
            try:
                shell.SHCreateItemFromParsingName(target, None, shell.IID_IShellItem)
            except pywintypes.com_error:
                return None
            return target
        if os.path.isabs(exe):
            return exe if os.path.isfile(exe) else None
        # Only the registry is consulted: PATH and the current folder could hold an impostor
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                path = winreg.QueryValue(hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}")
            except OSError:
                continue
            path = os.path.expandvars(path.strip().strip('"'))
            if os.path.isabs(path) and os.path.isfile(path):
                return path
        return None

    def is_installed(self, exe: Optional[str], aumid: Optional[str]) -> bool:
        return self._launch_target(exe, aumid) is not None

    def launch(self, exe: Optional[str], aumid: Optional[str]) -> bool:
        target = self._launch_target(exe, aumid)
        if target is None:
            return False
        os.startfile(target)
        return True

    def open_url(self, url: str) -> None:
        if not url.lower().startswith(("http://", "https://")):
            raise ValueError("not a web address")
        os.startfile(url)

    def open_file(self, path: Path) -> None:
        os.startfile(str(path))

    def user_folders(self) -> list[Path]:
        folders = []
        for folder_id in (shellcon.FOLDERID_Desktop, shellcon.FOLDERID_Documents, shellcon.FOLDERID_Downloads,
                          shellcon.FOLDERID_Pictures, shellcon.FOLDERID_Music, shellcon.FOLDERID_Videos):
            try:
                folders.append(Path(shell.SHGetKnownFolderPath(folder_id)))
            except pywintypes.com_error:
                continue
        return folders

    def pictures_folder(self) -> Path:
        return Path(shell.SHGetKnownFolderPath(shellcon.FOLDERID_Pictures))

    # --- Windows ---

    def _window(self, handle: int) -> Window:
        try:
            process = psutil.Process(win32process.GetWindowThreadProcessId(handle)[1]).name()
        except (psutil.Error, pywintypes.error, ValueError):
            process = ""
        return Window(handle, win32gui.GetWindowText(handle), process, win32gui.GetClassName(handle))

    @staticmethod
    def _is_own(handle: int) -> bool:
        """Echo's own window is hidden from the tools, so the AI can't type requests or a yes into it."""
        return win32process.GetWindowThreadProcessId(handle)[1] == os.getpid()

    def list_windows(self) -> list[Window]:
        """Visible top-level windows of other programs, front to back."""
        handles: list[int] = []

        def visit(handle, _):
            cloaked = wintypes.DWORD()
            ctypes.windll.dwmapi.DwmGetWindowAttribute(
                wintypes.HWND(handle), _DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if (win32gui.IsWindowVisible(handle) and win32gui.GetWindowText(handle) and not cloaked.value
                    and not self._is_own(handle)):
                handles.append(handle)
            return True

        win32gui.EnumWindows(visit, None)
        windows = []
        for handle in handles:
            try:
                windows.append(self._window(handle))
            except pywintypes.error:
                continue  # closed in the meantime
        return [w for w in windows if w.class_name != "Progman"]  # the desktop itself

    def foreground_window(self) -> Optional[Window]:
        handle = win32gui.GetForegroundWindow()
        try:
            return self._window(handle) if handle and not self._is_own(handle) else None
        except pywintypes.error:
            return None

    def focus_window(self, handle: int) -> bool:
        try:
            if win32gui.IsIconic(handle):
                win32gui.ShowWindow(handle, win32con.SW_RESTORE)
            if win32gui.GetForegroundWindow() != handle:
                # Windows only lets a process that just received input change the foreground window.
                # An unassigned key satisfies that without triggering menus.
                _send(_key_events(0xE8))
                win32gui.SetForegroundWindow(handle)
        except pywintypes.error:
            pass  # the check below decides
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            if win32gui.GetForegroundWindow() == handle:
                return True
            time.sleep(0.05)
        return False

    def request_close(self, handle: int) -> None:
        """Same as clicking the X, so the app can still ask to save."""
        try:
            win32gui.PostMessage(handle, win32con.WM_CLOSE, 0, 0)
        except pywintypes.error as e:
            raise AgentError(f"Windows refused to close the window: {e.strerror}") from e

    def wait_until_closed(self, handles: list[int], timeout: float = 3) -> list[int]:
        """Returns the windows that are still open after the timeout."""
        deadline = time.monotonic() + timeout
        while True:
            left = [h for h in handles if win32gui.IsWindow(h) and win32gui.IsWindowVisible(h)]
            if not left or time.monotonic() > deadline:
                return left
            time.sleep(0.1)

    # --- Keyboard and clipboard ---

    def type_text(self, text: str, still_allowed: Callable[[], bool]) -> int:
        """Types any Unicode text and returns how many characters were sent.

        still_allowed runs before every character, so typing stops if the focus moves.
        """
        for count, char in enumerate(text):
            if not still_allowed():
                return count
            if char == "\n":
                events = _key_events(win32con.VK_RETURN)
            elif char == "\t":
                events = _key_events(win32con.VK_TAB)
            else:
                units = char.encode("utf-16-le")
                events = [event for i in range(0, len(units), 2)
                          for event in _key_events(0, int.from_bytes(units[i:i + 2], "little"), _KEYEVENTF_UNICODE)]
            _send(events)
            time.sleep(0.005)
        return len(text)

    def press_media_key(self, key: str) -> None:
        _send(_key_events(MEDIA_KEYS[key]))

    def read_clipboard(self) -> str:
        return pyperclip.paste()

    def write_clipboard(self, text: str) -> None:
        pyperclip.copy(text)

    # --- Sound, screen ---

    @staticmethod
    def _speaker():
        speakers = AudioUtilities.GetSpeakers()
        if speakers is None:
            raise AgentError("No sound output device was found.")
        return speakers.EndpointVolume

    def get_volume(self) -> tuple[int, bool]:
        speaker = self._speaker()
        return round(speaker.GetMasterVolumeLevelScalar() * 100), bool(speaker.GetMute())

    def set_volume(self, percent: int) -> None:
        self._speaker().SetMasterVolumeLevelScalar(percent / 100, None)

    def set_mute(self, muted: bool) -> None:
        self._speaker().SetMute(int(muted), None)

    def get_brightness(self) -> int:
        try:
            return sbc.get_brightness(display=0)[0]
        except (sbc.ScreenBrightnessError, IndexError) as e:
            raise AgentError("This display doesn't support brightness control.") from e

    def set_brightness(self, percent: int) -> None:
        try:
            sbc.set_brightness(percent, display=0)
        except sbc.ScreenBrightnessError as e:
            raise AgentError("This display doesn't support brightness control.") from e

    def screenshot(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            ImageGrab.grab(all_screens=True).save(path)
        except OSError as e:
            raise AgentError(f"The screenshot failed: {e}") from e

    # --- System ---

    def battery(self) -> Optional[dict]:
        battery = psutil.sensors_battery()
        if battery is None:
            return None
        minutes = battery.secsleft // 60 if battery.secsleft and battery.secsleft > 0 else None
        return {"percent": round(battery.percent), "plugged_in": bool(battery.power_plugged), "minutes_left": minutes}

    def system_info(self) -> dict:
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        gb = 1024 ** 3
        return {
            "computer": platform.node(),
            "windows": f"{platform.release()} (build {platform.version()})",
            "cpu_percent": psutil.cpu_percent(interval=0.5),
            "cpu_cores": psutil.cpu_count(),
            "memory_used_gb": round(memory.used / gb, 1),
            "memory_total_gb": round(memory.total / gb, 1),
            "disk_free_gb": round(disk.free / gb, 1),
            "disk_total_gb": round(disk.total / gb, 1),
            "uptime_hours": round((time.time() - psutil.boot_time()) / 3600, 1),
        }

    def lock(self) -> None:
        if not ctypes.windll.user32.LockWorkStation():
            raise AgentError("Windows refused to lock the screen.")

    def sleep(self) -> None:
        capabilities = ctypes.create_string_buffer(256)  # SYSTEM_POWER_CAPABILITIES
        if not ctypes.windll.powrprof.GetPwrCapabilities(capabilities):
            raise AgentError("Couldn't read this computer's sleep support.")
        has_s3, modern_standby = capabilities[5] != b"\0", capabilities[20] != b"\0"
        if has_s3:
            if not ctypes.windll.powrprof.SetSuspendState(False, False, False):
                raise AgentError("Windows refused to sleep.")
        elif modern_standby:
            # These laptops have no classic sleep state: they enter standby when the display turns off
            self.lock()
            time.sleep(1)
            win32gui.PostMessage(win32con.HWND_BROADCAST, win32con.WM_SYSCOMMAND, _SC_MONITORPOWER, 2)
        else:
            raise AgentError("This computer doesn't support sleep.")

    @staticmethod
    def _enable_shutdown_privilege() -> None:
        token = win32security.OpenProcessToken(
            win32api.GetCurrentProcess(), win32con.TOKEN_ADJUST_PRIVILEGES | win32con.TOKEN_QUERY)
        privilege = win32security.LookupPrivilegeValue(None, win32con.SE_SHUTDOWN_NAME)
        win32security.AdjustTokenPrivileges(token, False, [(privilege, win32con.SE_PRIVILEGE_ENABLED)])

    def shutdown(self, delay_seconds: int) -> None:
        try:
            self._enable_shutdown_privilege()
            # Not forced, unlike 'shutdown /t N', so apps with unsaved work can hold it up
            win32api.InitiateSystemShutdown(None, "Shutdown requested by the desktop agent", delay_seconds, False, False)
        except pywintypes.error as e:
            raise AgentError(f"Windows refused to shut down: {e.strerror}") from e

    def cancel_shutdown(self) -> None:
        try:
            self._enable_shutdown_privilege()
            win32api.AbortSystemShutdown(None)
        except pywintypes.error as e:
            raise AgentError("There is no shutdown to cancel.") from e
