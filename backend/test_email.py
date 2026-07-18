import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from app.services.email.agent import EmailAgent
from app.services.tools.plugins.email_tools import MOCK_EMAILS

class MockSession:
    async def execute(self, *args, **kwargs):
        class MockResult:
            def scalar_one_or_none(self):
                from app.models.tool import ToolPermission
                p = ToolPermission()
                p.is_granted = True
                return p
        return MockResult()

async def test_email_agent():
    db = MockSession()
    agent = EmailAgent(db, user_id=1)
    
    print("1. Testing Inbox Fetch...")
    inbox = await agent.get_inbox()
    print(f"Retrieved {len(inbox)} emails.")
    
    print("\n2. Testing Inbox Summary...")
    res = await agent.summarize_inbox()
    print("Summary:", res.get("summary", res.get("message", "Failed")))
    
    print("\n3. Testing Phishing Detection...")
    res = await agent.detect_phishing(MOCK_EMAILS[0].body)
    print("Phishing Analysis:", res.get("analysis", res.get("message", "Failed")))
    
    print("\n4. Testing Action Item Extraction...")
    res = await agent.extract_action_items(MOCK_EMAILS[1].body)
    print("Action Items:", res.get("action_items", res.get("message", "Failed")))

if __name__ == "__main__":
    asyncio.run(test_email_agent())
