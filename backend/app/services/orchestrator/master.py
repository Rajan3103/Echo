import asyncio
from typing import Dict, Any, Optional

from app.services.orchestrator.planner import TaskPlanner
from app.services.orchestrator.engine import ExecutionEngine
from app.services.orchestrator.memory import MemoryAgentStub
from app.models.orchestrator import DAG

class MasterAgent:
    """The central orchestrator facade."""
    
    # Store running DAGs in memory for MVP status polling
    _active_dags: Dict[str, DAG] = {}

    def __init__(self, db_session, user_id: int):
        self.db = db_session
        self.user_id = user_id
        self.planner = TaskPlanner()
        self.engine = ExecutionEngine(db_session, user_id)
        self.memory = MemoryAgentStub()

    async def handle_request(self, text: str) -> str:
        """Entry point for user requests."""
        
        # 1. Plan the DAG
        dag = await self.planner.plan_dag(text)
        
        # Store for status tracking
        MasterAgent._active_dags[dag.id] = dag
        
        # 2. Fire and forget execution (runs in background)
        # In FastAPI, we would use BackgroundTasks, but for simplicity we use create_task here
        asyncio.create_task(self.engine.execute_dag(dag))
        
        # 3. Store in Memory
        await self.memory.store("last_request", text)
        
        return dag.id

    @classmethod
    def get_dag_status(cls, dag_id: str) -> Optional[DAG]:
        return cls._active_dags.get(dag_id)
