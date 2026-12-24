from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Dict, Any, Optional

from app.core.deps import get_db
from app.services.vscode.agent import VSCodeAgent

router = APIRouter()

class SetupRequest(BaseModel):
    project_path: str
    project_type: str
    user_id: int = 1

class AnalyzeRequest(BaseModel):
    file_path: str
    content: Optional[str] = None
    user_id: int = 1

class EditRequest(BaseModel):
    file_path: str
    intent: str
    content: Optional[str] = None
    user_id: int = 1

@router.post("/setup")
async def setup_env(request: SetupRequest, db: AsyncSession = Depends(get_db)):
    agent = VSCodeAgent(db, request.user_id)
    return await agent.setup_environment(request.project_path, request.project_type)

@router.post("/error/detect")
async def detect_errors(request: AnalyzeRequest, db: AsyncSession = Depends(get_db)):
    agent = VSCodeAgent(db, request.user_id)
    return await agent.detect_errors(request.file_path, request.content)

@router.post("/file/edit")
async def suggest_edit(request: EditRequest, db: AsyncSession = Depends(get_db)):
    agent = VSCodeAgent(db, request.user_id)
    return await agent.suggest_edits(request.file_path, request.intent, request.content)
