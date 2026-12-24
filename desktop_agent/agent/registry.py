"""Validated tool calls. This is the only door between a caller (you or an AI) and the tools."""
import threading
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Optional

from pydantic import BaseModel, ConfigDict, ValidationError

from .apps import AppCatalog
from .errors import AgentError
from .worker import Worker


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolResult(BaseModel):
    ok: bool
    message: str
    data: dict[str, Any] = {}
    dry_run: bool = False
    # The tool was cut off, so it may or may not have taken effect
    unknown: bool = False

    @property
    def succeeded(self) -> bool:
        """True only if the tool really ran and reported success."""
        return self.ok and not self.dry_run and not self.unknown


@dataclass
class Context:
    os: Any  # WindowsOS, or a fake in tests
    apps: AppCatalog
    # Set when a tool times out, so that long-running ones can stop
    cancelled: threading.Event = field(default_factory=threading.Event)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[Args]
    run: Callable[[Any, Context], ToolResult]
    needs_confirmation: bool = False
    read_only: bool = False


TOOLS: dict[str, Tool] = {}


def tool(name: str, args: type[Args] = Args, needs_confirmation: bool = False, read_only: bool = False):
    def register(function):
        if name in TOOLS:
            raise ValueError(f"Duplicate tool {name}")
        TOOLS[name] = Tool(name, " ".join(function.__doc__.split()), args, function, needs_confirmation, read_only)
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


def _refuse(_tool: Tool, _args: Args) -> bool:
    return False


@dataclass
class Agent:
    context: Context
    # Must ask a human. By default tools that need confirmation are refused.
    confirm: Callable[[Tool, Args], bool] = _refuse
    dry_run: bool = False
    tool_timeout: float = 30
    # Tools that need confirmation on top of those that always do
    also_confirm: frozenset[str] = frozenset()
    tools: dict[str, Tool] = field(default_factory=lambda: dict(TOOLS))

    def __post_init__(self):
        self._worker = Worker(setup=self.context.os.prepare_thread)

    def execute(self, name: str, arguments: Optional[dict[str, Any]] = None) -> ToolResult:
        tool = self.tools.get(name)
        if tool is None:
            return ToolResult(ok=False, message=f"There is no tool called '{name}'.")
        try:
            args = tool.args.model_validate(arguments or {})
        except ValidationError as e:
            problems = "; ".join(
                f"{'.'.join(map(str, error['loc'])) or 'arguments'}: {error['msg']}" for error in e.errors())
            return ToolResult(ok=False, message=f"Invalid arguments for {name}: {problems}")
        if self.dry_run:
            return ToolResult(ok=True, dry_run=True, message=f"[dry run] {name} {args.model_dump(mode='json')}")
        if (tool.needs_confirmation or name in self.also_confirm) and not self.confirm(tool, args):
            return ToolResult(ok=False, message=f"{name} was not confirmed, so nothing happened.")
        # The time limit starts after the confirmation, which may take as long as it likes
        context = replace(self.context, cancelled=threading.Event())
        try:
            return self._worker.run(lambda: tool.run(args, context), self.tool_timeout)
        except TimeoutError:
            context.cancelled.set()
            return ToolResult(ok=False, unknown=True, message=(
                f"{name} didn't finish within {self.tool_timeout:g} seconds, so it may or may not have worked."))
        except KeyboardInterrupt:
            context.cancelled.set()
            raise
        except AgentError as e:
            return ToolResult(ok=False, message=str(e))
        except Exception as e:
            return ToolResult(ok=False, message=f"{name} failed: {type(e).__name__}: {e}")

    def schemas(self) -> list[dict[str, Any]]:
        """Tool definitions in the OpenAI function-calling format, like the backend's BaseTool."""
        return [{"type": "function", "function": {
            "name": tool.name, "description": tool.description, "parameters": _simplify(tool.args.model_json_schema()),
        }} for tool in self.tools.values()]
