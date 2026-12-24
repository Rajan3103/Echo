from typing import List, Type

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth_deps import get_current_active_user
from app.core.deps import get_db
from app.models.tool import ToolPermission
from app.models.user import User
from app.schemas.tool import ToolPermissionResponse, ToolResponse
from app.services.tools.base import BaseTool, RiskLevel
from app.services.tools.registry import ToolRegistry

router = APIRouter()

def _requires_permission(tool: Type[BaseTool]) -> bool:
    # Mirrors ToolExecutionEngine._check_permission
    return tool.risk_level != RiskLevel.LOW

async def _set_permission(db: AsyncSession, user_id: int, tool_name: str, is_granted: bool) -> ToolPermission:
    tool = ToolRegistry.get_instance().get_tool(tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    if not _requires_permission(tool):
        raise HTTPException(
            status_code=400,
            detail="LOW risk tools are always allowed and have no permission to grant or revoke"
        )

    result = await db.execute(
        select(ToolPermission)
        .where(ToolPermission.user_id == user_id, ToolPermission.tool_name == tool_name)
    )
    permission = result.scalar_one_or_none()
    if permission is None:
        permission = ToolPermission(user_id=user_id, tool_name=tool_name)
        db.add(permission)
    permission.is_granted = is_granted
    await db.commit()
    return permission

@router.get("", response_model=List[ToolResponse])
async def list_tools(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    result = await db.execute(
        select(ToolPermission.tool_name)
        .where(ToolPermission.user_id == current_user.id, ToolPermission.is_granted.is_(True))
    )
    granted = set(result.scalars().all())
    return [
        ToolResponse(
            name=tool.name,
            description=tool.description,
            risk_level=tool.risk_level,
            parameters=tool.parameters.model_json_schema(),
            requires_permission=_requires_permission(tool),
            is_allowed=not _requires_permission(tool) or tool.name in granted,
        )
        for tool in ToolRegistry.get_instance().tools.values()
    ]

@router.post("/{tool_name}/grant", response_model=ToolPermissionResponse)
async def grant_tool(
    tool_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return await _set_permission(db, current_user.id, tool_name, True)

@router.post("/{tool_name}/revoke", response_model=ToolPermissionResponse)
async def revoke_tool(
    tool_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return await _set_permission(db, current_user.id, tool_name, False)
