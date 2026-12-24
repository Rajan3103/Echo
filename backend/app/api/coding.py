from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.core.deps import get_db
from app.services.coding.agent import CodingAgent
from app.models.planner import Plan

router = APIRouter()

class CodeRequirementRequest(BaseModel):
    requirement: str
    user_id: int = 1

class FilePathRequest(BaseModel):
    file_path: str
    user_id: int = 1

class DebugErrorRequest(BaseModel):
    file_path: str
    error_trace: str
    user_id: int = 1

@router.post("/write", response_model=Plan)
async def write_code(request: CodeRequirementRequest, db: AsyncSession = Depends(get_db)):
    agent = CodingAgent(db, request.user_id)
    return await agent.write_code(request.requirement)

@router.post("/analyze-repo")
async def analyze_repo(request: FilePathRequest, db: AsyncSession = Depends(get_db)):
    agent = CodingAgent(db, request.user_id)
    return await agent.analyze_repository(request.file_path)

@router.post("/review")
async def review_code(request: FilePathRequest, db: AsyncSession = Depends(get_db)):
    agent = CodingAgent(db, request.user_id)
    return await agent.review_code(request.file_path)

@router.post("/generate-tests")
async def generate_tests(request: FilePathRequest, db: AsyncSession = Depends(get_db)):
    agent = CodingAgent(db, request.user_id)
    return await agent.generate_tests(request.file_path)

@router.post("/debug")
async def debug_error(request: DebugErrorRequest, db: AsyncSession = Depends(get_db)):
    agent = CodingAgent(db, request.user_id)
    return await agent.debug_error(request.file_path, request.error_trace)
