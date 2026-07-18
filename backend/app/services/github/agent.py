import logging
import json
from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.tools.plugins.github_tools import GitHubRepoTool, GitHubIssueTool, GitHubPRTool
from app.core.config import settings

try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

logger = logging.getLogger(__name__)

class GitHubAgent:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model = "gemini-2.5-pro"
        else:
            self.client = None

    async def get_repo_data(self, repo_name: str) -> Dict[str, Any]:
        """Retrieves raw repo data."""
        tool = GitHubRepoTool()
        res = await tool.execute(repo_name=repo_name)
        try:
            return json.loads(res)
        except:
            return {}

    async def review_pull_request(self, repo_name: str, pr_number: int) -> Dict[str, Any]:
        """Uses LLM to review a PR."""
        repo_data_str = await GitHubRepoTool().execute(repo_name=repo_name)
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"You are a Senior Staff Software Engineer reviewing PR #{pr_number} for {repo_name}.\n\nRepo Context:\n{repo_data_str}\n\nPlease write a thorough code review comment, pointing out any potential bugs, architectural concerns, or LGTM."
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            
            # Post it back via the tool
            await GitHubPRTool().execute(repo_name=repo_name, pr_number=pr_number, comment_body=response.text)
            
            return {"status": "success", "review": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def generate_release_notes(self, repo_name: str) -> Dict[str, Any]:
        """Generates release notes based on recent PRs and issues."""
        repo_data_str = await GitHubRepoTool().execute(repo_name=repo_name)
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Generate a clean, markdown-formatted 'Release Notes' document based on the following recent activity for {repo_name}. Group by Features, Bug Fixes, and Chores.\n\nData:\n{repo_data_str}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "notes": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def analyze_repository(self, repo_name: str) -> Dict[str, Any]:
        """Analyzes repo health."""
        repo_data_str = await GitHubRepoTool().execute(repo_name=repo_name)
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Act as a DevOps Lead. Analyze this repository metadata and give me a brief health report. Are there too many open issues? Is velocity good?\n\nData:\n{repo_data_str}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "analysis": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}
