import importlib
import inspect
import logging
import pkgutil
import os
from typing import Dict, Type
from .base import BaseTool

logger = logging.getLogger(__name__)

class ToolRegistry:
    _instance = None
    
    def __init__(self):
        self.tools: Dict[str, Type[BaseTool]] = {}
        self._load_plugins()

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _load_plugins(self):
        """
        Dynamically discovers and loads all modules in the `plugins` package
        and registers any class inheriting from BaseTool.
        """
        plugins_dir = os.path.join(os.path.dirname(__file__), "plugins")
        if not os.path.exists(plugins_dir):
            return

        for _, module_name, _ in pkgutil.iter_modules([plugins_dir]):
            try:
                module = importlib.import_module(f"app.services.tools.plugins.{module_name}")
            except Exception as e:
                # e.g. desktop tools on a machine without a display
                logger.warning(f"Skipping tool plugin {module_name}: {e!r}")
                continue
            for name, obj in inspect.getmembers(module):
                if inspect.isclass(obj) and issubclass(obj, BaseTool) and obj != BaseTool:
                    self.register_tool(obj)

    def register_tool(self, tool_class: Type[BaseTool]):
        self.tools[tool_class.name] = tool_class
        print(f"Registered tool: {tool_class.name}")

    def get_tool(self, name: str) -> Type[BaseTool]:
        return self.tools.get(name)

    def get_all_schemas(self):
        return [tool_class.get_openai_schema() for tool_class in self.tools.values()]
