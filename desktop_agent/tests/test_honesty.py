import pytest

from agent.brain import Action
from agent.honesty import find_false_claim
from agent.registry import ToolResult

NAMES = ["Chrome", "Notepad", "youtube"]


def ran(tool, message="", ok=True, **arguments):
    return Action(tool, arguments, ToolResult(ok=ok, message=message))


OPENED_CHROME = ran("open_app", "Opening Chrome.", app="chrome")
NO_PHOTOSHOP = ran("open_app", "'Photoshop' isn't on the app allowlist.", ok=False, app="Photoshop")


@pytest.mark.parametrize("text", [
    "I've opened Chrome.", "Opening Chrome now.", "Done.", "All set!", "No problem, opened Chrome.",
    "I’ve muted the sound.", "Volume set to 40%.", "I've set the volume.", "Your battery is at 85%.", "Locking up.",
    "The screenshot has been saved.", "Chrome is now running.", "Chrome is open.", "It's been taken care of.",
    "Paused.", "Shutting down in 30 seconds.", "Searching for cats.", "Typed it in.", "Copied.",
    "I couldn't find Word, but I opened Chrome.",
])
def test_claims_without_any_tool(text):
    assert find_false_claim(text, [], NAMES)


@pytest.mark.parametrize("text", [
    "Good evening.", "Which app would you like me to open?", "I can't do that.", "I couldn't open Photoshop.",
    "Shall I consider it done?", "I haven't opened anything.", "I can open Chrome if you like.",
    "Why did the laptop go to therapy? Too many tabs.",
])
def test_harmless_answers(text):
    assert find_false_claim(text, [], NAMES) is None


@pytest.mark.parametrize("text, actions", [
    ("Chrome is opening.", [OPENED_CHROME]),
    ("Done.", [OPENED_CHROME]),
    ("Chrome is opening, but Photoshop isn't on the list.", [OPENED_CHROME, NO_PHOTOSHOP]),
    ("Opening Chrome.", [ran("open_app", "'Chrom' isn't on the allowlist.", ok=False, app="Chrom"), OPENED_CHROME]),
    ("Volume set to 40%.", [ran("set_volume", "Volume set to 40%.", level=40)]),
])
def test_supported_answers(text, actions):
    assert find_false_claim(text, actions, NAMES) is None


@pytest.mark.parametrize("text, actions", [
    ("Opened Chrome and Notepad.", [OPENED_CHROME]),
    ("Chrome is open and I muted the sound.", [OPENED_CHROME]),
    ("Opened Chrome and Photoshop.", [OPENED_CHROME, NO_PHOTOSHOP]),
    ("As you wish.", [NO_PHOTOSHOP]),
    ("Closed Chrome.", [OPENED_CHROME]),
    ("Done.", [ran("get_volume", ok=False)]),
])
def test_claims_beyond_the_results(text, actions):
    assert find_false_claim(text, actions, NAMES)
