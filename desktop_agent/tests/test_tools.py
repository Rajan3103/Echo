from unittest.mock import Mock, call

import pytest

from agent.registry import Agent
from agent.windows import Window
from tests.conftest import NOTEPAD, TERMINAL

HOSTILE = ['chrome & calc.exe', 'chrome"; shutdown /s', "$(calc)", "cmd", "powershell", "C:\\Windows\\System32\\calc.exe",
           "..\\evil.exe", "shell:startup", "calc.exe"]


# --- Registry ---

@pytest.mark.parametrize("name, arguments", [
    ("set_volume", {"level": 101}), ("set_volume", {}), ("set_volume", {"level": 1, "change": 1}),
    ("set_volume", {"level": "loud"}), ("open_app", {}), ("open_app", {"app": "chrome", "flags": "--x"}),
    ("media_key", {"action": "eject"}), ("shutdown_computer", {"delay_seconds": 0}),
    ("search_in_browser", {"query": "x", "engine": "evil"}), ("list_apps", {"extra": 1}), ("open_app", ["chrome"]),
])
def test_invalid_arguments_never_reach_windows(agent, fake_os, name, arguments):
    result = agent.execute(name, arguments)
    assert not result.ok and "Invalid arguments" in result.message
    assert fake_os.mock_calls == []


def test_unknown_tool(agent):
    assert not agent.execute("run_command", {"command": "dir"}).ok


def test_unexpected_errors_become_results(agent, fake_os):
    fake_os.lock.side_effect = RuntimeError("boom")
    result = agent.execute("lock_screen")
    assert not result.ok and "boom" in result.message


@pytest.mark.parametrize("name, method", [("sleep_computer", "sleep"), ("shutdown_computer", "shutdown")])
def test_power_tools_need_confirmation(agent, fake_os, name, method):
    assert not agent.execute(name).ok  # refused by default
    getattr(fake_os, method).assert_not_called()

    agent.ask = Mock(return_value="yes")
    assert agent.execute(name).ok
    getattr(fake_os, method).assert_called_once()


def test_dry_run_touches_nothing(fake_os, agent):
    dry = Agent(agent.context, dry_run=True)
    assert "[dry run]" in dry.execute("lock_screen").message
    assert not dry.execute("set_volume", {"level": 500}).ok
    assert fake_os.mock_calls == []


def test_schemas_describe_every_tool(agent):
    schemas = {s["function"]["name"]: s["function"] for s in agent.schemas()}
    assert set(schemas) == set(agent.tools)
    assert schemas["open_app"]["parameters"]["required"] == ["app"]
    assert all(s["description"] for s in schemas.values())


# --- Apps ---

@pytest.mark.parametrize("name", ["Chrome", "google chrome", "  GOOGLE   Chrome "])
def test_open_app_uses_the_allowlisted_target(agent, fake_os, name):
    assert agent.execute("open_app", {"app": name}).ok
    fake_os.launch.assert_called_once_with("chrome.exe", None)


@pytest.mark.parametrize("name", HOSTILE)
@pytest.mark.parametrize("tool", ["open_app", "close_app"])
def test_apps_outside_the_allowlist_are_refused(agent, fake_os, tool, name):
    result = agent.execute(tool, {"app": name})
    assert not result.ok and "allowlist" in result.message
    fake_os.launch.assert_not_called()
    fake_os.request_close.assert_not_called()


def test_open_app_not_installed(agent, fake_os):
    fake_os.launch.return_value = False
    assert "isn't installed" in agent.execute("open_app", {"app": "opera"}).message


def test_list_apps(agent, fake_os):
    fake_os.is_installed.side_effect = lambda exe, aumid: exe == "chrome.exe"
    apps = agent.execute("list_apps").data["apps"]
    assert apps["Chrome"] is True and apps["Edge"] is False


def test_close_app_closes_only_its_own_windows(agent, fake_os):
    assert agent.execute("close_app", {"app": "chrome"}).ok
    assert fake_os.request_close.call_args_list == [call(2), call(3)]


def test_close_app_reports_windows_left_open(agent, fake_os):
    fake_os.wait_until_closed.return_value = [1]
    result = agent.execute("close_app", {"app": "notepad"})
    assert not result.ok and "still open" in result.message


def test_close_app_without_windows(agent, fake_os):
    assert "no open windows" in agent.execute("close_app", {"app": "word"}).message
    fake_os.request_close.assert_not_called()


