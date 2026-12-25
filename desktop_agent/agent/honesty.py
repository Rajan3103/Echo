"""Checks a model's answer against what the tools actually reported.

The prompt asks the model to be truthful, but small models still say "Done!" when nothing ran.
This is a word-based check for English, so it leans towards rejecting: a wrongly rejected answer
is replaced by a plain factual one, which is harmless.
"""
import re
from typing import TYPE_CHECKING, Iterable, Optional

if TYPE_CHECKING:
    from .brain import Action

_OPEN = {"open_app", "open_website", "open_file", "search_in_browser"}
_LEVELS = {"set_volume", "set_brightness"}
_ANY: set[str] = set()  # any successful tool will do

# Words that claim something happened, and the tools of which at least one must have succeeded
_CLAIMS: list[tuple[str, set[str]]] = [
    (r"open(ed|ing)|launch(ed|ing)|start(ed|ing)( up)?|fired up|firing up|brought up|pull(ed|ing) up", _OPEN | {"switch_window", "media_key"}),
    (r"clos(ed|ing)|shut it|quit(ting)?|exited", {"close_app"}),
    (r"search(ed|ing)|looked up|looking up|googl(ed|ing)", {"web_search", "search_in_browser", "find_files", "list_emails", "read_email"}),
    (r"unmut(ed|ing)|mut(ed|ing)|silenced", {"set_mute", "set_volume"}),
    (r"turned|turning|rais(ed|ing)|lower(ed|ing)|increas(ed|ing)|decreas(ed|ing)|dimm(ed|ing)|brighten(ed|ing)|adjust(ed|ing)|reduc(ed|ing)", _LEVELS | {"set_mute"}),
    (r"play(ing|ed)|paus(ed|ing)|resum(ed|ing)|skipp(ed|ing)", {"media_key", "spotify_play", "spotify_control", "spotify_now_playing"}),
    (r"screenshot .{0,15}(taken|saved|captured)|(took|taken|taking|saved|captured) (a|the|your) screenshot", {"take_screenshot"}),
    (r"typed|typing", {"type_text"}),
    (r"copied|copying", {"write_clipboard"}),
    (r"switch(ed|ing)|brought .* (front|forward)", {"switch_window"}),
    (r"(?<!b)lock(ed|ing)", {"lock_screen"}),
    (r"sleeping|(gone|going|sent|put) .*\bto sleep|asleep", {"sleep_computer"}),
    (r"shutting (it |the (computer|laptop) )?down|(is|was|has) shut down|shutdown (is )?(scheduled|started|initiated)", {"shutdown_computer"}),
    (r"cancell?(ed|ing)|aborted", {"cancel_shutdown", "forget", "delete_event"}),
    (r"i('ve| have)? (just )?(sent|emailed)|(e-?mail|message|reply)( is| was| has been|'s been)? (sent|on its way)|"
     r"sending|^sent", {"send_email"}),
    (r"noted|memori[sz]ed|i('ll| will) (remember|keep that in mind)|made a note|(preference|fact|routine) (is |has been )?saved|"
     r"saved (that|it|your|the) ?(preference|fact|routine)?",
     {"remember", "set_preference", "save_routine", "take_screenshot", "set_reminder"}),
    (r"reminder (is |has been |now )?set|set (a|the|your) reminder|i('ll| will) remind", {"set_reminder"}),
    (r"forgotten|forgot|erased", {"forget", "forget_everything"}),
    (r"(on|to|in|from) your calendar", {"list_events", "create_event", "update_event", "delete_event"}),
    (r"you have .{0,30}(meeting|event|appointment)s?|your next (meeting|event|appointment)|your (calendar|day) (is|has|looks)",
     {"list_events", "create_event", "update_event"}),
    (r"you have .{0,30}(e-?mail|message)s?|your inbox (is|has|looks)", {"list_emails", "read_email"}),
    (r"(battery|volume|brightness)\b.{0,30}\d+\s*(%|percent)", {"battery_status", "get_volume", "get_brightness"} | _LEVELS),
    (r"done|all set|complete[d]?|finished|sorted|handled|taken care of|accomplished|success(ful|fully)?|"
     r"(is|are) (now|up|running|ready|live|open|closed)|(i|i've|have|has) set|(volume|brightness)('s| is) (up|down|at)|now (open|closed|at|set|on|off)|set to|sent|deleted|created|installed|"
     r"moved|renamed|ha(s|ve) been \w+ed|downloaded|scheduled|consider it", _ANY),
]
_COMPILED = [(re.compile(rf"\b({words})(?!\w)", re.IGNORECASE), tools) for words, tools in _CLAIMS]
_NOT_NEGATIVE = re.compile(r"\b(no problem|no worries|no trouble|not a problem|why not|not to worry)\b", re.IGNORECASE)
_NEGATIVE = re.compile(
    r"n't\b|\b(not|no|never|nothing|none|unable|fail(s|ed|ure)?|cannot|without|blocked|refused|denied|declined|"
    r"stopped|error|unknown|may or may not|unclear|unsure)\b", re.IGNORECASE)
_CLAUSE = re.compile(r"[.!;:,\n]+(?:\s|$)|\n|—|–|\bbut\b|\bhowever\b|\balthough\b|\bthough\b", re.IGNORECASE)


def _mentions(text: str, name: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE) is not None


def _targets(action: "Action") -> list[str]:
    arguments = action.arguments if isinstance(action.arguments, dict) else {}
    return [value for value in arguments.values() if isinstance(value, str) and value.strip()]


def find_false_claim(text: str, actions: "Iterable[Action]", known_names: Iterable[str]) -> Optional[str]:
    """Returns what is wrong with the answer, or None if the tools back it up."""
    actions = list(actions)
    text = text.replace("’", "'")
    worked = [a for a in actions if a.result.succeeded]
    worked_tools = {a.tool for a in worked}
    # A failure counts as settled once the same tool worked later on
    unresolved = [a for i, a in enumerate(actions)
                  if not a.result.succeeded and all(b.tool != a.tool or not b.result.succeeded for b in actions[i:])]
    evidence = " ".join(t for a in worked for t in (*_targets(a), a.result.message))
    unproven = {name for name in (*known_names, *(t for a in actions if not a.result.succeeded for t in _targets(a)))
                if not _mentions(evidence, name)}

    cleaned = _NOT_NEGATIVE.sub("", text)
    if unresolved and not _NEGATIVE.search(cleaned):
        return f"{unresolved[0].tool} did not succeed and the answer doesn't say so"
    for sentence in re.split(r"(?<=[.!?])\s+|\n", cleaned):
        if sentence.rstrip().endswith("?"):
            continue
        for clause in _CLAUSE.split(sentence):
            if not clause or _NEGATIVE.search(clause):
                continue
            for pattern, tools in _COMPILED:
                claim = pattern.search(clause)
                if not claim:
                    continue
                if not (worked_tools & tools if tools else worked_tools):
                    return f"it says '{claim[0]}', but no tool reported that"
                for name in unproven:
                    if _mentions(clause, name):
                        return f"it says '{claim[0]}' about '{name}', but no tool reported that"
    return None
