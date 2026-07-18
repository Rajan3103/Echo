import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from app.services.vscode.agent import VSCodeAgent

class MockSession:
    async def execute(self, *args, **kwargs):
        class MockResult:
            def scalar_one_or_none(self):
                from app.models.tool import ToolPermission
                p = ToolPermission()
                p.is_granted = True
                return p
        return MockResult()

async def test_vscode_agent():
    db = MockSession()
    agent = VSCodeAgent(db, user_id=1)
    
    # We use a dummy file for testing without launching VS Code UI
    dummy_code = "def say_hello():\nprint('hello')\n    return True"
    
    print("\n1. Testing Error Detection...")
    res = await agent.detect_errors("dummy.py", content=dummy_code)
    print("Analysis:", res.get("analysis", res.get("message", "Failed")))
    
    print("\n2. Testing Code Suggestion...")
    res = await agent.suggest_edits("dummy.py", intent="Fix indentation and add type hints.", content=dummy_code)
    print("Suggested Code:\n", res.get("suggested_code", res.get("message", "Failed")))

if __name__ == "__main__":
    asyncio.run(test_vscode_agent())