def test_store_and_explorer_windows_are_told_apart(agent, fake_os):
    fake_os.list_windows.return_value = [
        Window(10, "Calculator", "ApplicationFrameHost.exe", "ApplicationFrameWindow"),
        Window(11, "Settings", "ApplicationFrameHost.exe", "ApplicationFrameWindow"),
        Window(12, "Downloads", "explorer.exe", "CabinetWClass"),
        Window(13, "Taskbar", "explorer.exe", "Shell_TrayWnd"),
    ]
    agent.execute("close_app", {"app": "calculator"})
    agent.execute("close_app", {"app": "file explorer"})
    assert fake_os.request_close.call_args_list == [call(10), call(12)]


# --- Web ---

@pytest.mark.parametrize("site, url", [
    ("YouTube", "https://www.youtube.com"), ("github.com", "https://github.com"),
    ("http://example.com/a?b=c", "http://example.com/a?b=c"), ("example.com:8080/x", "https://example.com:8080/x"),
    ("localhost:3000", "https://localhost:3000"),
])
def test_open_website(agent, fake_os, site, url):
    assert agent.execute("open_website", {"site": site}).ok
    fake_os.open_url.assert_called_once_with(url)


@pytest.mark.parametrize("site", [
    "file:///C:/Windows/System32/calc.exe", "javascript:alert(1)", "ms-settings:privacy", "shell:startup",
    "C:\\Windows\\System32\\calc.exe", "https://user:pw@example.com", "https://a.com/ & calc", 'https://a.com/"x',
    "https://a.com\ncalc", "\\\\server\\share", "nonsense", "https://", "https://a.com:99999",
])
def test_unsafe_addresses_are_refused(agent, fake_os, site):
    assert not agent.execute("open_website", {"site": site}).ok
    fake_os.open_url.assert_not_called()


def test_web_search_encodes_the_query(agent, fake_os):
    agent.execute("search_in_browser", {"query": 'c++ & "calc" #1', "engine": "bing"})
    fake_os.open_url.assert_called_once_with("https://www.bing.com/search?q=c%2B%2B+%26+%22calc%22+%231")


# --- Sound and screen ---

@pytest.mark.parametrize("tool, method", [("set_volume", "set_volume"), ("set_brightness", "set_brightness")])
@pytest.mark.parametrize("arguments, expected", [
    ({"level": 0}, 0), ({"level": 40}, 40), ({"change": 10}, 60), ({"change": -80}, 0), ({"change": 90}, 100),
])
def test_levels(agent, fake_os, tool, method, arguments, expected):
    assert agent.execute(tool, arguments).ok
    getattr(fake_os, method).assert_called_once_with(expected)


def test_reading_levels_and_mute(agent, fake_os):
    fake_os.get_volume.return_value = (30, True)
    assert agent.execute("get_volume").message == "Volume is 30% (muted)."
    assert agent.execute("get_brightness").data == {"level": 50}
    agent.execute("set_mute", {"muted": False})
    fake_os.set_mute.assert_called_once_with(False)


@pytest.mark.parametrize("action", ["play_pause", "next", "previous", "stop"])
def test_media_keys(agent, fake_os, action):
    assert agent.execute("media_key", {"action": action}).ok
    fake_os.press_media_key.assert_called_once_with(action)


def test_screenshot_goes_to_pictures(agent, fake_os, home):
    assert agent.execute("take_screenshot").ok
    path = fake_os.screenshot.call_args.args[0]
    assert path.parent == home / "Echo Screenshots" and path.suffix == ".png"


# --- Windows, typing, clipboard ---

@pytest.mark.parametrize("name, handle", [
    ("notepad", 1), ("chrome", 2), ("news", 3), ("notes.txt - notepad", 1), ("inbox", 2),
])
def test_switch_window(agent, fake_os, name, handle):
    assert agent.execute("switch_window", {"window": name}).ok
    fake_os.focus_window.assert_called_once_with(handle)


def test_switch_window_failures(agent, fake_os):
    assert "No open window" in agent.execute("switch_window", {"window": "photoshop"}).message
    fake_os.focus_window.return_value = False
    assert not agent.execute("switch_window", {"window": "notepad"}).ok


def test_list_windows(agent):
    assert len(agent.execute("list_windows").data["windows"]) == 4


def test_type_into_named_and_active_window(yes_agent, fake_os):
    agent = yes_agent
    assert agent.execute("type_text", {"text": "héllo 👋\r\nbye", "window": "notepad"}).ok
    fake_os.focus_window.assert_called_with(NOTEPAD.handle)
    assert fake_os.type_text.call_args.args[0] == "héllo 👋\nbye"
    assert agent.execute("type_text", {"text": "x"}).ok


