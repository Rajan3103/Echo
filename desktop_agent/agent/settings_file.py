"""Changes settings in .env, keeping its comments and everything else in it."""
import os
import shutil
from pathlib import Path
from typing import Mapping

from dotenv import dotenv_values, set_key

from .config import DEFAULT_PATH, Settings
from .errors import AgentError


def save(changes: Mapping[str, str], path: Path = DEFAULT_PATH, environ: Mapping[str, str] = os.environ) -> Settings:
    """Checks the new settings, then writes them. If anything is wrong, .env stays as it was."""
    if any(ord(c) < 32 for value in changes.values() for c in value):
        raise AgentError("Settings can't contain line breaks or other control characters.")
    draft = path.with_name(".env.new")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            shutil.copyfile(path, draft)
        else:
            draft.write_text("", encoding="utf-8")
        for name, value in changes.items():
            set_key(draft, name.upper(), value, quote_mode="auto", encoding="utf-8")
        written = dotenv_values(draft)
        if wrong := [name.upper() for name, value in changes.items() if written.get(name.upper()) != value]:
            raise AgentError(f"{', '.join(wrong)} contains characters that .env can't hold.")
        settings = Settings.load(draft, environ)
        os.replace(draft, path)
        return settings
    except OSError as e:
        raise AgentError(f"The settings couldn't be saved: {e.strerror}") from e
    finally:
        draft.unlink(missing_ok=True)  # it may hold the API key
