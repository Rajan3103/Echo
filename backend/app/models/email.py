from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
import uuid

class EmailMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    subject: str
    sender: str
    recipient: str
    body: str
    date: datetime = Field(default_factory=datetime.utcnow)
    is_read: bool = False
    labels: List[str] = Field(default_factory=list)
    has_attachments: bool = False

class EmailDraft(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    subject: str
    recipient: str
    body: str
    scheduled_time: Optional[datetime] = None