@pytest.mark.parametrize("window", [
    TERMINAL,
    Window(5, "cmd", "cmd.exe", "ConsoleWindowClass"),
    Window(6, "python", "python.exe", "ConsoleWindowClass"),
    Window(7, "app.py - Visual Studio Code", "Code.exe", "Chrome_WidgetWin_1"),
    Window(8, "Run", "explorer.exe", "#32770"),
    Window(9, "Search", "SearchHost.exe", "Windows.UI.Core.CoreWindow"),
    Window(10, "Unknown", "", "Whatever"),
])
def test_never_types_where_text_could_run(yes_agent, fake_os, window):
    agent = yes_agent
    fake_os.foreground_window.return_value = window
    fake_os.list_windows.return_value = [window]
    assert not agent.execute("type_text", {"text": "calc\n"}).ok
    assert not agent.execute("type_text", {"text": "calc\n", "window": window.title}).ok
    fake_os.type_text.assert_not_called()
    fake_os.focus_window.assert_not_called()


def test_typing_stops_when_the_focus_moves(yes_agent, fake_os):
    agent = yes_agent
    fake_os.foreground_window.side_effect = [NOTEPAD, TERMINAL]
    result = agent.execute("type_text", {"text": "hello"})
    assert not result.ok and "0 of 5" in result.message


def test_type_rejects_control_characters(agent, fake_os):
    assert not agent.execute("type_text", {"text": "a\x1bb"}).ok
    fake_os.type_text.assert_not_called()


def test_clipboard(agent, fake_os):
    fake_os.read_clipboard.return_value = "copied"
    assert agent.execute("read_clipboard").data == {"text": "copied"}
    agent.execute("write_clipboard", {"text": "new"})
    fake_os.write_clipboard.assert_called_once_with("new")


# --- Files ---

def test_find_files(agent, home):
    (home / "sub").mkdir()
    (home / ".hidden").mkdir()
    for name in ("Budget Report 2026.xlsx", "sub/report budget.pdf", "other.txt", ".hidden/budget report.txt"):
        (home / name).touch()
    result = agent.execute("find_files", {"name": "budget report"})
    assert {f.rsplit("\\", 1)[-1] for f in result.data["files"]} == {"Budget Report 2026.xlsx", "report budget.pdf"}
    limited = agent.execute("find_files", {"name": "budget report", "limit": 1})
    assert len(limited.data["files"]) == 1 and limited.data["stopped_early"]


def test_open_file_by_path_and_name(agent, fake_os, home):
    file = home / "notes.txt"
    file.touch()
    (home / "old notes.txt").touch()
    for value in (str(file), "notes.txt", "notes"):  # an exact name beats a partial one
        assert agent.execute("open_file", {"file": value}).ok
        fake_os.open_file.assert_called_with(file.resolve())


def test_open_file_asks_when_ambiguous(agent, fake_os, home):
    (home / "plan a.txt").touch()
    (home / "plan b.txt").touch()
    result = agent.execute("open_file", {"file": "plan"})
    assert not result.ok and "plan a.txt" in result.message and "plan b.txt" in result.message
    fake_os.open_file.assert_not_called()


@pytest.mark.parametrize("name", ["run.exe", "run.bat", "run.ps1", "run.py", "run.lnk", "page.html", "macro.docm", "noext"])
def test_programs_and_scripts_are_never_opened(agent, fake_os, home, name):
    (home / name).touch()
    assert "can't be opened" in agent.execute("open_file", {"file": str(home / name)}).message
    fake_os.open_file.assert_not_called()


def test_files_outside_personal_folders_are_refused(agent, fake_os, home, tmp_path):
    (tmp_path / "secret.txt").touch()
    (home / "ok.txt").touch()
    for path in (str(tmp_path / "secret.txt"), str(home / ".." / "secret.txt"), "\\\\server\\share\\a.txt",
                 "//server/share/a.txt", "\\\\?\\C:\\a.txt", "sub\\a.txt", str(home / "ok.txt") + ":stream.txt",
                 str(home / "missing.txt")):
        assert not agent.execute("open_file", {"file": path}).ok, path
    fake_os.open_file.assert_not_called()


# --- System ---

def test_battery(agent, fake_os):
    fake_os.battery.return_value = {"percent": 80, "plugged_in": False, "minutes_left": 125}
    assert agent.execute("battery_status").message == "Battery is at 80%, on battery. About 2h 5m left."
    fake_os.battery.return_value = None
    assert not agent.execute("battery_status").ok


def test_system_info_and_lock(agent, fake_os):
    fake_os.system_info.return_value = {"cpu_percent": 5}
    assert agent.execute("system_info").message == "cpu percent: 5"
    assert agent.execute("lock_screen").ok
    fake_os.lock.assert_called_once_with()


def test_shutdown_delay_and_cancel(agent, fake_os):
    agent.ask = lambda action, seconds, stop: "yes"
    assert agent.execute("shutdown_computer", {"delay_seconds": 60}).ok
    fake_os.shutdown.assert_called_once_with(60)
    assert agent.execute("cancel_shutdown").ok
    fake_os.cancel_shutdown.assert_called_once_with()
