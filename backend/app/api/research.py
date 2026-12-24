from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Dict, Any

from app.core.deps import get_db
from app.services.research.agent import ResearchAgent
from app.models.planner import Plan
from app.models.research import ResearchReport

router = APIRouter()

class ResearchRequest(BaseModel):
    topic: str
    user_id: int = 1

class FactCheckRequest(BaseModel):
    claim: str
    user_id: int = 1

class ReportRequest(BaseModel):
    topic: str
    gathered_data: str
    user_id: int = 1

class GraphRequest(BaseModel):
    text: str
    user_id: int = 1

@router.post("/start", response_model=Plan)
async def start_research(request: ResearchRequest, db: AsyncSession = Depends(get_db)):
    agent = ResearchAgent(db, request.user_id)
    return await agent.conduct_research(request.topic)

@router.post("/fact-check")
async def fact_check(request: FactCheckRequest, db: AsyncSession = Depends(get_db)):
    agent = ResearchAgent(db, request.user_id)
    return await agent.fact_check(request.claim)

@router.post("/generate-report", response_model=ResearchReport)
async def generate_report(request: ReportRequest, db: AsyncSession = Depends(get_db)):
    agent = ResearchAgent(db, request.user_id)
    return await agent.generate_report(request.topic, request.gathered_data)

@router.post("/graph")
async def generate_graph(request: GraphRequest, db: AsyncSession = Depends(get_db)):
    agent = ResearchAgent(db, request.user_id)
    return await agent.generate_knowledge_graph(request.text)
