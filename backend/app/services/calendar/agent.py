import logging
import json
from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from app.services.planner.agent import PlannerAgent
from app.services.tools.plugins.calendar_tools import ListEventsTool
from app.models.planner import Plan
from app.core.config import settings

try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

logger = logging.getLogger(__name__)

class CalendarAgent:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self.planner = PlannerAgent(db, user_id)
        
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model = "gemini-2.5-flash"
        else:
            self.client = None

    async def get_agenda(self, days: int = 7) -> List[Dict[str, Any]]:
        """Retrieves raw events. Raises IntegrationNotSetUp without a calendar."""
        return json.loads(await ListEventsTool().execute(days=days))

    async def get_daily_agenda_briefing(self) -> Dict[str, Any]:
        """Uses LLM to summarize today's events."""
        events_str = await ListEventsTool().execute(days=1)
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Here are my events for today: {events_str}\n\nPlease write a short, friendly morning briefing summarizing my schedule, highlighting any back-to-back meetings, and suggesting when I might have time for lunch or deep work."
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "briefing": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def find_free_time(self, intent: str) -> Dict[str, Any]:
        """Finds free time based on an intent like 'Find 30 mins tomorrow'."""
        events_str = await ListEventsTool().execute(days=7)
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Current Time: {datetime.utcnow().isoformat()}Z\nMy Schedule:\n{events_str}\n\nTask: {intent}\n\nBased on my schedule, suggest 3 available time slots that satisfy this request. Return only the time slots in a clear bulleted list."
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "suggestions": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def schedule_meeting(self, intent: str) -> Plan:
        """Kicks off the planner to schedule a meeting based on natural language."""
        await ListEventsTool().execute(days=1)  # no plan without a calendar
        goal = f"Current Time: {datetime.utcnow().isoformat()}Z. The user wants to: {intent}. Check the calendar using list_events, find an appropriate time, and then use create_event to schedule it."
        return await self.planner.generate_plan(goal)
