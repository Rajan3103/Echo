"""The prompt. Requests go to the AI; direct commands become the same tool calls without it."""
import re
from typing import Any, Callable, Optional

from .brain import Action, Answer, Brain
from .commands import SIMPLE, parse  # noqa: F401
from .errors import AgentError
from .registry import Agent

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
  look up tallest building    search the web and read the results here
  remember that ... | forget ... | memory | forget everything
  preference units: metric
  remind me at 5pm to call Ana | reminders
  routine work mode: open vs code; volume 20     then: work mode, or: run work mode
  calendar | calendar today | emails | unread emails | read email from:ana
  email ana@example.com Lunch? | Are you free at one?
  play take five on spotify | spotify pause | now playing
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
    if routine := _routine_named(agent, line):
        show(_run_routine(agent, brain, line, routine).text)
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
    lines = [line(a) for a in answer.actions
             if not (a.read_only and a.status == "success") and not a.result.steps]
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
            show(format_answer(reply(agent, brain, line)))
    except KeyboardInterrupt:
        show("\nStopped.")
    return True


def _routine_named(agent: Agent, text: str) -> Optional[str]:
    """'Work mode.' or 'Start work mode' -> 'work mode', if there is such a routine."""
    said = " ".join(re.sub(r"[^\w\s]", " ", text.casefold()).split())
    if agent.context.services is None:
        return None
    try:
        names = {" ".join(re.sub(r"[^\w\s]", " ", n.casefold()).split()): n for n in agent.context.services.memory.routines()}
    except AgentError:
        return None
    return names.get(said) or names.get(re.sub(r"^(run|start|activate)( the)?( routine)? ", "", said))


def _run_routine(agent: Agent, brain: Optional[Brain], text: str, name: str) -> Answer:
    result = agent.execute("run_routine", {"name": name})
    if brain:
        brain.remember_command(text, "run_routine", {"name": name}, result)
    return Answer(result.message)


def reply(agent: Agent, brain: Optional[Brain], text: str) -> Answer:
    """Handles one request in plain words, spoken or typed."""
    if routine := _routine_named(agent, text):
        return _run_routine(agent, brain, text, routine)  # needs no AI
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
