import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.services.coding.agent import CodingAgent

class MockSession:
    async def execute(self, *args, **kwargs):
        class MockResult:
            def scalar_one_or_none(self):
                from app.models.tool import ToolPermission
                p = ToolPermission()
                p.is_granted = True
                return p
        return MockResult()

async def test_coding_agent():
    db = MockSession()
    agent = CodingAgent(db, user_id=1)
    
    test_file = "test_script.py"
    with open(test_file, "w") as f:
        f.write("def calculate_fibonacci(n):\n    if n <= 0: return 0\n    elif n == 1: return 1\n    else: return calculate_fibonacci(n-1) + calculate_fibonacci(n-2)\n\nprint(calculate_fibonacci(10))\n")
    
    print("1. Testing Code Review...")
    res = await agent.review_code(test_file)
    print("Code Review:", res.get("review", res.get("message", "Failed")))
    
    print("\n2. Testing Test Generation...")
    res = await agent.generate_tests(test_file)
    print("Tests Code:", res.get("tests_code", res.get("message", "Failed")))
    
    print("\n3. Testing Repository Analysis...")
    # Just analyze the backend directory root briefly
    res = await agent.analyze_repository(os.getcwd())
    print("Analysis:", res.get("analysis", res.get("message", "Failed")))
    
    # Clean up
    if os.path.exists(test_file):
        os.remove(test_file)

if __name__ == "__main__":
    asyncio.run(test_coding_agent())
