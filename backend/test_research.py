import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.services.research.agent import ResearchAgent

class MockSession:
    async def execute(self, *args, **kwargs):
        class MockResult:
            def scalar_one_or_none(self):
                from app.models.tool import ToolPermission
                p = ToolPermission()
                p.is_granted = True
                return p
        return MockResult()

async def test_research_agent():
    db = MockSession()
    agent = ResearchAgent(db, user_id=1)
    
    print("1. Testing Fact Check...")
    # LLM is not available, so this should fail gracefully
    res = await agent.fact_check("The earth is flat")
    print("Fact Check Result:", res)
    
    print("\n2. Testing Knowledge Graph Generation...")
    res = await agent.generate_knowledge_graph("Albert Einstein was a physicist who developed the theory of relativity.")
    print("Graph Result:", res)
    
    print("\n3. Testing Report Generation...")
    res = await agent.generate_report("Relativity", "Albert Einstein was a physicist who developed the theory of relativity.")
    print("Report Topic:", res.topic)
    print("Report Content:", res.content)

if __name__ == "__main__":
    asyncio.run(test_research_agent())
