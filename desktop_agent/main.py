import argparse
import os
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Echo desktop agent for Windows")
    parser.add_argument("--dry-run", action="store_true", help="show which tools would run without running them")
    parser.add_argument("--no-ai", action="store_true", help="only accept direct commands")
    parser.add_argument("--ui", action="store_true", help="window with an animated orb, voice and a tray icon")
    parser.add_argument("--connections", action="store_true", help="show which online services are set up")
    parser.add_argument("--connect", metavar="NAME", help="set up web_search, google_calendar, gmail or spotify")
    parser.add_argument("--disconnect", metavar="NAME", help="remove its key or sign-in")
    parser.add_argument("--voice", action="store_true", help="hands-free voice")
    parser.add_argument("--setup-voice", action="store_true", help="download the voice models, once")
    parser.add_argument("--list-audio", action="store_true", help="list microphones and speakers")
    options = parser.parse_args()
    if sys.platform != "win32":
        print("This app only runs on Windows.", file=sys.stderr)
        return 1
    if sys.stdout is None:  # pythonw has no console
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # window titles can hold characters the console can't show

    if options.ui:
        try:
            from agent.ui import app
        except ImportError as e:
            print(f"The window needs more packages ({e.name}). Run: python -m pip install -r requirements-ui.txt",
                  file=sys.stderr)
            return 1
        return app.run(dry_run=options.dry_run, use_ai=not options.no_ai)

    from agent import text_mode, tools  # noqa: F401 - importing tools registers them
    from agent.assembly import create_agent, create_brain
    from agent.config import Settings
    from agent.console import ConsoleConfirmation
    from agent.emergency import start_hotkey
    from agent.errors import AgentError
    from agent.reminders import ReminderClock
    from agent.services import create_services

    services, connections = create_services()
    if options.connections or options.connect or options.disconnect:
        from agent import connect
        try:
            return connect.run(connections, options.connect, options.disconnect)
        except AgentError as e:
            print(e, file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("\nCancelled.")
            return 1
    try:
        settings = Settings.load()
    except AgentError as e:
        print(e, file=sys.stderr)
        return 1
    if options.voice or options.setup_voice or options.list_audio:
        try:
            from agent.voice import audio, setup, start
        except ImportError as e:
            print(f"Voice needs more packages ({e.name}). Run: python -m pip install -r requirements-voice.txt",
                  file=sys.stderr)
            return 1
        try:
            if options.list_audio:
                print(audio.list_devices())
                return 0
            if options.setup_voice:
                setup.download(settings)
                return 0
        except AgentError as e:
            print(e, file=sys.stderr)
            return 1
    try:
        agent = create_agent(settings, ConsoleConfirmation(settings.speak_confirmations), services,
                             use_ai=not options.no_ai,
                             dry_run=options.dry_run)
    except AgentError as e:
        print(e, file=sys.stderr)
        return 1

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
    brain = None if options.no_ai else create_brain(agent, settings)
    speaking = []

    def remind(text: str) -> None:
        print(f"\n*** {text} ***", flush=True)
        for assistant in speaking:
            assistant.announce(text)
    ReminderClock(services.memory, remind).start()
    if options.voice:
        by_keyboard = agent.ask
        try:
            start.run(agent, brain, settings, on_ready=speaking.append)
            return 0
        except KeyboardInterrupt:
            print()
            return 0
        except AgentError as e:
            print(f"Voice is off: {e}\nContinuing in text mode.", file=sys.stderr)
            agent.ask = by_keyboard
            speaking.clear()
    text_mode.run(agent, brain)
    return 0


if __name__ == "__main__":
    sys.exit(main())
