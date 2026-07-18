import logging
import json
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.planner.agent import PlannerAgent
from app.services.tools.plugins.email_tools import ReadEmailTool, SendEmailTool, OrganizeEmailTool, MOCK_EMAILS
from app.models.planner import Plan
from app.core.config import settings

try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

logger = logging.getLogger(__name__)

class EmailAgent:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self.planner = PlannerAgent(db, user_id)
        
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model = "gemini-2.5-flash"
        else:
            self.client = None

    async def get_inbox(self) -> List[Dict[str, Any]]:
        """Retrieves raw emails (using mock for now)."""
        tool = ReadEmailTool()
        res = await tool.execute(limit=20)
        try:
            return json.loads(res)
        except:
            return []

    async def summarize_inbox(self) -> Dict[str, Any]:
        """Summarizes recent unread emails."""
        inbox_str = await ReadEmailTool().execute(unread_only=True)
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Please provide a concise TL;DR summary of my unread inbox:\n\n{inbox_str}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "summary": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def detect_phishing(self, email_body: str) -> Dict[str, Any]:
        """Analyzes an email for phishing signs."""
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Analyze the following email for phishing. Look for urgency, suspicious links, and generic greetings. Return a JSON object with 'is_phishing' (boolean), 'confidence' (0-100), and 'reason' (string).\n\nEmail:\n{email_body}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            
            content = response.text
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].strip()
                
            return {"status": "success", "analysis": json.loads(content)}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def generate_reply(self, email_body: str, intent: str) -> Dict[str, Any]:
        """Generates a drafted reply based on an intent."""
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Write a professional email reply based on this intent: '{intent}'.\n\nOriginal Email:\n{email_body}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "draft": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def extract_action_items(self, email_body: str) -> Dict[str, Any]:
        """Extracts follow-up reminders."""
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Extract a bulleted list of action items or follow-ups required from this email:\n\n{email_body}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "action_items": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}
