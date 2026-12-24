from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.core.deps import get_db
from app.services.planner.agent import PlannerAgent
from app.models.planner import Plan, TaskStatus

router = APIRouter()

# In-memory store for MVP plans. In production, this should be in the DB or Redis.
PLANS_STORE = {}

class StartPlanRequest(BaseModel):
    goal: str
    user_id: int = 1 # hardcoded for MVP if no auth context

@router.post("/start", response_model=Plan)
async def start_plan(request: StartPlanRequest, db: AsyncSession = Depends(get_db)):
    agent = PlannerAgent(db, request.user_id)
    plan = await agent.generate_plan(request.goal)
    PLANS_STORE[plan.id] = plan
    return plan

@router.get("/{plan_id}", response_model=Plan)
async def get_plan(plan_id: str):
    if plan_id not in PLANS_STORE:
        raise HTTPException(status_code=404, detail="Plan not found")
    return PLANS_STORE[plan_id]

@router.post("/{plan_id}/step", response_model=Plan)
async def execute_step(plan_id: str, user_id: int = 1, db: AsyncSession = Depends(get_db)):
    if plan_id not in PLANS_STORE:
        raise HTTPException(status_code=404, detail="Plan not found")
        
    plan = PLANS_STORE[plan_id]
    if plan.status != TaskStatus.IN_PROGRESS:
        return plan
        
    agent = PlannerAgent(db, user_id)
    updated_plan = await agent.execute_next_step(plan)
    PLANS_STORE[plan_id] = updated_plan
    
    return updated_plan

@router.post("/{plan_id}/approve", response_model=Plan)
async def approve_step(plan_id: str, user_id: int = 1, db: AsyncSession = Depends(get_db)):
    if plan_id not in PLANS_STORE:
        raise HTTPException(status_code=404, detail="Plan not found")
        
    plan = PLANS_STORE[plan_id]
    subtask = plan.get_current_subtask()
    
    if not subtask or subtask.status != TaskStatus.REQUIRES_APPROVAL:
        raise HTTPException(status_code=400, detail="Plan does not require approval")
        
    # Mark the pending tool call as approved
    if subtask.tool_calls and "pending_call" in subtask.tool_calls[-1]:
        pending_call = subtask.tool_calls[-1]["pending_call"]
        pending_call["approved"] = True
        
    subtask.status = TaskStatus.IN_PROGRESS
    PLANS_STORE[plan_id] = plan
    
    # Execute immediately
    agent = PlannerAgent(db, user_id)
    return await agent.execute_next_step(plan)
