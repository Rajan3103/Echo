from pydantic import BaseModel, Field
from ..base import BaseTool, IntegrationNotSetUp, RiskLevel

# GitHubTool is still a mock. Spotify is available in the desktop agent (desktop_agent/INTEGRATIONS.md).

class SpotifyArgs(BaseModel):
    action: str = Field(..., description="Action to perform: 'play', 'pause', 'next', 'search'")
    query: str = Field(None, description="Optional search query if action is 'search'.")

class SpotifyTool(BaseTool):
    name = "spotify"
    description = "Controls the user's Spotify playback."
    parameters = SpotifyArgs
    risk_level = RiskLevel.MEDIUM

    async def execute(self, action: str, query: str = None) -> str:
        raise IntegrationNotSetUp("Spotify isn't set up in the backend. Use the desktop agent to control Spotify.")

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
