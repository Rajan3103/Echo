"""Tools for what Echo remembers."""
from typing import Literal, Optional

from pydantic import Field

from .commands import parse
from .errors import AgentError
from .gate import Risk, visible
from .memory import Item
from .registry import TOOLS, Args, Context, Plan, ToolResult, tool
from .when import describe, parse_when

Kind = Literal["preference", "fact", "reminder", "routine"]


def ok(message: str, **data) -> ToolResult:
    return ToolResult(ok=True, message=message, data=data)


class FactArgs(Args):
    text: str = Field(min_length=2, max_length=500, description="The fact, e.g. 'My sister is called Ana'")


@tool("remember", FactArgs, risk=Risk.LOW, persists=True, secret_args=frozenset({"text"}), secret_output=True)
def remember(args: FactArgs, ctx: Context) -> ToolResult:
    """Remember a fact for good. Only when the user asks you to remember something."""
    ctx.services.memory.add_fact(args.text.strip())
    return ok(f"I'll remember: {args.text.strip()}")


class PreferenceArgs(Args):
    name: str = Field(min_length=1, max_length=60, description="What it is about, e.g. 'temperature unit'")
    value: str = Field(min_length=1, max_length=300, description="e.g. 'Celsius'")


@tool("set_preference", PreferenceArgs, risk=Risk.LOW, persists=True, secret_args=frozenset({"name", "value"}),
      secret_output=True)
def set_preference(args: PreferenceArgs, ctx: Context) -> ToolResult:
    """Save or change how the user likes things to be done."""
    ctx.services.memory.set_preference(args.name.strip(), args.value.strip())
    return ok(f"Saved your preference. {args.name.strip()}: {args.value.strip()}")


class ReminderArgs(Args):
    text: str = Field(min_length=1, max_length=300, description="What to remind of, e.g. 'call Ana'")
    when: str = Field(min_length=1, max_length=60,
                      description="The user's own words, e.g. 'in 10 minutes', 'tomorrow at 9', 'friday 17:30'")
    repeat: Literal["once", "daily", "weekdays", "weekly"] = "once"


@tool("set_reminder", ReminderArgs, risk=Risk.LOW, secret_args=frozenset({"text"}), secret_output=True)
def set_reminder(args: ReminderArgs, ctx: Context) -> ToolResult:
    """Remind the user of something at a time."""
    due = parse_when(args.when)
    ctx.services.memory.add_reminder(args.text.strip(), due, args.repeat)
    again = "" if args.repeat == "once" else f", then {args.repeat}"
    return ok(f"Reminder set for {describe(due)}{again}: {args.text.strip()}")


class RoutineArgs(Args):
    name: str = Field(min_length=2, max_length=60, description="e.g. 'work mode'")
    steps: list[str] = Field(min_length=1, max_length=20, description=(
        "Direct commands in order, e.g. ['open vs code', 'volume 20', 'open github.com', 'play focus on spotify']"))


def routine_calls(steps: list[str], ctx: Context) -> list[tuple[str, dict]]:
    """Turns the steps into tool calls. Raises if one isn't a command a routine may run."""
    calls = []
    for step in steps:
        try:
            name, arguments = parse(step, ctx.apps)
            TOOLS[name].args.model_validate(arguments)
        except (AgentError, KeyError, ValueError):
            raise AgentError(f"{visible(step, 80)} isn't a direct command, so it can't be part of a routine.") from None
        if name in ("run_routine", "save_routine"):
            raise AgentError("A routine can't use other routines.")
        calls.append((name, arguments))
    return calls


@tool("save_routine", RoutineArgs, risk=Risk.LOW, persists=True, secret_args=frozenset({"name", "steps"}),
      secret_output=True)
def save_routine(args: RoutineArgs, ctx: Context) -> ToolResult:
    """Save a named list of commands to run together later."""
    name, steps = " ".join(args.name.split()), [step.strip() for step in args.steps]
    try:
        parse(name, ctx.apps)
    except AgentError:
        pass
    else:
        raise AgentError(f"'{name}' is already a command. Please choose another name.")
    routine_calls(steps, ctx)
    ctx.services.memory.add_routine(name, steps)
    return ok(f"Saved the routine '{name}': {'; '.join(steps)}")


class RunArgs(Args):
    name: str = Field(min_length=1, max_length=60)


@tool("run_routine", RunArgs, risk=Risk.LOW, composite=True, secret_output=True)
def run_routine(args: RunArgs, ctx: Context) -> ToolResult:
    """Run a saved routine. Risky steps still ask for confirmation."""
    routines = {name.casefold(): (name, steps) for name, steps in ctx.services.memory.routines().items()}
    found = routines.get(" ".join(args.name.casefold().split()))
    if not found:
        raise AgentError(f"There is no routine called '{args.name}'.")
    return ok(found[0], calls=routine_calls(found[1], ctx))


class ListArgs(Args):
    kind: Optional[Kind] = Field(None, description="Leave out for everything")


@tool("list_memory", ListArgs, read_only=True, risk=Risk.LOW, secret_output=True)
def list_memory(args: ListArgs, ctx: Context) -> ToolResult:
    """List what is remembered: preferences, facts, reminders and routines."""
    items = ctx.services.memory.items(args.kind)
    if not items:
        return ok(f"I have no {args.kind}s." if args.kind else "I don't remember anything yet.")
    return ok("\n".join(f"{item.kind.capitalize()}: {item.text}" for item in items), count=len(items))


class ForgetArgs(Args):
    item: str = Field(min_length=1, max_length=500, description="Its name or some of its words")
    kind: Optional[Kind] = None


def _plan_forget(args: ForgetArgs, ctx: Context) -> Plan:
    item: Item = ctx.services.memory.find(args.item, args.kind)
    return Plan(f"Forget the {item.kind} {visible(item.text)}.", item)


@tool("forget", ForgetArgs, risk=Risk.DELETE, plan=_plan_forget, secret_args=frozenset({"item"}), secret_output=True)
def forget(args: ForgetArgs, ctx: Context) -> ToolResult:
    """Delete one remembered preference, fact, reminder or routine."""
    if not ctx.services.memory.delete(ctx.target):
        raise AgentError("It was already gone.")
    return ok(f"Forgotten: the {ctx.target.kind} '{ctx.target.text}'")


class ForgetAllArgs(Args):
    kind: Optional[Kind] = Field(None, description="Leave out for everything")


def _plan_forget_all(args: ForgetAllArgs, ctx: Context) -> Plan:
    count = len(ctx.services.memory.items(args.kind))
    if not count:
        raise AgentError("There is nothing to forget.")
    return Plan(f"Forget all {args.kind}s ({count})." if args.kind else
                f"Forget everything: all preferences, facts, reminders and routines ({count}).")


@tool("forget_everything", ForgetAllArgs, risk=Risk.DELETE, plan=_plan_forget_all)
def forget_everything(args: ForgetAllArgs, ctx: Context) -> ToolResult:
    """Delete everything that is remembered, or everything of one kind."""
    return ok(f"Forgotten: {ctx.services.memory.clear(args.kind)} items.")
