import json
import logging
from typing import Dict, Any, Type, List
from pydantic import BaseModel, Field
from datetime import datetime, timedelta

from app.services.tools.base import BaseTool, RiskLevel
from app.models.email import EmailMessage

logger = logging.getLogger(__name__)

# Mock Data for testing
MOCK_EMAILS = [
    EmailMessage(
        subject="URGENT: Your account will be suspended",
        sender="security@paypa1-update.com",
        recipient="user@echo.ai",
        body="Dear Customer, we detected unusual activity. Please click this link http://paypa1-update.com/login immediately to verify your identity or your account will be suspended in 24 hours.",
        date=datetime.utcnow() - timedelta(minutes=10),
        is_read=False,
    ),
    EmailMessage(
        subject="Meeting Notes: Q3 Planning",
        sender="sarah@company.com",
        recipient="user@echo.ai",
        body="Hi team, great meeting today. Action items: 1) John to finalize budget by Friday. 2) User, please review the marketing copy by tomorrow end of day. Thanks!",
        date=datetime.utcnow() - timedelta(hours=2),
        is_read=False,
    ),
    EmailMessage(
        subject="Project Update & Weekend Plans",
        sender="alex@company.com",
        recipient="user@echo.ai",
        body="Hey, I pushed the new frontend code. Looks good! Are we still on for hiking this weekend?",
        date=datetime.utcnow() - timedelta(days=1),
        is_read=True,
    )
]

class ReadEmailParams(BaseModel):
    limit: int = Field(default=10, description="Max number of emails to retrieve")
    unread_only: bool = Field(default=False, description="Only fetch unread emails")
    use_mock: bool = Field(default=True, description="Use mock data if no IMAP credentials exist")

class ReadEmailTool(BaseTool):
    name = "read_email"
    description = "Connects via IMAP to read the inbox. Can use mock data for testing."
    parameters: Type[BaseModel] = ReadEmailParams
    risk_level = RiskLevel.LOW
    category = "email"

    async def execute(self, limit: int = 10, unread_only: bool = False, use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            emails = MOCK_EMAILS
            if unread_only:
                emails = [e for e in emails if not e.is_read]
            
            # Serialize for LLM
            result = []
            for e in emails[:limit]:
                result.append({
                    "id": e.id,
                    "subject": e.subject,
                    "sender": e.sender,
                    "date": e.date.isoformat(),
                    "body": e.body[:500] # truncate for context length
                })
            return json.dumps(result, indent=2)
            
        return "Real IMAP not configured. Set use_mock=True."

class SendEmailParams(BaseModel):
    recipient: str = Field(..., description="Email address to send to")
    subject: str = Field(..., description="Email subject")
    body: str = Field(..., description="Email body content")
    use_mock: bool = Field(default=True, description="Use mock data if no SMTP credentials exist")

class SendEmailTool(BaseTool):
    name = "send_email"
    description = "Connects via SMTP to send an email."
    parameters: Type[BaseModel] = SendEmailParams
    risk_level = RiskLevel.MEDIUM
    category = "email"

    async def execute(self, recipient: str, subject: str, body: str, use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            return f"MOCK SUCCESS: Sent email to {recipient} with subject '{subject}'"
            
        return "Real SMTP not configured. Set use_mock=True."

class OrganizeEmailParams(BaseModel):
    email_id: str = Field(..., description="The ID of the email to organize")
    action: str = Field(..., description="Action to perform: 'archive', 'delete', 'mark_read', 'label'")
    label_name: str = Field(default="", description="Label name if action is 'label'")
    use_mock: bool = Field(default=True)

class OrganizeEmailTool(BaseTool):
    name = "organize_email"
    description = "Archives, deletes, or labels an email."
    parameters: Type[BaseModel] = OrganizeEmailParams
    risk_level = RiskLevel.MEDIUM
    category = "email"

    async def execute(self, email_id: str, action: str, label_name: str = "", use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            for e in MOCK_EMAILS:
                if e.id == email_id:
                    if action == "mark_read":
                        e.is_read = True
                    elif action == "label":
                        if label_name not in e.labels:
                            e.labels.append(label_name)
                    return f"MOCK SUCCESS: Performed {action} on email {email_id}"
            return "Email not found."
            
        return "Real IMAP not configured. Set use_mock=True."
