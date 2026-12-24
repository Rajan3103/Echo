from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.core.deps import get_db
from app.services.orchestrator.master import MasterAgent

router = APIRouter()

class OrchestratorRequest(BaseModel):
    text: str
    user_id: int = 1

@router.post("/request")
async def submit_request(req: OrchestratorRequest, db: AsyncSession = Depends(get_db)):
    agent = MasterAgent(db, req.user_id)
    dag_id = await agent.handle_request(req.text)
    return {"status": "success", "dag_id": dag_id}

@router.get("/status/{dag_id}")
async def get_status(dag_id: str):
    dag = MasterAgent.get_dag_status(dag_id)
    if not dag:
        raise HTTPException(status_code=404, detail="DAG not found.")
    return dag

@router.post("/approve/{dag_id}/{task_id}")
async def approve_task(dag_id: str, task_id: str):
    dag = MasterAgent.get_dag_status(dag_id)
    if not dag:
        raise HTTPException(status_code=404, detail="DAG not found.")
        
    if task_id not in dag.tasks:
        raise HTTPException(status_code=404, detail="Task not found in DAG.")
        
    task = dag.tasks[task_id]
    from app.models.orchestrator import TaskState
    if task.state == TaskState.WAITING_APPROVAL:
        task.state = TaskState.RUNNING
        return {"status": "success", "message": "Task approved and resumed."}
        
    return {"status": "error", "message": f"Task is not waiting for approval. Current state: {task.state}"}
