import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from app.services.calendar.agent import CalendarAgent
from app.services.tools.base import IntegrationNotSetUp

class MockSession:
    async def execute(self, *args, **kwargs):
        class MockResult:
            def scalar_one_or_none(self):
                from app.models.tool import ToolPermission
                p = ToolPermission()
                p.is_granted = True
                return p
        return MockResult()

async def test_calendar_agent():
    db = MockSession()
    agent = CalendarAgent(db, user_id=1)
    
    print("1. Testing Agenda Fetch...")
    agenda = await agent.get_agenda(days=7)
    print(f"Retrieved {len(agenda)} events.")
    
    print("\n2. Testing Daily Briefing...")
    res = await agent.get_daily_agenda_briefing()
    print("Briefing:", res.get("briefing", res.get("message", "Failed")))
    
    print("\n3. Testing Free Time Finder...")
    res = await agent.find_free_time("Find me 30 mins to meet with Sarah tomorrow")
    print("Suggestions:", res.get("suggestions", res.get("message", "Failed")))

if __name__ == "__main__":
    try:
        asyncio.run(test_calendar_agent())
    except IntegrationNotSetUp as e:
        print(e)
