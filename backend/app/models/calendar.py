from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
import uuid

class CalendarEvent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = Field(..., description="Title of the event")
    description: Optional[str] = Field(None, description="Detailed description")
    start_time: datetime = Field(..., description="Start time in UTC")
    end_time: datetime = Field(..., description="End time in UTC")
    timezone: str = Field(default="UTC", description="Timezone of the event")
    location: Optional[str] = Field(None, description="Physical location or meeting link")
    attendees: List[str] = Field(default_factory=list, description="List of attendee emails")
    is_recurring: bool = Field(default=False, description="Is this a recurring event")
    color: str = Field(default="blue", description="Color code for UI")
