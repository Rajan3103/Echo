from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

class PluginManifest(BaseModel):
    id: str
    name: str
    version: str
    description: str
    author: str
    permissions: List[str] = Field(default_factory=list)
    entry_point: str

class PluginRegistryEntry(BaseModel):
    id: str
    manifest: PluginManifest
    is_enabled: bool = False
    installed_at: datetime
    granted_permissions: List[str] = Field(default_factory=list)
