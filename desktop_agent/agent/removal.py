"""Deletes what Echo saved, for the uninstaller."""
import shutil

from . import autostart, paths
from .errors import AgentError
from .vault import WindowsVault


def remove_data() -> None:
    if not paths.FROZEN:
        raise AgentError("This only works in the installed app. Here, your data is in the project folder.")
    WindowsVault().delete_all()
    autostart.set_enabled(False)
    try:
        for folder in (paths.DATA, paths.LOGS, paths.MODELS):
            if folder.exists():
                shutil.rmtree(folder)
        for file in (paths.ENV, paths.ENV.with_name(".env.new"), paths.YOUR_APPS):
            file.unlink(missing_ok=True)
        if paths.HOME.exists() and not any(paths.HOME.iterdir()):  # anything else in there is yours
            paths.HOME.rmdir()
    except OSError as e:
        raise AgentError(f"Some files in {paths.HOME} couldn't be deleted: {e}") from e
