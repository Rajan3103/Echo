"""The prompt. Requests go to the AI; direct commands become the same tool calls without it."""
import json
import re
from typing import Any, Callable, Optional

from .apps import AppCatalog
from .brain import Action, Answer, Brain
from .errors import AgentError
from .registry import Agent
from .safety import OPENABLE_EXTENSIONS

HELP = """Commands:
  open chrome | close chrome | apps
  open youtube | open github.com | search cats | search youtube for lo-fi
  volume | volume 40 | volume up 5 | volume down | mute | unmute
  brightness | brightness 70 | brightness up | brightness down 20
  play | pause | next | previous | stop
  screenshot | windows | switch to notepad
  type hello into notepad | clipboard | copy some text
  find budget report | open budget.xlsx | open file <name or path>
  battery | system info | lock | sleep | shutdown | shutdown in 10 minutes | cancel shutdown
  tools                       list every tool with its arguments
  call <tool> <json>          call a tool exactly as an AI would
  dry run on | dry run off    only show what would happen
  resume                      allow actions again after an emergency stop
  help | exit
'type ... into' uses the last 'into'. Without it, the active window is this terminal, which is blocked."""

AI_HELP = """Just say what you want, for example: open chrome and turn the volume down a bit
  /volume 40   a direct command, without the AI (/help lists them)
  /tools       list every tool with its arguments
  /forget      forget the conversation so far
  /dry run on  only show what would happen (/dry run off)
  /resume      allow actions again after an emergency stop
  exit         leave (Ctrl+C stops a request)"""

SIMPLE: dict[str, tuple[str, dict[str, Any]]] = {
    "apps": ("list_apps", {}), "list apps": ("list_apps", {}),
    "windows": ("list_windows", {}), "list windows": ("list_windows", {}),
    "volume": ("get_volume", {}), "mute": ("set_mute", {"muted": True}), "unmute": ("set_mute", {"muted": False}),
    "brightness": ("get_brightness", {}),
    "play": ("media_key", {"action": "play_pause"}), "pause": ("media_key", {"action": "play_pause"}),
    "next": ("media_key", {"action": "next"}), "previous": ("media_key", {"action": "previous"}),
    "stop": ("media_key", {"action": "stop"}),
    "screenshot": ("take_screenshot", {}), "take screenshot": ("take_screenshot", {}),
    "take a screenshot": ("take_screenshot", {}),
    "clipboard": ("read_clipboard", {}), "paste": ("read_clipboard", {}),
    "battery": ("battery_status", {}), "system info": ("system_info", {}), "system": ("system_info", {}),
    "lock": ("lock_screen", {}), "sleep": ("sleep_computer", {}),
    "shutdown": ("shutdown_computer", {}), "shut down": ("shutdown_computer", {}),
    "cancel shutdown": ("cancel_shutdown", {}),
}
SECONDS = {"second": 1, "minute": 60, "hour": 3600}


def parse(line: str, apps: AppCatalog) -> tuple[str, dict[str, Any]]:
    line = line.strip()
    simple = " ".join(line.lower().split())
    if simple in SIMPLE:
        name, arguments = SIMPLE[simple]
        return name, dict(arguments)

    def match(pattern: str) -> Optional[re.Match]:
        return re.fullmatch(pattern, line, re.IGNORECASE | re.DOTALL)

    if m := match(r"call\s+(\w+)\s*(.*)"):
        try:
            arguments = json.loads(m[2] or "{}")
        except json.JSONDecodeError as e:
            raise AgentError(f"The arguments aren't valid JSON: {e}") from None
        if not isinstance(arguments, dict):
            raise AgentError("The arguments must be a JSON object.")
        return m[1], arguments
    if m := match(r"(volume|brightness)\s+(?:to\s+)?(\d+)\s*%?"):
        return f"set_{m[1].lower()}", {"level": int(m[2])}
    if m := match(r"(volume|brightness)\s+(up|down)(?:\s+(?:by\s+)?(\d+)\s*%?)?"):
        step = int(m[3] or 10)
        return f"set_{m[1].lower()}", {"change": step if m[2].lower() == "up" else -step}
    if m := match(r"shut\s*down\s+in\s+(\d+)\s*(second|minute|hour)s?"):
        return "shutdown_computer", {"delay_seconds": int(m[1]) * SECONDS[m[2].lower()]}
    if m := match(r"search\s+(?:(google|bing|duckduckgo|youtube)\s+)?(?:for\s+)?(.+)"):
        return "web_search", {"query": m[2], "engine": (m[1] or "google").lower()}
    if m := match(r"google\s+(.+)"):
        return "web_search", {"query": m[1]}
    if m := match(r"(?:switch\s+to|switch|focus)\s+(.+)"):
        return "switch_window", {"window": m[1]}
    if m := match(r"type\s+(.+)\s+into\s+(.+)"):
        return "type_text", {"text": m[1], "window": m[2]}
    if m := match(r"type\s+(.+)"):
        return "type_text", {"text": m[1]}
    if m := match(r"copy\s+(.+)"):
        return "write_clipboard", {"text": m[1]}
    if m := match(r"find\s+(?:files?\s+)?(.+)"):
        return "find_files", {"name": m[1]}
    if m := match(r"(?:close|quit)\s+(.+)"):
        return "close_app", {"app": m[1]}
    if m := match(r"open\s+file\s+(.+)"):
        return "open_file", {"file": m[1]}
    if m := match(r"(?:open|launch|start)\s+(.+)"):
        target = m[1]
        if apps.find(target):
            return "open_app", {"app": target}
        if apps.website(target) or re.match(r"https?://", target, re.IGNORECASE):
            return "open_website", {"site": target}
        if re.search(r"[\\]", target) or target.lower().strip('"').endswith(tuple(OPENABLE_EXTENSIONS)):
            return "open_file", {"file": target}
        if re.fullmatch(r"[\w-]+(\.[\w-]+)+(:\d+)?(/\S*)?", target):
            return "open_website", {"site": target}
        return "open_app", {"app": target}
    raise AgentError("I don't understand that. Type 'help' for the commands.")


