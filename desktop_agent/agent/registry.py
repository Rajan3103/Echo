"""Validated tool calls. This is the only door between a caller (you or an AI) and the tools."""
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from pydantic import BaseModel, ConfigDict, ValidationError

from .apps import AppCatalog
from .errors import AgentError


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolResult(BaseModel):
    ok: bool
    message: str
    data: dict[str, Any] = {}


@dataclass
class Context:
    os: Any  # WindowsOS, or a fake in tests
    apps: AppCatalog


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[Args]
    run: Callable[[Any, Context], ToolResult]
    needs_confirmation: bool = False


TOOLS: dict[str, Tool] = {}


def tool(name: str, args: type[Args] = Args, needs_confirmation: bool = False):
    def register(function):
        if name in TOOLS:
            raise ValueError(f"Duplicate tool {name}")
        TOOLS[name] = Tool(name, " ".join(function.__doc__.split()), args, function, needs_confirmation)
        return function
    return register


def _refuse(_tool: Tool, _args: Args) -> bool:
    return False


@dataclass
class Agent:
    context: Context
    # Must ask a human. By default tools that need confirmation are refused.
    confirm: Callable[[Tool, Args], bool] = _refuse
    dry_run: bool = False
    tools: dict[str, Tool] = field(default_factory=lambda: dict(TOOLS))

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
            return ToolResult(ok=True, message=f"[dry run] {name} {args.model_dump(mode='json')}")
        if tool.needs_confirmation and not self.confirm(tool, args):
            return ToolResult(ok=False, message=f"{name} was not confirmed, so nothing happened.")
        try:
            return tool.run(args, self.context)
        except AgentError as e:
            return ToolResult(ok=False, message=str(e))
        except Exception as e:
            return ToolResult(ok=False, message=f"{name} failed: {type(e).__name__}: {e}")

    def schemas(self) -> list[dict[str, Any]]:
        """Tool definitions in the OpenAI function-calling format, like the backend's BaseTool."""
        return [{"type": "function", "function": {
            "name": tool.name, "description": tool.description, "parameters": tool.args.model_json_schema(),
        }} for tool in self.tools.values()]
