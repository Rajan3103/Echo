from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Dict, Any, List

from app.core.deps import get_db
from app.services.calendar.agent import CalendarAgent
from app.models.planner import Plan

router = APIRouter()

class IntentRequest(BaseModel):
    intent: str
    user_id: int = 1

@router.get("/agenda")
async def get_agenda(days: int = 7, user_id: int = 1, db: AsyncSession = Depends(get_db)):
    agent = CalendarAgent(db, user_id)
    return await agent.get_agenda(days)

@router.get("/briefing")
async def get_briefing(user_id: int = 1, db: AsyncSession = Depends(get_db)):
    agent = CalendarAgent(db, user_id)
    return await agent.get_daily_agenda_briefing()

@router.post("/free-time")
async def find_free_time(request: IntentRequest, db: AsyncSession = Depends(get_db)):
    agent = CalendarAgent(db, request.user_id)
    return await agent.find_free_time(request.intent)

@router.post("/schedule")
async def schedule_meeting(request: IntentRequest, db: AsyncSession = Depends(get_db)):
    agent = CalendarAgent(db, request.user_id)
    return await agent.schedule_meeting(request.intent)
