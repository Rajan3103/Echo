from typing import Type
from pydantic import BaseModel, Field

from app.services.tools.base import BaseTool, IntegrationNotSetUp, RiskLevel

# The API has no per-user sign-in for calendars yet, so nothing here may touch a real one.
# Google Calendar is available in the desktop agent, see desktop_agent/INTEGRATIONS.md.
NOT_SET_UP = "The calendar isn't set up in the backend. Use the desktop agent for Google Calendar."

class ListEventsParams(BaseModel):
    days: int = Field(default=7, description="Number of days to fetch events for")

class ListEventsTool(BaseTool):
    name = "list_events"
    description = "Fetches calendar events for a given time range."
    parameters: Type[BaseModel] = ListEventsParams
    risk_level = RiskLevel.LOW
    category = "calendar"

    async def execute(self, days: int = 7, **kwargs) -> str:
        raise IntegrationNotSetUp(NOT_SET_UP)

class CreateEventParams(BaseModel):
    title: str = Field(..., description="Title of the event")
    start_time: str = Field(..., description="Start time in ISO format (e.g. 2026-07-20T14:00:00Z)")
    end_time: str = Field(..., description="End time in ISO format (e.g. 2026-07-20T15:00:00Z)")
    description: str = Field(default="", description="Event description")

class CreateEventTool(BaseTool):
    name = "create_event"
    description = "Schedules a new calendar event."
    parameters: Type[BaseModel] = CreateEventParams
    risk_level = RiskLevel.MEDIUM
    category = "calendar"

    async def execute(self, title: str, start_time: str, end_time: str, description: str = "", **kwargs) -> str:
        raise IntegrationNotSetUp(NOT_SET_UP)

class UpdateDeleteEventParams(BaseModel):
    event_id: str = Field(..., description="The ID of the event")
    action: str = Field(..., description="'delete' or 'update'")
    new_title: str = Field(default="", description="New title if action is 'update'")

class UpdateDeleteEventTool(BaseTool):
    name = "update_delete_event"
    description = "Modifies or removes an existing calendar event."
    parameters: Type[BaseModel] = UpdateDeleteEventParams
    risk_level = RiskLevel.HIGH
    category = "calendar"

    async def execute(self, event_id: str, action: str, new_title: str = "", **kwargs) -> str:
        raise IntegrationNotSetUp(NOT_SET_UP)
