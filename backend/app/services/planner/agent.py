import logging
import json
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planner import Plan, Subtask, TaskStatus
from app.services.tools.engine import ToolExecutionEngine
from app.services.tools.registry import ToolRegistry
from app.core.config import settings

try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

logger = logging.getLogger(__name__)

class PlannerAgent:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self.tool_engine = ToolExecutionEngine(db, user_id)
        self.registry = ToolRegistry.get_instance()
        self.MAX_RETRIES = 3
        
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model = "gemini-2.5-flash"
        else:
            self.client = None
            logger.warning("Gemini GenAI client not initialized for Planner Agent.")

    async def generate_plan(self, goal: str) -> Plan:
        """Decomposes a high-level goal into actionable subtasks."""
        plan = Plan(goal=goal)
        
        if not self.client:
            # Fallback mock if no LLM
            plan.subtasks.append(Subtask(description="LLM not configured. Cannot plan."))
            plan.mark_failed()
            return plan

        tools = self.registry.get_all_tools()
        tool_descriptions = "\n".join([f"- {t.name}: {t.description}" for t in tools])

        prompt = f"""You are an autonomous planning agent. Break down the following goal into a sequence of actionable subtasks.
You have access to the following tools:
{tool_descriptions}

Return a JSON array of strings, where each string is a clear description of a subtask.
Goal: {goal}
"""
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            
            # Extract JSON array
            content = response.text
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].strip()
                
            tasks_list = json.loads(content)
            for task_desc in tasks_list:
                plan.subtasks.append(Subtask(description=task_desc))
                
        except Exception as e:
            logger.error(f"Failed to generate plan: {e}")
            plan.subtasks.append(Subtask(description=f"Error generating plan: {str(e)}"))
            plan.mark_failed()

        return plan

    async def execute_next_step(self, plan: Plan) -> Plan:
        """Executes the next pending or in_progress subtask."""
        if plan.status != TaskStatus.IN_PROGRESS:
            return plan

        subtask = plan.get_current_subtask()
        if not subtask:
            plan.mark_completed()
            return plan

        if subtask.status == TaskStatus.REQUIRES_APPROVAL:
            return plan # Must be approved via another endpoint

        subtask.status = TaskStatus.IN_PROGRESS
        
        # In a real implementation, we would query the LLM to select the tool and arguments based on the subtask description
        # For this MVP architecture, we will simulate the LLM choosing a tool and executing it.
        # This is where the core autonomous loop happens.
        
        # 1. Ask LLM which tool to use
        tool_call_payload = await self._select_tool_for_subtask(plan, subtask)
        
        if not tool_call_payload:
            subtask.error = "LLM failed to select a valid tool."
            return await self._handle_failure(plan, subtask)
            
        # 2. Check if tool requires approval (RiskLevel.HIGH)
        tool_class = self.registry.get_tool(tool_call_payload["name"])
        if tool_class and tool_class.risk_level == "HIGH" and not tool_call_payload.get("approved"):
            subtask.status = TaskStatus.REQUIRES_APPROVAL
            subtask.result = f"Requires user approval to execute {tool_call_payload['name']}"
            # Stash the intended call to be executed upon approval
            subtask.tool_calls.append({"pending_call": tool_call_payload})
            return plan

        # 3. Execute tool
        result = await self.tool_engine.execute_tool(tool_call_payload["name"], tool_call_payload.get("arguments", {}))
        subtask.tool_calls.append({"call": tool_call_payload, "result": result})
        
        # 4. Evaluate success
        is_success = await self._evaluate_result(subtask.description, result)
        
        if is_success:
            subtask.status = TaskStatus.COMPLETED
            subtask.result = str(result.get("content", "Success"))
            plan.current_step_index += 1
            if plan.current_step_index >= len(plan.subtasks):
                plan.mark_completed()
        else:
            subtask.error = str(result.get("content", "Failed"))
            plan = await self._handle_failure(plan, subtask)
            
        return plan

    async def _handle_failure(self, plan: Plan, subtask: Subtask) -> Plan:
        subtask.retries += 1
        if subtask.retries >= self.MAX_RETRIES:
            subtask.status = TaskStatus.FAILED
            plan.mark_failed()
        else:
            subtask.status = TaskStatus.PENDING # Ready to be tried again
        return plan

    async def _select_tool_for_subtask(self, plan: Plan, subtask: Subtask) -> Optional[Dict[str, Any]]:
        """Uses LLM to pick the right tool and arguments for the subtask."""
        if not self.client:
            return None
            
        tools = self.registry.get_all_tools()
        tools_json = []
        for t in tools:
            schema = t.get_schema()
            tools_json.append(schema)

        prompt = f"""You are an autonomous agent executing a step in a plan.
Goal: {plan.goal}
Current Subtask: {subtask.description}
Previous Tool Calls for this subtask: {json.dumps(subtask.tool_calls)}

Available Tools:
{json.dumps(tools_json, indent=2)}

Based on the subtask, select exactly ONE tool to call. Return ONLY a JSON object with 'name' (string) and 'arguments' (object)."""

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            content = response.text
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].strip()
                
            return json.loads(content)
        except Exception as e:
            logger.error(f"Tool selection failed: {e}")
            return None

    async def _evaluate_result(self, subtask_desc: str, tool_result: Dict[str, Any]) -> bool:
        """Uses LLM to determine if the tool execution satisfied the subtask."""
        if not self.client:
            return True # Assume success if no LLM
            
        if "Error:" in str(tool_result.get("content", "")):
            return False
            
        prompt = f"""Subtask: {subtask_desc}
Tool Execution Result: {json.dumps(tool_result)}

Did the tool execution successfully accomplish the subtask? Return strictly 'YES' or 'NO'."""
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return "YES" in response.text.upper()
        except:
            return True
