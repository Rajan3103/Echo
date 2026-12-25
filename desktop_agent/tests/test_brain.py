import json
import time
from dataclasses import replace

import pytest

from agent import text_mode
from agent.brain import Brain
from agent.models import ModelError, ToolCall
from agent.registry import Agent
from tests.fakes import FakeModel, say, use


@pytest.fixture
def make(agent):
    def _make(*script, **options):
        model = FakeModel(*script)
        return Brain(agent, model, **options), model
    return _make


def _results(messages):
    return [json.loads(m["content"]) for m in messages if m["role"] == "tool"]


# --- The loop ---

def test_plain_conversation_uses_no_tools(make, fake_os):
    brain, model = make(say("Good evening. The laptop and I are at your disposal."))
    answer = brain.ask("hello")
    assert answer.text.startswith("Good evening") and answer.actions == [] and not answer.nothing_ran
    assert fake_os.mock_calls == []
    assert "Echo" in model.requests[0]["system"] and "Chrome" in model.requests[0]["system"]
    assert {t["function"]["name"] for t in model.requests[0]["tools"]} == set(brain.agent.tools)


def test_several_steps_with_results_fed_back(make, fake_os):
    brain, model = make(
        use(("battery_status", {})),
        use(("open_app", {"app": "chrome"}), ("set_volume", {"level": 20})),
        say("Chrome is opening and the volume is at 20%. Battery: 80%."),
    )
    fake_os.battery.return_value = {"percent": 80, "plugged_in": True, "minutes_left": None}
    answer = brain.ask("check the battery, then open chrome quietly")
    assert [a.tool for a in answer.actions] == ["battery_status", "open_app", "set_volume"]
    assert answer.text.startswith("Chrome is opening")
    fake_os.launch.assert_called_once_with("chrome.exe", None)
    fake_os.set_volume.assert_called_once_with(20)
    assert _results(model.requests[1]["messages"]) == [
        {"status": "success", "message": "Battery is at 80%, plugged in."}]


def test_calls_and_results_are_paired_by_unique_ids(make):
    brain, model = make(use(("get_volume", {}), ("get_brightness", {})), use(("list_apps", {})), say("There you are."))
    brain.ask("status?")
    messages = model.requests[-1]["messages"]
    called = [c.id for m in messages for c in m.get("tool_calls", [])]
    assert called == [m["call_id"] for m in messages if m["role"] == "tool"]
    assert len(set(called)) == 3


@pytest.mark.parametrize("name, arguments, reason", [
    ("set_volume", {"level": 900}, "Invalid arguments"), ("open_app", {}, "Invalid arguments"),
    ("open_app", "not json", "JSON object"), ("format_disk", {}, "no tool called"),
    ("open_app", {"app": "powershell"}, "allowlist"),
])
def test_bad_calls_are_reported_to_the_model_which_can_recover(make, fake_os, name, arguments, reason):
    brain, model = make(use((name, arguments)), use(("open_app", {"app": "chrome"})), say("Opened Chrome."))
    answer = brain.ask("do it")
    result = _results(model.requests[1]["messages"])[0]
    assert result["status"] == "failed" and reason in result["message"]
    fake_os.set_volume.assert_not_called()
    fake_os.launch.assert_called_once_with("chrome.exe", None)
    assert [a.status for a in answer.actions] == ["failed", "success"]


# --- Limits ---

def test_step_limit(make, fake_os):
    brain, model = make(*[use(("set_volume", {"change": n})) for n in range(1, 4)], max_steps=3)
    answer = brain.ask("louder")
    assert "stopped after 3 steps" in answer.text and len(answer.actions) == 3
    assert len(model.requests) == 3


def test_failed_calls_are_not_repeated_and_repeats_are_capped(make, fake_os):
    fake_os.launch.return_value = False
    call = ("open_app", {"app": "opera"})
    brain, _ = make(use(call), use(call), say("Opera isn't installed."))
    brain.ask("open opera")
    fake_os.launch.assert_called_once()

    brain, _ = make(use(*[("media_key", {"action": "next"})] * 8), say("Skipped a few, though not all of them."))
    brain.ask("skip 8 songs")
    assert fake_os.press_media_key.call_count == 5


def test_model_timeout(make, fake_os):
    brain, _ = make(lambda messages: time.sleep(1), model_timeout=0.1)
    started = time.monotonic()
    answer = brain.ask("open chrome")
    assert "too long" in answer.text and answer.nothing_ran
    assert time.monotonic() - started < 0.8


