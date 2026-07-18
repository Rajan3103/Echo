import json
import logging
from typing import Dict, Any, Type, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime

from app.services.tools.base import BaseTool, RiskLevel
from app.models.github import GitHubIssue, GitHubPR, GitHubRepo

logger = logging.getLogger(__name__)

# Mock Data for testing
MOCK_REPO = GitHubRepo(
    name="echo-ai",
    description="Autonomous Agent Framework",
    stars=150,
    forks=20,
    open_issues_count=5
)

MOCK_ISSUES = [
    GitHubIssue(
        number=1,
        title="Add GitHub Integration",
        state="open",
        body="We need to build a GitHub agent.",
        labels=["enhancement"],
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    ),
    GitHubIssue(
        number=2,
        title="Fix memory leak in planner",
        state="open",
        body="Planner is consuming too much RAM over time.",
        labels=["bug"],
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
]

MOCK_PRS = [
    GitHubPR(
        number=10,
        title="feat: implement github agent",
        state="open",
        body="This PR adds the GitHub agent tools and frontend.",
        diff_url="https://github.com/mock/echo-ai/pull/10.diff",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        additions=450,
        deletions=20
    )
]

# Note: In a real implementation, we would use `github.Github(token)` here.
# For now, we simulate the logic.

class ListGitHubRepoParams(BaseModel):
    repo_name: str = Field(..., description="Repository name in owner/repo format")
    use_mock: bool = Field(default=True)

class GitHubRepoTool(BaseTool):
    name = "github_get_repo"
    description = "Fetches repository metadata, issues, and PRs."
    parameters: Type[BaseModel] = ListGitHubRepoParams
    risk_level = RiskLevel.LOW
    category = "github"

    async def execute(self, repo_name: str, use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            repo_data = MOCK_REPO.model_dump()
            issues_data = [i.model_dump() for i in MOCK_ISSUES]
            prs_data = [p.model_dump() for p in MOCK_PRS]
            
            # Serialize datetimes to string
            for i in issues_data:
                i['created_at'] = i['created_at'].isoformat()
                i['updated_at'] = i['updated_at'].isoformat()
            for p in prs_data:
                p['created_at'] = p['created_at'].isoformat()
                p['updated_at'] = p['updated_at'].isoformat()
                
            return json.dumps({
                "repo": repo_data,
                "issues": issues_data,
                "prs": prs_data
            }, indent=2)
            
        return "Real GitHub API not configured. Set use_mock=True."

class GitHubIssueParams(BaseModel):
    repo_name: str = Field(..., description="Repository name")
    action: str = Field(..., description="'create', 'update', or 'close'")
    issue_number: Optional[int] = Field(None, description="Required for update/close")
    title: Optional[str] = Field(None)
    body: Optional[str] = Field(None)
    use_mock: bool = Field(default=True)

class GitHubIssueTool(BaseTool):
    name = "github_manage_issue"
    description = "Creates, updates, or closes a GitHub issue."
    parameters: Type[BaseModel] = GitHubIssueParams
    risk_level = RiskLevel.MEDIUM
    category = "github"

    async def execute(self, repo_name: str, action: str, issue_number: int = None, title: str = None, body: str = None, use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            if action == "create":
                new_id = max([i.number for i in MOCK_ISSUES] + [0]) + 1
                MOCK_ISSUES.append(GitHubIssue(
                    number=new_id, title=title or "New Issue", state="open", body=body, created_at=datetime.utcnow(), updated_at=datetime.utcnow()
                ))
                return f"MOCK SUCCESS: Created issue #{new_id}"
            elif action == "close" and issue_number:
                for i in MOCK_ISSUES:
                    if i.number == issue_number:
                        i.state = "closed"
                        return f"MOCK SUCCESS: Closed issue #{issue_number}"
            return "Issue not found or invalid action."
            
        return "Real GitHub API not configured. Set use_mock=True."

class GitHubPRReviewParams(BaseModel):
    repo_name: str = Field(..., description="Repository name")
    pr_number: int = Field(..., description="PR number to review")
    comment_body: str = Field(..., description="The review comment to post")
    use_mock: bool = Field(default=True)

class GitHubPRTool(BaseTool):
    name = "github_review_pr"
    description = "Posts a review comment on a Pull Request."
    parameters: Type[BaseModel] = GitHubPRReviewParams
    risk_level = RiskLevel.MEDIUM
    category = "github"

    async def execute(self, repo_name: str, pr_number: int, comment_body: str, use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            for p in MOCK_PRS:
                if p.number == pr_number:
                    return f"MOCK SUCCESS: Posted review on PR #{pr_number}:\n{comment_body}"
            return "PR not found."
            
        return "Real GitHub API not configured. Set use_mock=True."
