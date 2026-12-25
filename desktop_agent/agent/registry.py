"""Validated tool calls. Agent.execute is the only door between a caller (you or an AI) and the tools."""
import threading
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Mapping, Optional

from pydantic import BaseModel, ConfigDict, ValidationError

from .action_log import ActionLog
from .apps import AppCatalog
from .errors import AgentError
from .gate import CONFIRM_SECONDS, Ask, GuardedOS, Risk, request_approval, visible
from .worker import Aborted, Worker


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolResult(BaseModel):
    ok: bool
    message: str
    data: dict[str, Any] = {}
    dry_run: bool = False
    # The tool was cut off, so it may or may not have taken effect
    unknown: bool = False
    # You didn't confirm it
    declined: bool = False
    # What a routine did, step by step
    steps: list["Step"] = []
    # Set if a step returned text that others may have written
    untrusted: Optional[str] = None

    @property
    def succeeded(self) -> bool:
        """True only if the tool really ran and reported success."""
        return self.ok and not self.dry_run and not self.unknown


class Step(BaseModel):
    tool: str
    arguments: dict[str, Any]
    result: ToolResult


@dataclass
class Context:
    os: Any  # WindowsOS, or a fake in tests. Tools get it wrapped in a GuardedOS.
    apps: AppCatalog
    services: Any = None  # memory, search, calendar, gmail, spotify; see services.py
    # True once a tool must stop: it timed out, or the emergency stop was pressed
    halted: Callable[[], bool] = lambda: False
    # What the plan picked, so that the tool acts on exactly what was confirmed
    target: Any = None


@dataclass(frozen=True)
class Plan:
    """The exact action, in words for the confirmation."""
    description: str
    target: Any = None


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[Args]
    run: Callable[[Any, Context], ToolResult]
    risk: Risk
    read_only: bool = False
    # Works out the exact action before asking. It must not change anything.
    plan: Optional[Callable[[Any, Context], Plan]] = None
    # Set if the result holds text that others may have written, e.g. "clipboard"
    untrusted: Optional[str] = None
    # Could carry private text to a website
    sends_data: bool = False
    # Leaves something behind that later conversations or your calendar will hold
    persists: bool = False
    # Returns other tool calls to make. Each goes through execute() by itself.
    composite: bool = False
    # Never written to the action log
    secret_args: frozenset[str] = frozenset()
    secret_output: bool = False


TOOLS: dict[str, Tool] = {}


def tool(name: str, args: type[Args] = Args, *, risk: Risk, **options: Any):
    """Registers a tool. The risk has no default, so nobody can forget it."""
    if not isinstance(risk, Risk):
        raise TypeError(f"{name}: risk must be a Risk")

    def register(function):
        if name in TOOLS:
            raise ValueError(f"Duplicate tool {name}")
        TOOLS[name] = Tool(name, " ".join(function.__doc__.split()), args, function, risk, **options)
        return function
    return register


