import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from app.services.email.agent import EmailAgent
from app.services.tools.base import IntegrationNotSetUp

# Invented texts for the analysis functions, which don't need a mailbox
PHISHING = "Dear Customer, click http://paypa1-update.com/login immediately or your account will be suspended in 24 hours."
NOTES = "Action items: 1) John to finalize budget by Friday. 2) Please review the marketing copy by tomorrow."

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
    
    print("1. Testing Inbox Fetch and Summary...")
    try:
        inbox = await agent.get_inbox()
        print(f"Retrieved {len(inbox)} emails.")
        res = await agent.summarize_inbox()
        print("Summary:", res.get("summary", res.get("message", "Failed")))
    except IntegrationNotSetUp as e:
        print(e)
    
    print("\n2. Testing Phishing Detection...")
    res = await agent.detect_phishing(PHISHING)
    print("Phishing Analysis:", res.get("analysis", res.get("message", "Failed")))
    
    print("\n3. Testing Action Item Extraction...")
    res = await agent.extract_action_items(NOTES)
    print("Action Items:", res.get("action_items", res.get("message", "Failed")))

if __name__ == "__main__":
    asyncio.run(test_email_agent())
