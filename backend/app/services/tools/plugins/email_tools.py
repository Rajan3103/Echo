from typing import Type
from pydantic import BaseModel, Field

from app.services.tools.base import BaseTool, IntegrationNotSetUp, RiskLevel

# The API has no per-user sign-in for mailboxes yet, so nothing here may touch a real one.
# Gmail is available in the desktop agent, see desktop_agent/INTEGRATIONS.md.
NOT_SET_UP = "Email isn't set up in the backend. Use the desktop agent to read and send Gmail."

class ReadEmailParams(BaseModel):
    limit: int = Field(default=10, description="Max number of emails to retrieve")
    unread_only: bool = Field(default=False, description="Only fetch unread emails")

class ReadEmailTool(BaseTool):
    name = "read_email"
    description = "Reads the inbox."
    parameters: Type[BaseModel] = ReadEmailParams
    risk_level = RiskLevel.LOW
    category = "email"

    async def execute(self, limit: int = 10, unread_only: bool = False, **kwargs) -> str:
        raise IntegrationNotSetUp(NOT_SET_UP)

class SendEmailParams(BaseModel):
    recipient: str = Field(..., description="Email address to send to")
    subject: str = Field(..., description="Email subject")
    body: str = Field(..., description="Email body content")

class SendEmailTool(BaseTool):
    name = "send_email"
    description = "Sends an email."
    parameters: Type[BaseModel] = SendEmailParams
    risk_level = RiskLevel.HIGH  # always needs approval
    category = "email"

    async def execute(self, recipient: str, subject: str, body: str, **kwargs) -> str:
        raise IntegrationNotSetUp(NOT_SET_UP)

class OrganizeEmailParams(BaseModel):
    email_id: str = Field(..., description="The ID of the email to organize")
    action: str = Field(..., description="Action to perform: 'archive', 'delete', 'mark_read', 'label'")
    label_name: str = Field(default="", description="Label name if action is 'label'")

class OrganizeEmailTool(BaseTool):
    name = "organize_email"
    description = "Archives, deletes, or labels an email."
    parameters: Type[BaseModel] = OrganizeEmailParams
    risk_level = RiskLevel.MEDIUM
    category = "email"

    async def execute(self, email_id: str, action: str, label_name: str = "", **kwargs) -> str:
        raise IntegrationNotSetUp(NOT_SET_UP)
