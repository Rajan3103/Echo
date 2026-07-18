import asyncio
import httpx

async def test_plugins():
    print("1. Fetching Marketplace...")
    async with httpx.AsyncClient() as client:
        res = await client.get("http://localhost:8000/api/plugins/marketplace")
        if res.status_code == 200:
            print("Marketplace items:", [p['name'] for p in res.json()])
        
        print("\n2. Installing Weather Plugin (with missing permissions)...")
        res = await client.post("http://localhost:8000/api/plugins/install", json={
            "plugin_id": "com.echo.weather",
            "granted_permissions": [] # Deliberately missing network_access
        })
        print(f"Install Status: {res.status_code}")
        
        print("\n3. Testing Execution (Should fail due to security wrapper)...")
        res = await client.post("http://localhost:8000/api/plugins/execute", json={
            "plugin_id": "com.echo.weather",
            "action": "net_get_weather",
            "payload": {"city": "Seattle"}
        })
        print(f"Execution Result: {res.json()}")
        
        print("\n4. Toggling Plugin Off...")
        res = await client.post("http://localhost:8000/api/plugins/toggle/com.echo.weather")
        print(f"Toggle Result: {res.json()}")

if __name__ == "__main__":
    # Note: Requires uvicorn to be running in another terminal. 
    # For script testing without server, we can just test the manager directly.
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    from app.plugins.loader.manager import PluginManager
    from app.models.plugin import PluginManifest, PluginRegistryEntry
    from datetime import datetime
    
    print("\n--- Direct Manager Test ---")
    manager = PluginManager(None)
    manifest = PluginManifest(
        id="com.echo.weather",
        name="Weather Plugin",
        version="1.0.0",
        description="test",
        author="test",
        permissions=["network_access"],
        entry_point="weather.WeatherPlugin"
    )
    
    # Test 1: Install with correct permissions
    print("\nInstalling with correct permissions...")
    entry1 = PluginRegistryEntry(id=manifest.id, manifest=manifest, is_enabled=True, installed_at=datetime.utcnow(), granted_permissions=["network_access"])
    manager.load_plugin(entry1)
    res1 = manager.execute_plugin("com.echo.weather", "net_get_weather", {"city": "Seattle"})
    print(f"Success Result: {res1}")
    manager.unload_plugin("com.echo.weather")
    
    # Test 2: Install with missing permissions
    print("\nInstalling with missing permissions...")
    entry2 = PluginRegistryEntry(id=manifest.id, manifest=manifest, is_enabled=True, installed_at=datetime.utcnow(), granted_permissions=[])
    manager.load_plugin(entry2)
    res2 = manager.execute_plugin("com.echo.weather", "net_get_weather", {"city": "Seattle"})
    print(f"Blocked Result: {res2}")
