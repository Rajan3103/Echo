import json
import logging
from typing import Dict, Any, Type, List
from pydantic import BaseModel, Field
from datetime import datetime, timedelta

from app.services.tools.base import BaseTool, RiskLevel
from app.models.calendar import CalendarEvent

logger = logging.getLogger(__name__)

# Mock Data for testing
MOCK_EVENTS = [
    CalendarEvent(
        id="mock_event_1",
        title="Weekly Sync: Alpha Team",
        description="Discuss progress on the Alpha project.",
        start_time=datetime.utcnow() + timedelta(hours=1),
        end_time=datetime.utcnow() + timedelta(hours=2),
        location="Google Meet",
        attendees=["sarah@company.com", "alex@company.com"],
        color="purple"
    ),
    CalendarEvent(
        id="mock_event_2",
        title="Dentist Appointment",
        description="Regular checkup.",
        start_time=datetime.utcnow() + timedelta(hours=4),
        end_time=datetime.utcnow() + timedelta(hours=5),
        location="Downtown Dental",
        attendees=[],
        color="blue"
    ),
    CalendarEvent(
        id="mock_event_3",
        title="1:1 with Bob",
        description="Monthly check-in.",
        start_time=datetime.utcnow() + timedelta(days=1, hours=2),
        end_time=datetime.utcnow() + timedelta(days=1, hours=3),
        location="Zoom",
        attendees=["bob@company.com"],
        color="green"
    )
]

class ListEventsParams(BaseModel):
    days: int = Field(default=7, description="Number of days to fetch events for")
    use_mock: bool = Field(default=True, description="Use mock data if no calendar credentials exist")

class ListEventsTool(BaseTool):
    name = "list_events"
    description = "Fetches calendar events for a given time range."
    parameters: Type[BaseModel] = ListEventsParams
    risk_level = RiskLevel.LOW
    category = "calendar"

    async def execute(self, days: int = 7, use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            end_limit = datetime.utcnow() + timedelta(days=days)
            events = [e for e in MOCK_EVENTS if e.start_time <= end_limit]
            
            result = []
            for e in events:
                result.append({
                    "id": e.id,
                    "title": e.title,
                    "start_time": e.start_time.isoformat(),
                    "end_time": e.end_time.isoformat(),
                    "location": e.location
                })
            return json.dumps(result, indent=2)
            
        return "Real Calendar APIs not configured. Set use_mock=True."

class CreateEventParams(BaseModel):
    title: str = Field(..., description="Title of the event")
    start_time: str = Field(..., description="Start time in ISO format (e.g. 2026-07-20T14:00:00Z)")
    end_time: str = Field(..., description="End time in ISO format (e.g. 2026-07-20T15:00:00Z)")
    description: str = Field(default="", description="Event description")
    use_mock: bool = Field(default=True)

class CreateEventTool(BaseTool):
    name = "create_event"
    description = "Schedules a new calendar event."
    parameters: Type[BaseModel] = CreateEventParams
    risk_level = RiskLevel.MEDIUM
    category = "calendar"

    async def execute(self, title: str, start_time: str, end_time: str, description: str = "", use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            try:
                start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
                end = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
                new_event = CalendarEvent(
                    title=title,
                    description=description,
                    start_time=start,
                    end_time=end,
                    color="red"
                )
                MOCK_EVENTS.append(new_event)
                return f"MOCK SUCCESS: Created event '{title}' at {start_time}"
            except Exception as e:
                return f"Error parsing dates: {e}"
            
        return "Real Calendar APIs not configured. Set use_mock=True."

class UpdateDeleteEventParams(BaseModel):
    event_id: str = Field(..., description="The ID of the event")
    action: str = Field(..., description="'delete' or 'update'")
    new_title: str = Field(default="", description="New title if action is 'update'")
    use_mock: bool = Field(default=True)

class UpdateDeleteEventTool(BaseTool):
    name = "update_delete_event"
    description = "Modifies or removes an existing calendar event."
    parameters: Type[BaseModel] = UpdateDeleteEventParams
    risk_level = RiskLevel.HIGH
    category = "calendar"

    async def execute(self, event_id: str, action: str, new_title: str = "", use_mock: bool = True, **kwargs) -> str:
        if use_mock:
            global MOCK_EVENTS
            for i, e in enumerate(MOCK_EVENTS):
                if e.id == event_id:
                    if action == "delete":
                        MOCK_EVENTS.pop(i)
                        return f"MOCK SUCCESS: Deleted event {event_id}"
                    elif action == "update" and new_title:
                        e.title = new_title
                        return f"MOCK SUCCESS: Updated event {event_id} title to '{new_title}'"
            return "Event not found."
            
        return "Real Calendar APIs not configured. Set use_mock=True."