def test_total_model_time_is_limited(make):
    def slow(messages):
        time.sleep(0.15)
        return use(("get_volume", {}))
    brain, model = make(slow, slow, slow, slow, request_timeout=0.25)
    answer = brain.ask("loop")
    assert "too long" in answer.text or "ran out of time" in answer.text
    assert len(model.requests) == 2 and model.requests[1]["timeout"] < 0.15


def test_tool_timeout_is_unknown_not_success(make, agent, fake_os):
    agent.tool_timeout = 0.1
    fake_os.launch.side_effect = lambda *a: time.sleep(0.4)
    brain, model = make(use(("open_app", {"app": "chrome"})), say("Opened Chrome."), say("Chrome opened nicely."))
    answer = brain.ask("open chrome")
    assert answer.actions[0].status == "unknown"
    assert _results(model.requests[1]["messages"])[0]["status"] == "unknown"
    assert "may or may not have worked" in answer.text
    assert agent.execute("get_volume").ok  # a stuck tool doesn't block the next one


def test_typing_stops_after_a_timeout(yes_agent, fake_os):
    typed = []

    def slow_typing(text, still_allowed):
        for char in text:
            if not still_allowed():
                break
            typed.append(char)
            time.sleep(0.02)
        return len(typed)
    fake_os.type_text.side_effect = slow_typing
    yes_agent.tool_timeout = 0.1
    assert yes_agent.execute("type_text", {"text": "x" * 500}).unknown
    time.sleep(0.1)
    count = len(typed)
    time.sleep(0.1)
    assert len(typed) == count < 20


def test_model_failure_after_an_action_still_reports_the_action(make):
    brain, _ = make(use(("open_app", {"app": "chrome"})), ModelError("Connection lost."))
    answer = brain.ask("open chrome")
    assert answer.text == "Connection lost. Opening Chrome."


def test_unexpected_model_error_is_contained(make):
    brain, _ = make(KeyError("message"))
    assert "couldn't be used" in brain.ask("hi").text


# --- Context ---

def test_close_it_sees_the_earlier_call(make, fake_os):
    def close_the_last_opened_app(messages):
        opened = [c.arguments["app"] for m in messages for c in m.get("tool_calls", []) if c.name == "open_app"]
        return use(("close_app", {"app": opened[-1]}))
    brain, _ = make(use(("open_app", {"app": "Notepad"})), say("Notepad is opening."),
                    close_the_last_opened_app, say("Closed."))
    brain.ask("open notepad")
    assert brain.ask("close it").text == "Closed."
    fake_os.request_close.assert_called_once_with(1)


def test_direct_commands_are_part_of_the_context(make, agent):
    brain, model = make(say("Which one?"))
    result = agent.execute("open_app", {"app": "chrome"})
    brain.remember_command("open chrome", "open_app", {"app": "chrome"}, result)
    brain.ask("close it")
    assert [m["role"] for m in model.requests[0]["messages"]] == ["user", "assistant", "tool", "assistant", "user"]


def test_history_is_limited_to_whole_turns(make):
    brain, model = make(*[r for _ in range(4) for r in (use(("list_windows", {})), say("Two windows."))], history_turns=2)
    for n in range(4):
        brain.ask(f"question {n}")
    first_request_of_last_turn = model.requests[-2]["messages"]
    assert [m["content"] for m in first_request_of_last_turn if m["role"] == "user"] == [
        "question 1", "question 2", "question 3"]
    assert first_request_of_last_turn[0]["role"] == "user"


def test_long_results_are_shortened(make, fake_os):
    fake_os.read_clipboard.return_value = "x" * 50_000
    brain, model = make(use(("read_clipboard", {})), say("Rather a lot of x."), say("Yes?"))
    brain.ask("what's on my clipboard?")
    brain.ask("hm")
    assert len(model.requests[1]["messages"][-1]["content"]) < 4200
    assert max(len(m["content"]) for m in model.requests[2]["messages"]) <= 400


def test_reset(make):
    brain, model = make(say("Hello."), say("Hello again."))
    brain.ask("hi")
    brain.reset()
    brain.ask("hi")
    assert len(model.requests[1]["messages"]) == 1


# --- Honesty ---