def describe_tools(agent: Agent) -> str:
    lines = []
    for tool in agent.tools.values():
        arguments = ", ".join(tool.args.model_fields) or "no arguments"
        lines.append(f"{tool.name} ({arguments}): {tool.description}")
    return "\n".join(lines)


def _run_command(agent: Agent, line: str, brain: Optional[Brain] = None,
                 show: Callable[[str], None] = print) -> None:
    """Runs one direct command, without the AI."""
    command = line.lower()
    if command == "help":
        show(HELP)
        return
    if command == "tools":
        show(describe_tools(agent))
        return
    if command in ("dry run on", "dry run off"):
        agent.dry_run = command.endswith("on")
        show(f"Dry run is {'on: nothing will really happen' if agent.dry_run else 'off: actions are real'}.")
        return
    if command == "resume":
        agent.resume()
        show("Ready again.")
        return
    try:
        name, arguments = parse(line, agent.context.apps)
    except AgentError as e:
        show(f"Error: {e}")
        return
    result = agent.execute(name, arguments)
    if brain:
        brain.remember_command(line, name, arguments, result)
    show(result.message if result.ok else f"Error: {result.message}")


_LABELS = {"success": "ok", "failed": "failed", "unknown": "unknown", "dry_run": "dry run"}


def action_lines(answer: Answer) -> list[str]:
    """The tools' own account of what happened."""
    def line(action: Action) -> str:
        return f"[{_LABELS[action.status]}] {action.result.message.removeprefix('[dry run] ')}"
    # Successful lookups are left out: they changed nothing and can be long
    lines = [line(a) for a in answer.actions if not (a.read_only and a.status == "success")]
    if answer.nothing_ran:
        lines.append("[no action was taken]")
    return lines


def format_answer(answer: Answer) -> str:
    """What happened, followed by Echo's words."""
    return "\n".join([*(f"  {line}" for line in action_lines(answer)), f"Echo: {answer.text}"])


def handle_line(agent: Agent, brain: Optional[Brain], line: str, show: Callable[[str], None] = print) -> bool:
    """Handles one typed line. Returns False if it asks to leave."""
    if not line:
        return True
    if line.lower() in ("exit", "quit", "/exit", "/quit"):
        return False
    try:
        if brain is None:
            _run_command(agent, line.removeprefix("/"), show=show)
        elif line.lower() == "help":
            show(AI_HELP)
        elif line.lower() == "/forget":
            brain.reset()
            show("Forgotten.")
        elif line.startswith("/"):
            _run_command(agent, line[1:].strip(), brain, show)
        else:
            show(format_answer(brain.ask(line)))
    except KeyboardInterrupt:
        show("\nStopped.")
    return True


def reply(agent: Agent, brain: Optional[Brain], text: str) -> Answer:
    """Handles one request in plain words, spoken or typed."""
    if brain:
        return brain.ask(text)
    try:
        name, arguments = parse(text.strip().rstrip(".!?"), agent.context.apps)
    except AgentError:
        return Answer("I don't know that command.")
    return Answer(agent.execute(name, arguments).message)


def spoken(answer: Answer) -> str:
    # The screen shows [no action was taken]; someone only listening must learn it too
    unclear = answer.nothing_ran and not answer.text.rstrip().endswith("?")
    return f"{answer.text} No action was taken." if unclear else answer.text


def answer_speech(agent: Agent, brain: Optional[Brain], text: str) -> str:
    """Handles one spoken request, shows the answer and returns what to say."""
    answer = reply(agent, brain, text)
    print(format_answer(answer), flush=True)
    return spoken(answer)


def run(agent: Agent, brain: Optional[Brain] = None) -> None:
    if brain:
        print("Echo, at your service. Type 'help' for tips, 'exit' to leave.")
    else:
        print("Desktop agent, text mode without AI. Type 'help' for commands, 'exit' to leave.")
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not handle_line(agent, brain, line):
            return
