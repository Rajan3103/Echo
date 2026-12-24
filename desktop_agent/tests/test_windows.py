"""WindowsOS itself, with the Windows calls underneath it mocked."""
import ast
import os
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from agent import windows
from agent.errors import AgentError
from agent.windows import WindowsOS

AGENT_DIR = Path(windows.__file__).parent


@pytest.fixture
def startfile(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(os, "startfile", mock)
    return mock


@pytest.fixture
def dll(monkeypatch):
    """Replaces every raw user32/powrprof/dwmapi call."""
    mock = MagicMock()
    mock.user32.SendInput.side_effect = lambda count, array, size: count
    monkeypatch.setattr(windows.ctypes, "windll", mock)
    monkeypatch.setattr(windows.time, "sleep", Mock())
    return mock


def test_no_code_path_can_start_a_shell():
    banned_calls = {"system", "popen", "eval", "exec", "Popen", "run_command", "WinExec", "ShellExecute", "CreateProcess"}
    for file in [*AGENT_DIR.rglob("*.py"), AGENT_DIR.parent / "main.py"]:
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] + [getattr(node, "module", None) or ""]
                assert "subprocess" not in names, file
            if isinstance(node, ast.Call):
                name = getattr(node.func, "attr", getattr(node.func, "id", None))
                if name == "exec" and isinstance(node.func, ast.Attribute) and not node.args:
                    continue  # Qt's app.exec() runs the window
                assert name not in banned_calls, f"{file.name}:{node.lineno} calls {name}"


def test_tools_reach_windows_only_through_the_guard():
    tree = ast.parse((AGENT_DIR / "tools.py").read_text(encoding="utf-8"))
    imported = {(getattr(n, "module", None) or "") for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    imported |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert imported == {"os", "time", "datetime", "pathlib", "typing", "urllib.parse", "pydantic",
                        "errors", "gate", "registry", "safety"}
    os_functions = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
                    and isinstance(n.value, ast.Name) and n.value.id == "os"}
    assert os_functions == {"walk"}
    attributes = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert not attributes & {"unlink", "rmdir", "rename", "replace_with", "write_text", "write_bytes", "_real", "_approved"}


def test_launch_uses_the_registered_path(dll, monkeypatch, startfile, tmp_path):
    exe = tmp_path / "chrome.exe"
    exe.touch()
    monkeypatch.setattr(windows.winreg, "QueryValue", Mock(return_value=f'"{exe}"'))
    assert WindowsOS().launch("chrome.exe", None)
    startfile.assert_called_once_with(str(exe))


def test_launch_ignores_current_folder(dll, monkeypatch, startfile, tmp_path):
    (tmp_path / "chrome.exe").touch()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(windows.winreg, "QueryValue", Mock(side_effect=FileNotFoundError))
    assert not WindowsOS().launch("chrome.exe", None)
    startfile.assert_not_called()


def test_launch_store_app(dll, monkeypatch, startfile):
    lookup = Mock()
    monkeypatch.setattr(windows.shell, "SHCreateItemFromParsingName", lookup)
    assert WindowsOS().launch(None, "Some.App!App")
    startfile.assert_called_once_with("shell:AppsFolder\\Some.App!App")
    lookup.side_effect = windows.pywintypes.com_error
    assert not WindowsOS().launch(None, "Some.App!App")


def test_open_url_only_takes_web_addresses(dll, startfile):
    WindowsOS().open_url("https://example.com")
    startfile.assert_called_once_with("https://example.com")
    with pytest.raises(ValueError):
        WindowsOS().open_url("calc.exe")


def _sent(dll):
    """(virtual key, scan code, flags) of everything sent."""
    return [(e.u.ki.wVk, e.u.ki.wScan, e.u.ki.dwFlags) for c in dll.user32.SendInput.call_args_list for e in c.args[1]]


def test_type_text_sends_unicode(dll):
    assert WindowsOS().type_text("é\n👋", lambda: True) == 3
    assert _sent(dll) == [
        (0, 0xE9, 4), (0, 0xE9, 6), (0x0D, 0, 0), (0x0D, 0, 2),
        (0, 0xD83D, 4), (0, 0xD83D, 6), (0, 0xDC4B, 4), (0, 0xDC4B, 6),
    ]


def test_type_text_stops_when_not_allowed(dll):
    allowed = iter([True, True, False])
    assert WindowsOS().type_text("hello", lambda: next(allowed)) == 2
    assert len(_sent(dll)) == 4


def test_blocked_key_press_is_an_error(dll):
    dll.user32.SendInput.side_effect = None
    dll.user32.SendInput.return_value = 0
    with pytest.raises(AgentError):
        WindowsOS().press_media_key("next")


def test_media_key(dll):
    WindowsOS().press_media_key("play_pause")
    assert _sent(dll) == [(0xB3, 0, 0), (0xB3, 0, 2)]


def test_volume(dll, monkeypatch):
    speaker = Mock()
    speaker.GetMasterVolumeLevelScalar.return_value = 0.4
    speaker.GetMute.return_value = 1
    monkeypatch.setattr(windows.AudioUtilities, "GetSpeakers", lambda: Mock(EndpointVolume=speaker))
    system = WindowsOS()
    assert system.get_volume() == (40, True)
    system.set_volume(25)
    speaker.SetMasterVolumeLevelScalar.assert_called_once_with(0.25, None)


def test_brightness_unsupported(dll, monkeypatch):
    monkeypatch.setattr(windows.sbc, "get_brightness", Mock(side_effect=windows.sbc.ScreenBrightnessError))
    with pytest.raises(AgentError):
        WindowsOS().get_brightness()


def _power(dll, s3, modern_standby):
    def fill(buffer):
        buffer[5], buffer[20] = bytes([s3]), bytes([modern_standby])
        return 1
    dll.powrprof.GetPwrCapabilities.side_effect = fill


def test_sleep_picks_the_supported_method(dll, monkeypatch):
    post = Mock()
    monkeypatch.setattr(windows.win32gui, "PostMessage", post)
    system = WindowsOS()

    _power(dll, s3=1, modern_standby=0)
    system.sleep()
    dll.powrprof.SetSuspendState.assert_called_once_with(False, False, False)
    post.assert_not_called()

    _power(dll, s3=0, modern_standby=1)
    system.sleep()
    dll.user32.LockWorkStation.assert_called_once()
    assert post.call_args.args[1:] == (0x0112, 0xF170, 2)

    _power(dll, s3=0, modern_standby=0)
    with pytest.raises(AgentError):
        system.sleep()


def test_shutdown_is_not_forced(dll, monkeypatch):
    monkeypatch.setattr(windows, "win32security", Mock())
    api = Mock()
    monkeypatch.setattr(windows, "win32api", api)
    WindowsOS().shutdown(45)
    _, _, delay, force, reboot = api.InitiateSystemShutdown.call_args.args
    assert (delay, force, reboot) == (45, False, False)

    api.AbortSystemShutdown.side_effect = windows.pywintypes.error(1116, "x", "No shutdown")
    with pytest.raises(AgentError, match="no shutdown"):
        WindowsOS().cancel_shutdown()


def test_battery_without_estimate(dll, monkeypatch):
    battery = Mock(percent=99.6, power_plugged=True, secsleft=windows.psutil.POWER_TIME_UNLIMITED)
    monkeypatch.setattr(windows.psutil, "sensors_battery", lambda: battery)
    assert WindowsOS().battery() == {"percent": 100, "plugged_in": True, "minutes_left": None}
    monkeypatch.setattr(windows.psutil, "sensors_battery", lambda: None)
    assert WindowsOS().battery() is None
