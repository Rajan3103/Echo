import json

import pytest

from agent.action_log import ActionLog, redact
from agent.brain import Brain
from agent.registry import Agent
from tests.fakes import FakeModel, say, use


@pytest.fixture
def logged(agent, tmp_path):
    agent.log = ActionLog(tmp_path / "logs" / "actions.jsonl", secrets=["my-openai-key"])
    yield agent
    agent.log.close()


def _entries(agent):
    return [json.loads(line) for line in agent.log.path.read_text(encoding="utf-8").splitlines()]


def test_every_outcome_is_logged(logged, fake_os):
    logged.execute("set_volume", {"level": 20})
    logged.execute("shutdown_computer")
    logged.ask = lambda *a: "yes"
    logged.execute("shutdown_computer", source="ai")
    logged.execute("set_volume", {"level": 900})
    logged.execute("nonsense", {"x": 1})
    logged.dry_run = True
    logged.execute("lock_screen")
    logged.dry_run = False
    logged.emergency_stop()
    logged.execute("lock_screen")
    entries = _entries(logged)
    assert [(e["tool"], e["decision"], e["status"]) for e in entries] == [
        ("set_volume", "automatic", "ok"), ("shutdown_computer", "declined", "not done"),
        ("shutdown_computer", "approved", "ok"), ("set_volume", "refused", "not done"),
        ("nonsense", "refused", "not done"), ("lock_screen", "dry run", "dry run"),
        ("lock_screen", "stopped", "not done"),
    ]
    assert entries[0]["arguments"] == {"level": 20} and entries[0]["risk"] == "low" and entries[0]["time"]
    assert entries[2]["source"] == "ai" and entries[2]["risk"] == "power"


def test_typed_and_copied_text_is_never_logged(logged, fake_os):
    logged.ask = lambda *a: "yes"
    fake_os.read_clipboard.return_value = "Tr0ub4dor from clipboard"
    logged.execute("type_text", {"text": "Tr0ub4dor", "window": "notepad"})
    logged.execute("write_clipboard", {"text": "Tr0ub4dor"})
    logged.execute("read_clipboard")
    logged.execute("type_text", {"text": "Tr0ub4dor", "oops": "Tr0ub4dor"})
    logged.execute("made_up", {"Tr0ub4dor password": "Tr0ub4dor"})
    fake_os.type_text.side_effect = RuntimeError("can't type Tr0ub4dor")
    logged.execute("type_text", {"text": "Tr0ub4dor"})
    log = logged.log.path.read_text(encoding="utf-8")
    assert "from clipboard" not in log and "Tr0ub4dor" not in log
    assert "[hidden, 9 characters]" in log


@pytest.mark.parametrize("dry_run", [True, False])
def test_escaped_text_does_not_leak(logged, fake_os, dry_run):
    text = "it's\n\"Tr0ub4dor\"\tx"
    logged.dry_run = dry_run
    logged.ask = lambda *a: "yes"
    fake_os.type_text.side_effect = RuntimeError(repr(text))
    logged.execute("type_text", {"text": text})
    log = logged.log.path.read_text(encoding="utf-8")
    assert "type_text" in log and "Tr0ub4dor" not in log


def test_ai_calls_are_logged(logged):
    Brain(logged, FakeModel(use(("search_in_browser", {"query": "my password is hunter2"})), say("Searching."))).ask("search it")
    entry = _entries(logged)[0]
    assert entry["source"] == "ai" and "hunter2" not in json.dumps(entry)


@pytest.mark.parametrize("text, secret", [
    ("my password is hunter2", "hunter2"), ("Password: hunter2", "hunter2"), ("api_key=abc123def", "abc123def"),
    ("pin 4821", "4821"), ("sk-proj-abcdefgh12345678", "abcdefgh"), ("ghp_abcdefghijklmnop1234", "abcdefghijkl"),
    ("Authorization: Bearer abc.def", "abc.def"), ("eyJhbGciOi.eyJzdWIi.c2lnbmF0", "eyJzdWIi"),
    ("4111 1111 1111 1111", "4111"), ("https://me:hunter2@x.com/a", "hunter2"),
    ("https://x.com/reset?code=99887766#frag99", "99887766"), ("https://x.com/a#frag99", "frag99"),
    ("-----BEGIN RSA PRIVATE KEY-----\nabc\n-----END RSA PRIVATE KEY-----", "abc"), ("uses my-openai-key", "my-openai-key"),
])
def test_redaction(text, secret):
    assert secret not in json.dumps(redact({"a": [text]}, ["my-openai-key"]))


@pytest.mark.parametrize("text", ["Opening Chrome.", "Volume set to 40%.", "https://github.com/python", "C:\\Users\\me\\a.pdf"])
def test_ordinary_text_stays_readable(text):
    assert redact(text) == text


def test_an_unwritable_log_warns_once_and_does_not_break_tools(agent, tmp_path, capsys):
    (tmp_path / "file").touch()
    agent.log = ActionLog(tmp_path / "file" / "log.jsonl")
    assert agent.execute("lock_screen").ok and agent.execute("lock_screen").ok
    assert capsys.readouterr().err.count("can't be written") == 1
