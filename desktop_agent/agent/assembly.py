"""Builds the agent and the AI from the settings, for the console and the window."""
from typing import Optional

from . import memory_tools, online_tools, tools  # noqa: F401 - registers the tools
from .action_log import ActionLog
from .apps import AppCatalog
from .brain import Brain
from .config import Settings
from .errors import AgentError
from .gate import Ask
from .models import create_model
from .registry import Agent, Context
from .services import Services


def configure(agent: Agent, settings: Settings, *, use_ai: bool = True, dry_run: bool = False) -> None:
    """Applies the settings to an agent, also while it is in use. An emergency stop stays active."""
    chosen = settings.ask_first_tools | settings.blocked_tools
    if unknown := sorted(chosen - agent.tools.keys()):
        # A typing mistake must not leave a tool allowed
        raise AgentError(f"ASK_FIRST_TOOLS or BLOCKED_TOOLS names unknown tools: {', '.join(unknown)}")
    also_confirm = {name: "you chose to be asked" for name in settings.ask_first_tools}
    # The clipboard and emails may hold passwords and codes, so ask before they go to a cloud service
    if use_ai and settings.ai_provider == "openai":
        for name in ("read_clipboard", "list_emails", "read_email"):
            also_confirm[name] = "the text would be sent to OpenAI"
    agent.also_confirm = also_confirm
    agent.blocked = settings.blocked_tools
    agent.tool_timeout = settings.tool_timeout_seconds
    agent.dry_run = dry_run or settings.dry_run
    if agent.log:
        key = settings.openai_api_key
        agent.log.set_secrets([key.get_secret_value()] if key else [])


def create_agent(settings: Settings, ask: Optional[Ask], services: Services, *, use_ai: bool = True, dry_run: bool = False) -> Agent:
    from .windows import WindowsOS
    agent = Agent(Context(WindowsOS(), AppCatalog.load(), services), ask=ask, log=ActionLog())
    configure(agent, settings, use_ai=use_ai, dry_run=dry_run)
    return agent


def create_brain(agent: Agent, settings: Settings) -> Optional[Brain]:
    model = create_model(settings)
    return model and Brain(agent, model, settings.max_steps, settings.model_timeout_seconds,
                           settings.request_timeout_seconds, settings.history_turns)
