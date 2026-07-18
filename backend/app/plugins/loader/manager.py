import importlib
import sys
import os
import logging
from typing import Dict, Optional
from app.plugins.sdk.base import BasePlugin, PluginContext
from app.models.plugin import PluginManifest, PluginRegistryEntry

logger = logging.getLogger(__name__)

class SecurityWrapper:
    """Wraps plugin execution to enforce permission manifests."""
    def __init__(self, plugin: BasePlugin, registry_entry: PluginRegistryEntry):
        self._plugin = plugin
        self._entry = registry_entry

    def _check_permission(self, action: str):
        # A simple mock permission check logic
        # In reality, this would map actions to required permissions
        if action.startswith("system_") and "system_exec" not in self._entry.granted_permissions:
            raise PermissionError(f"Plugin {self._entry.id} lacks 'system_exec' permission.")
        if action.startswith("net_") and "network_access" not in self._entry.granted_permissions:
            raise PermissionError(f"Plugin {self._entry.id} lacks 'network_access' permission.")

    def on_start(self, context: PluginContext):
        self._plugin.on_start(context)

    def on_stop(self, context: PluginContext):
        self._plugin.on_stop(context)

    def execute(self, action: str, payload: dict) -> dict:
        self._check_permission(action)
        return self._plugin.execute(action, payload)


class PluginManager:
    """Dynamically loads and manages plugins."""
    def __init__(self, db_session):
        self.db = db_session
        self._loaded_plugins: Dict[str, SecurityWrapper] = {}
        self.plugins_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "installed")
        
        # Ensure __init__.py exists for importlib
        if not os.path.exists(self.plugins_dir):
            os.makedirs(self.plugins_dir)
        init_file = os.path.join(self.plugins_dir, "__init__.py")
        if not os.path.exists(init_file):
            open(init_file, 'a').close()

    def load_plugin(self, entry: PluginRegistryEntry) -> bool:
        """Dynamically imports and instantiates a plugin."""
        if not entry.is_enabled:
            return False
            
        try:
            # Entry point format: "module_name.ClassName"
            module_name, class_name = entry.manifest.entry_point.rsplit(".", 1)
            full_module_name = f"app.plugins.installed.{module_name}"
            
            # Hot reload support
            if full_module_name in sys.modules:
                module = importlib.reload(sys.modules[full_module_name])
            else:
                module = importlib.import_module(full_module_name)
                
            plugin_class = getattr(module, class_name)
            plugin_instance = plugin_class()
            
            wrapped = SecurityWrapper(plugin_instance, entry)
            context = PluginContext(self.db, entry.id)
            
            wrapped.on_start(context)
            self._loaded_plugins[entry.id] = wrapped
            logger.info(f"Loaded plugin: {entry.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load plugin {entry.id}: {e}")
            return False

    def unload_plugin(self, plugin_id: str):
        if plugin_id in self._loaded_plugins:
            context = PluginContext(self.db, plugin_id)
            self._loaded_plugins[plugin_id].on_stop(context)
            del self._loaded_plugins[plugin_id]
            logger.info(f"Unloaded plugin: {plugin_id}")

    def execute_plugin(self, plugin_id: str, action: str, payload: dict) -> dict:
        if plugin_id not in self._loaded_plugins:
            return {"error": "Plugin not loaded or disabled."}
            
        try:
            return self._loaded_plugins[plugin_id].execute(action, payload)
        except PermissionError as e:
            return {"error": f"Security Block: {e}"}
        except Exception as e:
            return {"error": f"Execution Error: {e}"}
