from abc import ABC, abstractmethod
from typing import Dict, Any

class PluginContext:
    """Context passed to plugins, providing secure access to core features."""
    def __init__(self, db_session, plugin_id: str):
        self._db = db_session
        self.plugin_id = plugin_id

    def log(self, message: str):
        print(f"[Plugin:{self.plugin_id}] {message}")

class BasePlugin(ABC):
    """Base class that all Echo plugins must inherit from."""
    
    @abstractmethod
    def on_install(self, context: PluginContext) -> None:
        """Called once when the plugin is installed."""
        pass

    @abstractmethod
    def on_start(self, context: PluginContext) -> None:
        """Called when the plugin is loaded into memory."""
        pass

    @abstractmethod
    def on_stop(self, context: PluginContext) -> None:
        """Called before the plugin is unloaded."""
        pass

    @abstractmethod
    def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """The main entrypoint for the plugin's capabilities."""
        pass
