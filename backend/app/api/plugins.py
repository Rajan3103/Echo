from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Dict, Any, List
from datetime import datetime

from app.core.deps import get_db
from app.models.plugin import PluginManifest, PluginRegistryEntry
from app.plugins.loader.manager import PluginManager

router = APIRouter()

# Mock Marketplace
MOCK_MARKETPLACE = [
    PluginManifest(
        id="com.echo.weather",
        name="Weather Plugin",
        version="1.0.0",
        description="Fetches real-time weather data.",
        author="Echo Team",
        permissions=["network_access"],
        entry_point="weather.WeatherPlugin"
    ),
    PluginManifest(
        id="com.echo.sysinfo",
        name="System Info",
        version="1.1.0",
        description="Reads local system stats.",
        author="Community",
        permissions=["system_exec"],
        entry_point="sysinfo.SysInfoPlugin"
    )
]

# In a real app, this goes to DB. Simulating DB here.
INSTALLED_PLUGINS: Dict[str, PluginRegistryEntry] = {}
# Global plugin manager
manager = PluginManager(db_session=None)

class InstallRequest(BaseModel):
    plugin_id: str
    granted_permissions: List[str]

class ExecuteRequest(BaseModel):
    plugin_id: str
    action: str
    payload: Dict[str, Any]

@router.get("/marketplace")
async def get_marketplace():
    return MOCK_MARKETPLACE

@router.get("/installed")
async def get_installed():
    return list(INSTALLED_PLUGINS.values())

@router.post("/install")
async def install_plugin(request: InstallRequest):
    manifest = next((m for m in MOCK_MARKETPLACE if m.id == request.plugin_id), None)
    if not manifest:
        raise HTTPException(status_code=404, detail="Plugin not found in marketplace.")
        
    entry = PluginRegistryEntry(
        id=manifest.id,
        manifest=manifest,
        is_enabled=True,
        installed_at=datetime.utcnow(),
        granted_permissions=request.granted_permissions
    )
    
    INSTALLED_PLUGINS[manifest.id] = entry
    
    # Normally we would download the python file here. 
    # For `com.echo.weather`, we already created `weather.py`.
    
    success = manager.load_plugin(entry)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to load plugin code.")
        
    return {"status": "success", "plugin": entry}

@router.post("/toggle/{plugin_id}")
async def toggle_plugin(plugin_id: str):
    if plugin_id not in INSTALLED_PLUGINS:
        raise HTTPException(status_code=404, detail="Plugin not installed.")
        
    entry = INSTALLED_PLUGINS[plugin_id]
    entry.is_enabled = not entry.is_enabled
    
    if entry.is_enabled:
        manager.load_plugin(entry)
    else:
        manager.unload_plugin(plugin_id)
        
    return {"status": "success", "is_enabled": entry.is_enabled}

@router.post("/execute")
async def execute_plugin(request: ExecuteRequest):
    return manager.execute_plugin(request.plugin_id, request.action, request.payload)
