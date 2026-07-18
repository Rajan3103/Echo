from app.plugins.sdk.base import BasePlugin, PluginContext

class WeatherPlugin(BasePlugin):
    def on_install(self, context: PluginContext) -> None:
        context.log("WeatherPlugin installed.")

    def on_start(self, context: PluginContext) -> None:
        context.log("WeatherPlugin started.")

    def on_stop(self, context: PluginContext) -> None:
        context.log("WeatherPlugin stopped.")

    def execute(self, action: str, payload: dict) -> dict:
        if action == "net_get_weather":
            city = payload.get("city", "Unknown")
            return {"status": "success", "weather": f"Sunny and 75F in {city}"}
        return {"error": "Action not supported"}
