from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Dict, Any, List

from app.core.deps import get_db
from app.services.github.agent import GitHubAgent

router = APIRouter()

class RepoRequest(BaseModel):
    repo_name: str
    user_id: int = 1

class PRReviewRequest(BaseModel):
    repo_name: str
    pr_number: int
    user_id: int = 1

@router.get("/repo/{owner}/{repo}")
async def get_repo(owner: str, repo: str, user_id: int = 1, db: AsyncSession = Depends(get_db)):
    agent = GitHubAgent(db, user_id)
    return await agent.get_repo_data(f"{owner}/{repo}")

@router.post("/pr/review")
async def review_pr(request: PRReviewRequest, db: AsyncSession = Depends(get_db)):
    agent = GitHubAgent(db, request.user_id)
    return await agent.review_pull_request(request.repo_name, request.pr_number)

@router.post("/release-notes")
async def generate_release_notes(request: RepoRequest, db: AsyncSession = Depends(get_db)):
    agent = GitHubAgent(db, request.user_id)
    return await agent.generate_release_notes(request.repo_name)

@router.post("/analyze")
async def analyze_repo(request: RepoRequest, db: AsyncSession = Depends(get_db)):
    agent = GitHubAgent(db, request.user_id)
    return await agent.analyze_repository(request.repo_name)
