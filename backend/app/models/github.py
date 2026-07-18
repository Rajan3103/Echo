from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class GitHubIssue(BaseModel):
    number: int
    title: str
    state: str
    body: Optional[str] = None
    labels: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

class GitHubPR(BaseModel):
    number: int
    title: str
    state: str
    body: Optional[str] = None
    diff_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    additions: int = 0
    deletions: int = 0

class GitHubRepo(BaseModel):
    name: str
    description: Optional[str] = None
    stars: int = 0
    forks: int = 0
    open_issues_count: int = 0
