"""Where files are. The installed app keeps your data apart from the program, so updates never touch it."""
import os
import sys
from pathlib import Path

NAME = "Echo Desktop Agent"
FROZEN = bool(getattr(sys, "frozen", False))  # running as the installed app
PROGRAM = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parent.parent
HOME = Path(os.environ["LOCALAPPDATA"]) / NAME if FROZEN else PROGRAM
ENV, DATA, LOGS, MODELS = HOME / ".env", HOME / "data", HOME / "logs", HOME / "models"
YOUR_APPS = HOME / "apps.json"


def apps_file() -> Path:
    """Your own list if you made one, else the one that came with Echo."""
    return YOUR_APPS if YOUR_APPS.exists() else PROGRAM / "apps.json"


def command(options: str) -> str:
    """How to run Echo with these options, for messages."""
    return f"EchoConsole.exe {options}" if FROZEN else f"python main.py {options}"
