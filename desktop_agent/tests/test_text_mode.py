import builtins

import pytest

from agent import text_mode
from agent.errors import AgentError


@pytest.mark.parametrize("line, expected", [
    ("open chrome", ("open_app", {"app": "chrome"})),
    ("Launch VS Code", ("open_app", {"app": "VS Code"})),
    ("open photoshop", ("open_app", {"app": "photoshop"})),
    ("open youtube", ("open_website", {"site": "youtube"})),
    ("open github.com/python", ("open_website", {"site": "github.com/python"})),
    ("open budget.xlsx", ("open_file", {"file": "budget.xlsx"})),
    ("open C:\\Users\\me\\a.pdf", ("open_file", {"file": "C:\\Users\\me\\a.pdf"})),
    ("open file my notes", ("open_file", {"file": "my notes"})),
    ("close chrome", ("close_app", {"app": "chrome"})),
    ("search cute cats", ("search_in_browser", {"query": "cute cats", "engine": "google"})),
    ("search youtube for lo-fi", ("search_in_browser", {"query": "lo-fi", "engine": "youtube"})),
    ("google weather", ("search_in_browser", {"query": "weather"})),
    ("volume", ("get_volume", {})),
    ("volume to 40%", ("set_volume", {"level": 40})),
    ("Volume up", ("set_volume", {"change": 10})),
    ("brightness down by 25", ("set_brightness", {"change": -25})),
    ("mute", ("set_mute", {"muted": True})),
    ("pause", ("media_key", {"action": "play_pause"})),
    ("take a screenshot", ("take_screenshot", {})),
    ("switch to notepad", ("switch_window", {"window": "notepad"})),
    ("type go into town into notepad", ("type_text", {"text": "go into town", "window": "notepad"})),
    ("type Hello There", ("type_text", {"text": "Hello There"})),
    ("copy Some Text", ("write_clipboard", {"text": "Some Text"})),
    ("find budget report", ("find_files", {"name": "budget report"})),
    ("shut down in 10 minutes", ("shutdown_computer", {"delay_seconds": 600})),
    ("cancel shutdown", ("cancel_shutdown", {})),
    ('call set_volume {"level": 5}', ("set_volume", {"level": 5})),
    ("call lock_screen", ("lock_screen", {})),
])
def test_parse(catalog, line, expected):
    assert text_mode.parse(line, catalog) == expected


@pytest.mark.parametrize("line", ["make me a sandwich", "call set_volume {bad", "call set_volume [1]", "del /s C:\\"])
def test_parse_rejects(catalog, line):
    with pytest.raises(AgentError):
        text_mode.parse(line, catalog)


def test_simple_commands_all_exist(agent):
    for name, arguments in text_mode.SIMPLE.values():
        agent.tools[name].args.model_validate(arguments)


def _run(monkeypatch, agent, *lines):
    answers = iter(lines)

    def fake_input(prompt=""):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError
    monkeypatch.setattr(builtins, "input", fake_input)
    text_mode.run(agent)


def test_dry_run_and_resume_commands(monkeypatch, capsys, agent, fake_os):
    agent.stop.set()
    _run(monkeypatch, agent, "lock", "resume", "dry run on", "lock", "dry run off", "lock")
    output = capsys.readouterr().out
    assert "emergency stop is active" in output and "[dry run] lock_screen" in output
    fake_os.lock.assert_called_once()


def test_loop(monkeypatch, capsys, agent, fake_os):
    _run(monkeypatch, agent, "", "help", "tools", "volume 40", "gibberish", "open cmd", "exit", "lock")
    output = capsys.readouterr().out
    assert "Volume set to 40%." in output
    assert "Error: I don't understand" in output
    assert "allowlist" in output
    fake_os.lock.assert_not_called()  # after exit


@pytest.mark.parametrize("answer, calls", [("y", 1), ("n", 0), ("", 0)])
def test_shutdown_asks_first(monkeypatch, agent, fake_os, answer, calls):
    agent.ask = lambda action, seconds, stop: answer
    _run(monkeypatch, agent, "shutdown")
    assert fake_os.shutdown.call_count == calls