def _simplify(schema: Any) -> Any:
    """Drops titles and spells optional fields as plain types, which small models follow better."""
    if isinstance(schema, list):
        return [_simplify(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    options = [o for o in schema.get("anyOf", []) if o != {"type": "null"}]
    if len(options) == 1:
        schema = {**{k: v for k, v in schema.items() if k not in ("anyOf", "default")}, **options[0]}
    return {key: _simplify(value) for key, value in schema.items() if not (key == "title" and isinstance(value, str))}


@dataclass
class Agent:
    context: Context
    # Puts the question to a person. Without it, everything risky is refused.
    ask: Optional[Ask] = None
    dry_run: bool = False
    tool_timeout: float = 30
    # Low-risk tools that need confirmation anyway, with the reason
    also_confirm: Mapping[str, str] = field(default_factory=dict)
    # Tools you turned off
    blocked: frozenset[str] = frozenset()
    # Told about each call before it starts (result None) and after it, for display. Private arguments are left out.
    on_action: Optional[Callable[[str, dict[str, Any], Optional[ToolResult]], None]] = None
    log: Optional[ActionLog] = None
    tools: dict[str, Tool] = field(default_factory=lambda: dict(TOOLS))

    def __post_init__(self):
        self._worker = Worker(setup=self.context.os.prepare_thread)
        self.stop = threading.Event()  # set by the emergency stop until resume()
        self._may_have_shut_down = False

    # --- Emergency stop ---

    def emergency_stop(self) -> None:
        """Stops what is running and refuses everything until resume(). Safe to call from any thread."""
        self.stop.set()
        if self._may_have_shut_down:
            try:
                self.context.os.cancel_shutdown()
            except AgentError:
                pass  # there was none
            self._may_have_shut_down = False

    def resume(self) -> None:
        self.stop.clear()

    # --- Tool calls ---

    def execute(self, name: str, arguments: Optional[dict[str, Any]] = None, *, source: str = "you",
                after_reading: Optional[str] = None) -> ToolResult:
        """Validates, confirms if risky, runs and logs one tool call.

        after_reading names untrusted text the caller has seen. Sending data out then needs confirmation.
        """
        tool = self.tools.get(name)
        note = {"decision": "refused"}  # how the gate decided, for the log
        result = None
        self._show(tool, arguments, None)
        try:
            result = self._execute(tool, name, arguments, after_reading, note)
        except BaseException as e:
            result = ToolResult(ok=False, unknown=True, message=f"Interrupted ({type(e).__name__}).")
            raise
        finally:
            self._write_log(tool, name, arguments, source, note["decision"], result)
            self._show(tool, arguments, result)
        return result

    def _show(self, tool: Optional[Tool], arguments: Any, result: Optional[ToolResult]) -> None:
        if self.on_action is None or tool is None:
            return
        shown = {k: v for k, v in arguments.items() if k in tool.args.model_fields and k not in tool.secret_args
                 } if isinstance(arguments, dict) else {}
        try:
            self.on_action(tool.name, shown, result)
        except Exception:
            pass  # a display problem must not affect the action

    def _execute(self, tool: Optional[Tool], name: str, arguments: Any, after_reading: Optional[str],
                 note: dict[str, str]) -> ToolResult:
        if tool is None:
            return ToolResult(ok=False, message=f"There is no tool called '{name}'.")
        if name in self.blocked:
            note["decision"] = "turned off"
            return ToolResult(ok=False, message=f"{name} is turned off in the settings.")
        try:
            args = tool.args.model_validate(arguments or {})
        except ValidationError as e:
            problems = "; ".join(
                f"{'.'.join(map(str, error['loc'])) or 'arguments'}: {error['msg']}" for error in e.errors())
            return ToolResult(ok=False, message=f"Invalid arguments for {name}: {problems}")

        reasons = [] if tool.risk is Risk.LOW else [f"risk: {tool.risk.value}"]
        if name in self.also_confirm:
            reasons.append(self.also_confirm[name])
        if after_reading and tool.sends_data:
            reasons.append(f"Echo has read text from {after_reading}, which could be sent along")
        if after_reading and tool.persists:
            reasons.append(f"Echo has read text from {after_reading}, which could have suggested this")

        if self.dry_run and not tool.composite:
            note["decision"] = "dry run"
            asks = " (would ask you to confirm first)" if reasons else ""
            return ToolResult(ok=True, dry_run=True, message=f"[dry run] {name} {args.model_dump(mode='json')}{asks}")
        if self.stop.is_set():
            note["decision"] = "stopped"
            return ToolResult(ok=False, message=f"The emergency stop is active, so {name} was not run.")

        plan, approved = None, None
        if reasons and not self.dry_run:
            # Planning runs without any approval, so it can only look
            plan = self._run(tool, lambda context: self._plan(tool, args, context), None, None)
            if isinstance(plan, ToolResult):
                return plan  # it can't work anyway, so don't ask
            note["decision"] = request_approval(self.ask, f"{plan.description}  ({'; '.join(reasons)})", self.stop)
            if note["decision"] != "approved":
                why = {"expired": f"the confirmation expired after {CONFIRM_SECONDS} seconds",
                       "stopped": "the emergency stop was pressed"}.get(note["decision"], "you didn't clearly say yes")
                return ToolResult(ok=False, declined=True, message=f"{name} was not run, because {why}.")
            approved = tool.risk
        else:
            note["decision"] = "dry run" if self.dry_run else "automatic"
        if approved is Risk.POWER:
            self._may_have_shut_down = True
        result = self._run(tool, lambda context: tool.run(args, context), approved, plan and plan.target)
        return self._run_steps(result, after_reading) if tool.composite and result.ok else result

    def _run_steps(self, routine: ToolResult, after_reading: Optional[str]) -> ToolResult:
        """Runs what a routine asks for. Risky steps are confirmed one by one, like any other call."""
        steps: list[Step] = []
        for name, arguments in routine.data["calls"]:
            if self.stop.is_set():
                break
            result = self.execute(name, arguments, source="routine", after_reading=after_reading)
            if result.ok and self.tools[name].untrusted:
                after_reading = self.tools[name].untrusted
            steps.append(Step(tool=name, arguments=arguments, result=result))
        total, worked = len(routine.data["calls"]), sum(step.result.ok for step in steps)
        lines = [f"- {step.result.message}" for step in steps]
        if len(steps) < total:
            lines.append(f"- {total - len(steps)} step(s) were not run, because of the emergency stop.")
        return ToolResult(ok=worked == total, message="\n".join([
            f"{'[dry run] ' if self.dry_run else ''}{routine.message}: {worked} of {total} steps worked.", *lines]),
            steps=steps, dry_run=self.dry_run, untrusted=next((
                self.tools[s.tool].untrusted for s in steps if s.result.ok and self.tools[s.tool].untrusted), None))

    @staticmethod
    def _plan(tool: Tool, args: Args, context: Context) -> Plan:
        if tool.plan:
            return tool.plan(args, context)
        values = ", ".join(f"{key} = {visible(str(value))}" for key, value in args.model_dump(mode="json").items())
        return Plan(f"{tool.name}: {tool.description}" + (f" With {values}" if values else ""))

    def _run(self, tool: Tool, function: Callable[[Context], Any], approved: Optional[Risk], target: Any) -> Any:
        """Runs one step on the worker thread. Problems come back as a ToolResult."""
        cancelled = threading.Event()

        def halted() -> bool:
            return cancelled.is_set() or self.stop.is_set()
        services = self.context.services
        context = replace(self.context, os=GuardedOS(self.context.os, approved, halted), halted=halted, target=target,
                          services=services and services.guarded(approved, halted))
        try:
            return self._worker.run(lambda: function(context), self.tool_timeout, self.stop)
        except TimeoutError:
            return ToolResult(ok=False, unknown=True, message=(
                f"{tool.name} didn't finish within {self.tool_timeout:g} seconds, so it may or may not have worked."))
        except Aborted:
            return ToolResult(ok=False, unknown=True, message=(
                f"{tool.name} was cut off by the emergency stop, so it may or may not have worked."))
        except AgentError as e:
            return ToolResult(ok=False, message=str(e))
        except Exception as e:
            return ToolResult(ok=False, message=f"{tool.name} failed: {type(e).__name__}: {e}")
        finally:
            cancelled.set()  # if the call is still running somewhere, it must not touch Windows again

    def _write_log(self, tool: Optional[Tool], name: str, arguments: Any, source: str, decision: str,
                   result: ToolResult) -> None:
        if self.log is None:
            return
        known = set(tool.args.model_fields) - tool.secret_args if tool else set()
        shown, hidden = {}, []
        for key, value in (arguments.items() if isinstance(arguments, dict) else ()):
            if key in known:
                shown[key] = value
            else:  # secret, or made up by the model
                shown[str(key)] = f"[hidden, {len(str(value))} characters]"
                hidden.append(str(value))
        message = result.message
        if tool and result.ok and (tool.secret_output or (tool.secret_args and result.dry_run)):
            message = "[hidden]"
        hidden += [repr(value)[1:-1] for value in hidden]  # as it appears in error messages
        status = ("unknown" if result.unknown else "dry run" if result.dry_run else "ok" if result.ok else "not done")
        self.log.write(secret_values=[value for value in hidden if len(value) > 2], source=source, tool=name,
                       arguments=shown, risk=tool.risk.value if tool else None, decision=decision, status=status,
                       message=message)

    def schemas(self) -> list[dict[str, Any]]:
        """Tool definitions in the OpenAI function-calling format, like the backend's BaseTool."""
        return [{"type": "function", "function": {
            "name": tool.name, "description": tool.description, "parameters": _simplify(tool.args.model_json_schema()),
        }} for tool in self.tools.values() if tool.name not in self.blocked]
