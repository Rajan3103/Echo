from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from app.models.workflow import Workflow, WorkflowExecutionResult
from app.services.workflow.engine import WorkflowEngine

router = APIRouter()
engine = WorkflowEngine()

# Mock database for MVP
mock_db: Dict[str, Workflow] = {}

@router.get("/")
async def list_workflows():
    return {"workflows": list(mock_db.values())}

@router.post("/")
async def save_workflow(workflow: Workflow):
    mock_db[workflow.id] = workflow
    return {"status": "success", "id": workflow.id}

@router.post("/{workflow_id}/execute")
async def execute_workflow(workflow_id: str) -> WorkflowExecutionResult:
    if workflow_id not in mock_db:
        raise HTTPException(status_code=404, detail="Workflow not found")
        
    workflow = mock_db[workflow_id]
    result = await engine.execute(workflow)
    return result

@router.get("/templates")
async def get_templates():
    # Provide a simple demo template
    demo = Workflow(
        name="Daily AI News to Email",
        description="Scrapes AI news and sends a summary.",
        nodes=[
            {
                "id": "node_1",
                "type": "custom",
                "position": {"x": 100, "y": 100},
                "data": {"label": "Manual Trigger", "type": "trigger"}
            },
            {
                "id": "node_2",
                "type": "custom",
                "position": {"x": 300, "y": 100},
                "data": {"label": "Research LLM", "type": "llm", "config": {"prompt": "Summarize AI news"}}
            },
            {
                "id": "node_3",
                "type": "custom",
                "position": {"x": 500, "y": 100},
                "data": {"label": "Send Email", "type": "email", "config": {"to": "team@echo.local"}}
            }
        ],
        edges=[
            {"id": "e1-2", "source": "node_1", "target": "node_2"},
            {"id": "e2-3", "source": "node_2", "target": "node_3"}
        ]
    )
    return {"templates": [demo]}