def test_claim_without_a_tool_call_makes_the_model_act(make, fake_os):
    brain, model = make(say("Done! I've opened Chrome."), use(("open_app", {"app": "chrome"})), say("Chrome is opening."))
    answer = brain.ask("open chrome")
    assert answer.text == "Chrome is opening."
    fake_os.launch.assert_called_once()
    assert "Automatic check" in model.requests[1]["messages"][-1]["content"]


def test_repeated_false_claim_is_replaced_and_never_remembered(make, fake_os):
    brain, model = make(say("I've opened Chrome."), say("Chrome has been opened."), say("Hello."))
    answer = brain.ask("open chrome")
    assert answer.text == "Nothing has been done." and answer.nothing_ran
    fake_os.launch.assert_not_called()
    brain.ask("hi")
    remembered = " ".join(m["content"] for m in model.requests[-1]["messages"])
    assert "opened" not in remembered and "Automatic check" not in remembered


def test_failure_can_not_be_glossed_over(make, fake_os):
    fake_os.wait_until_closed.return_value = [1]
    brain, _ = make(use(("close_app", {"app": "notepad"})), say("Closed Notepad."), say("All yours."))
    answer = brain.ask("close notepad")
    assert "didn't go entirely to plan" in answer.text and "still open" in answer.text


def test_declined_confirmation_is_not_success(make, agent, fake_os):
    agent.ask = lambda action, seconds, stop: "no"
    brain, _ = make(use(("shutdown_computer", {})), say("Shutting down."), say("You declined, so we carry on."))
    answer = brain.ask("shut down")
    assert answer.text == "You declined, so we carry on."
    fake_os.shutdown.assert_not_called()


def test_dry_run_is_never_reported_as_done(agent, fake_os):
    dry = Agent(agent.context, dry_run=True)
    brain = Brain(dry, FakeModel(use(("open_app", {"app": "chrome"})), say("Opened Chrome."), say("Opened Chrome.")))
    answer = brain.ask("open chrome")
    assert "nothing was actually done" in answer.text and answer.actions[0].status == "dry_run"
    fake_os.launch.assert_not_called()


def test_empty_answer_is_replaced(make):
    brain, _ = make(use(("open_app", {"app": "chrome"})), say(""), say(""))
    assert brain.ask("open chrome").text == "Opening Chrome."


# --- Interruption and extra confirmation ---

def test_ctrl_c_leaves_a_valid_conversation(make, agent, monkeypatch):
    def interrupted(name, arguments, **options):
        raise KeyboardInterrupt
    brain, model = make(use(("open_app", {"app": "chrome"}), ("get_volume", {})), say("Back again."))
    with monkeypatch.context() as patch:
        patch.setattr(agent, "execute", interrupted)
        answer = brain.ask("open chrome")
    assert answer.text.startswith("Stopped") and [a.status for a in answer.actions] == ["unknown", "failed"]
    brain.ask("hi")
    messages = model.requests[-1]["messages"]
    assert [c.id for c in messages[1]["tool_calls"]] == [m["call_id"] for m in messages if m["role"] == "tool"]


def test_clipboard_can_require_confirmation(agent, fake_os):
    careful = replace(agent, also_confirm={"read_clipboard": "it goes to the cloud"})
    assert not careful.execute("read_clipboard").ok
    fake_os.read_clipboard.assert_not_called()


# --- The prompt ---

def test_display_shows_the_tools_own_account(make, fake_os):
    fake_os.launch.side_effect = lambda exe, aumid: exe != "opera.exe"
    brain, _ = make(use(("open_app", {"app": "chrome"}), ("open_app", {"app": "opera"}), ("get_volume", {})),
                    say("Chrome is opening. Opera isn't installed."))
    assert text_mode.format_answer(brain.ask("open both")) == (
        "  [ok] Opening Chrome.\n  [failed] Opera isn't installed.\nEcho: Chrome is opening. Opera isn't installed.")


def test_display_says_when_nothing_ran(make):
    brain, _ = make(say("Chrome awaits you."))  # wording the claim check doesn't know
    assert "[no action was taken]" in text_mode.format_answer(brain.ask("open chrome"))


def test_prompt_loop(monkeypatch, capsys, make, agent, fake_os):
    brain, model = make(say("Good evening."), say("Fresh start."))
    lines = iter(["hello", "/volume 30", "/forget", "hello", "exit"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(lines))
    text_mode.run(agent, brain)
    output = capsys.readouterr().out
    assert "Echo: Good evening." in output and "Volume set to 30%." in output
    assert len(model.requests[1]["messages"]) == 1
