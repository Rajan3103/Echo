import json
import logging
from typing import Dict, Any, List

from app.models.orchestrator import DAG, OrchestratorTask
from app.services.orchestrator.registry import AgentRegistry
from app.core.config import settings

try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

logger = logging.getLogger(__name__)

class TaskPlanner:
    def __init__(self):
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model = "gemini-2.5-pro"
        else:
            self.client = None

    async def plan_dag(self, user_request: str) -> DAG:
        """Takes a user request and returns a DAG of tasks using the LLM."""
        
        if not self.client:
            # Fallback for mock mode testing
            logger.warning("LLM not available. Using mock DAG.")
            return self._create_mock_dag(user_request)
            
        agents_desc = AgentRegistry.get_agent_descriptions()
        
        prompt = f"""
You are the Master Planner for an autonomous multi-agent system.
Break down the user's request into a Directed Acyclic Graph (DAG) of discrete tasks.
Assign each task to the most appropriate agent.

Available Agents:
{agents_desc}

User Request: "{user_request}"

Output the plan strictly as a JSON object with this schema:
{{
    "tasks": [
        {{
            "id": "task_1",
            "description": "Clear description of the task",
            "target_agent": "agent_name",
            "dependencies": [] // Array of task IDs that must complete before this one
        }},
        ...
    ]
}}
Ensure the dependencies form a valid DAG (no cycles).
Return ONLY the raw JSON object, no markdown blocks.
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            
            raw_json = response.text.strip()
            if raw_json.startswith("```json"):
                raw_json = raw_json[7:-3]
            elif raw_json.startswith("```"):
                raw_json = raw_json[3:-3]
                
            data = json.loads(raw_json.strip())
            
            dag = DAG(original_request=user_request, tasks={})
            for t_data in data.get("tasks", []):
                task = OrchestratorTask(
                    id=t_data["id"],
                    description=t_data["description"],
                    target_agent=t_data["target_agent"],
                    dependencies=t_data.get("dependencies", [])
                )
                dag.tasks[task.id] = task
                
            return dag
            
        except Exception as e:
            logger.error(f"Failed to plan DAG via LLM: {e}")
            return self._create_mock_dag(user_request)

    def _create_mock_dag(self, request: str) -> DAG:
        """Creates a simple mock DAG for testing when LLM is unavailable."""
        dag = DAG(original_request=request, tasks={})
        
        task1 = OrchestratorTask(
            id="t1",
            description="Research the topic",
            target_agent="research",
            dependencies=[]
        )
        task2 = OrchestratorTask(
            id="t2",
            description="Email the summary",
            target_agent="email",
            dependencies=["t1"]
        )
        
        dag.tasks[task1.id] = task1
        dag.tasks[task2.id] = task2
        
        return dag
