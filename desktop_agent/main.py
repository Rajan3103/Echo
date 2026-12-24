import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Echo desktop agent for Windows")
    parser.add_argument("--dry-run", action="store_true", help="show which tool would run without running it")
    options = parser.parse_args()
    if sys.platform != "win32":
        print("This app only runs on Windows.", file=sys.stderr)
        return 1
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # window titles can hold characters the console can't show

    from agent import text_mode, tools  # noqa: F401 - importing tools registers them
    from agent.apps import AppCatalog
    from agent.registry import Agent, Context
    from agent.windows import WindowsOS

    agent = Agent(Context(WindowsOS(), AppCatalog.load()), confirm=text_mode.ask_human, dry_run=options.dry_run)
    text_mode.run(agent)
    return 0


if __name__ == "__main__":
    sys.exit(main())
