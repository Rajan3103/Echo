import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Echo desktop agent for Windows")
    parser.add_argument("--dry-run", action="store_true", help="show which tools would run without running them")
    parser.add_argument("--no-ai", action="store_true", help="only accept direct commands")
    options = parser.parse_args()
    if sys.platform != "win32":
        print("This app only runs on Windows.", file=sys.stderr)
        return 1
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # window titles can hold characters the console can't show

    from agent import text_mode, tools  # noqa: F401 - importing tools registers them
    from agent.apps import AppCatalog
    from agent.brain import Brain
    from agent.config import Settings
    from agent.errors import AgentError
    from agent.models import create_model
    from agent.registry import Agent, Context
    from agent.windows import WindowsOS

    try:
        settings = Settings.load()
    except AgentError as e:
        print(e, file=sys.stderr)
        return 1
    model = None if options.no_ai else create_model(settings)
    # The clipboard may hold passwords, so ask before its text goes to a cloud service
    also_confirm = frozenset({"read_clipboard"} if model and settings.ai_provider == "openai" else ())
    agent = Agent(Context(WindowsOS(), AppCatalog.load()), confirm=text_mode.ask_human, dry_run=options.dry_run,
                  tool_timeout=settings.tool_timeout_seconds, also_confirm=also_confirm)
    brain = model and Brain(agent, model, settings.max_steps, settings.model_timeout_seconds,
                            settings.request_timeout_seconds, settings.history_turns)
    text_mode.run(agent, brain)
    return 0


if __name__ == "__main__":
    sys.exit(main())
