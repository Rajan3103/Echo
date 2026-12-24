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
    from agent.action_log import ActionLog
    from agent.apps import AppCatalog
    from agent.brain import Brain
    from agent.config import Settings
    from agent.console import ConsoleConfirmation
    from agent.emergency import start_hotkey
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
    to_cloud = model and settings.ai_provider == "openai"
    also_confirm = {"read_clipboard": "the text would be sent to OpenAI"} if to_cloud else {}
    key = settings.openai_api_key
    log = ActionLog(secrets=[key.get_secret_value()] if key else [])
    agent = Agent(Context(WindowsOS(), AppCatalog.load()), ask=ConsoleConfirmation(settings.speak_confirmations),
                  dry_run=options.dry_run or settings.dry_run, tool_timeout=settings.tool_timeout_seconds,
                  also_confirm=also_confirm, log=log)

    def on_emergency_stop():
        agent.emergency_stop()
        print("\n*** EMERGENCY STOP: nothing will run until you type /resume ***", flush=True)

    try:
        start_hotkey(settings.emergency_stop_hotkey, on_emergency_stop)
        print(f"Emergency stop: {settings.emergency_stop_hotkey}")
    except AgentError as e:
        print(f"WARNING: {e} Set EMERGENCY_STOP_HOTKEY in .env to another one.", file=sys.stderr)
    if agent.dry_run:
        print("Dry run: nothing will really happen.")
    brain = model and Brain(agent, model, settings.max_steps, settings.model_timeout_seconds,
                            settings.request_timeout_seconds, settings.history_turns)
    text_mode.run(agent, brain)
    return 0


if __name__ == "__main__":
    sys.exit(main())
