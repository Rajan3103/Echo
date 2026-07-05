from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.tool import ToolPermission
from .registry import ToolRegistry
from .base import RiskLevel

class ToolExecutionEngine:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self.registry = ToolRegistry.get_instance()

    async def _check_permission(self, tool_name: str, risk_level: str) -> bool:
        """
        Checks if the user has granted permission to execute this tool.
        LOW risk tools are auto-approved. MEDIUM and HIGH require DB records.
        """
        if risk_level == RiskLevel.LOW:
            return True
            
        result = await self.db.execute(
            select(ToolPermission)
            .where(ToolPermission.user_id == self.user_id, ToolPermission.tool_name == tool_name)
        )
        permission = result.scalar_one_or_none()
        
        return permission is not None and permission.is_granted

    async def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validates permissions and executes the requested tool.
        Returns a payload suitable for appending to the LLM message history.
        """
        tool_class = self.registry.get_tool(tool_name)
        if not tool_class:
            return {"role": "tool", "name": tool_name, "content": "Error: Tool not found."}

        # Check permissions
        has_permission = await self._check_permission(tool_class.name, tool_class.risk_level)
        if not has_permission:
            return {
                "role": "tool",
                "name": tool_name,
                "content": f"Error: Permission denied. Please grant permission for the '{tool_name}' tool in Settings."
            }

        try:
            # Instantiate and execute
            tool_instance = tool_class()
            result = await tool_instance.execute(**arguments)
            return {
                "role": "tool",
                "name": tool_name,
                "content": str(result)
            }
        except Exception as e:
            return {
                "role": "tool",
                "name": tool_name,
                "content": f"Error executing tool: {str(e)}"
            }
