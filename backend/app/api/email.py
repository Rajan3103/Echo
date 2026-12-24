from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Dict, Any, List

from app.core.deps import get_db
from app.services.email.agent import EmailAgent

router = APIRouter()

class EmailActionRequest(BaseModel):
    user_id: int = 1

class PhishingRequest(BaseModel):
    email_body: str
    user_id: int = 1

class ReplyRequest(BaseModel):
    email_body: str
    intent: str
    user_id: int = 1

@router.get("/inbox")
async def get_inbox(user_id: int = 1, db: AsyncSession = Depends(get_db)):
    agent = EmailAgent(db, user_id)
    return await agent.get_inbox()

@router.post("/summarize")
async def summarize_inbox(request: EmailActionRequest, db: AsyncSession = Depends(get_db)):
    agent = EmailAgent(db, request.user_id)
    return await agent.summarize_inbox()

@router.post("/phishing")
async def detect_phishing(request: PhishingRequest, db: AsyncSession = Depends(get_db)):
    agent = EmailAgent(db, request.user_id)
    return await agent.detect_phishing(request.email_body)

@router.post("/reply")
async def generate_reply(request: ReplyRequest, db: AsyncSession = Depends(get_db)):
    agent = EmailAgent(db, request.user_id)
    return await agent.generate_reply(request.email_body, request.intent)

@router.post("/action-items")
async def extract_actions(request: PhishingRequest, db: AsyncSession = Depends(get_db)):
    agent = EmailAgent(db, request.user_id)
    return await agent.extract_action_items(request.email_body)
