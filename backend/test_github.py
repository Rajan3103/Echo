import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from app.services.github.agent import GitHubAgent

class MockSession:
    async def execute(self, *args, **kwargs):
        class MockResult:
            def scalar_one_or_none(self):
                from app.models.tool import ToolPermission
                p = ToolPermission()
                p.is_granted = True
                return p
        return MockResult()

async def test_github_agent():
    db = MockSession()
    agent = GitHubAgent(db, user_id=1)
    
    print("1. Testing Repo Fetch...")
    repo_data = await agent.get_repo_data("mock/echo-ai")
    print(f"Retrieved Repo: {repo_data.get('repo', {}).get('name')}")
    print(f"Issues: {len(repo_data.get('issues', []))}")
    print(f"PRs: {len(repo_data.get('prs', []))}")
    
    print("\n2. Testing PR Review...")
    res = await agent.review_pull_request("mock/echo-ai", 10)
    print("Review:", res.get("review", res.get("message", "Failed")))
    
    print("\n3. Testing Release Notes Generator...")
    res = await agent.generate_release_notes("mock/echo-ai")
    print("Notes:", res.get("notes", res.get("message", "Failed")))

    print("\n4. Testing Repo Analyzer...")
    res = await agent.analyze_repository("mock/echo-ai")
    print("Analysis:", res.get("analysis", res.get("message", "Failed")))

if __name__ == "__main__":
    asyncio.run(test_github_agent())
