from typing import Any, Dict
from pydantic import BaseModel

class ToolResponse(BaseModel):
    name: str
    description: str
    risk_level: str
    parameters: Dict[str, Any]
    # LOW risk tools run without a ToolPermission record
    requires_permission: bool
    # Whether the current user can run this tool right now
    is_allowed: bool

class ToolPermissionResponse(BaseModel):
    tool_name: str
    is_granted: bool

    class Config:
        from_attributes = True
