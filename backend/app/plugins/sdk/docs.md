# Echo Plugin Developer Guide

Welcome to the Echo Plugin SDK! Plugins allow you to extend Echo's autonomous capabilities safely.

## Core Concepts

1. **The SDK**: All plugins must inherit from `app.plugins.sdk.base.BasePlugin`.
2. **Permissions**: You must declare a `PluginManifest` with the specific permissions you need (e.g. `network_access`, `file_read`). If a user doesn't grant them, your plugin will be blocked by the `SecurityWrapper`.
3. **Lifecycle**:
   - `on_install(context)`: Setup database tables or default configs.
   - `on_start(context)`: Initialize connections.
   - `on_stop(context)`: Cleanup.
   - `execute(action, payload)`: The main routing function for your plugin's tools.

## Example Plugin

```python
from app.plugins.sdk.base import BasePlugin, PluginContext

class HelloWorldPlugin(BasePlugin):
    def on_install(self, context: PluginContext) -> None:
        context.log("HelloWorld installed!")

    def on_start(self, context: PluginContext) -> None:
        context.log("HelloWorld started!")

    def on_stop(self, context: PluginContext) -> None:
        context.log("HelloWorld stopped!")

    def execute(self, action: str, payload: dict) -> dict:
        if action == "greet":
            name = payload.get("name", "World")
            return {"message": f"Hello, {name}!"}
        return {"error": "Unknown action"}
```
