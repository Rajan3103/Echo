from pydantic import BaseModel, Field
from ..base import BaseTool, RiskLevel

# These are mocked out tools to demonstrate the architecture scales to external integrations.
# In a real scenario, these would require OAuth tokens from the database.

class SpotifyArgs(BaseModel):
    action: str = Field(..., description="Action to perform: 'play', 'pause', 'next', 'search'")
    query: str = Field(None, description="Optional search query if action is 'search'.")

class SpotifyTool(BaseTool):
    name = "spotify"
    description = "Controls the user's Spotify playback."
    parameters = SpotifyArgs
    risk_level = RiskLevel.MEDIUM

    async def execute(self, action: str, query: str = None) -> str:
        return f"[Mocked] Spotify: Executed action '{action}'. To enable, configure Spotify OAuth."

class GitHubArgs(BaseModel):
    action: str = Field(..., description="Action to perform: 'list_repos', 'create_issue'")
    repo_name: str = Field(None, description="Target repository.")

class GitHubTool(BaseTool):
    name = "github"
    description = "Interacts with GitHub."
    parameters = GitHubArgs
    risk_level = RiskLevel.MEDIUM

    async def execute(self, action: str, repo_name: str = None) -> str:
        return f"[Mocked] GitHub: Executed action '{action}'. To enable, configure GitHub OAuth."
