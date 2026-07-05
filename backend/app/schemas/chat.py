from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime

class MessageBase(BaseModel):
    role: str
    content: str

class MessageCreate(MessageBase):
    pass

class MessageResponse(MessageBase):
    id: int
    conversation_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class ConversationBase(BaseModel):
    title: Optional[str] = "New Chat"
    model_name: Optional[str] = "gpt-4"
    system_prompt: Optional[str] = None
    folder_id: Optional[int] = None
    is_pinned: Optional[bool] = False

class ConversationCreate(ConversationBase):
    pass

class ConversationResponse(ConversationBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse] = []

    class Config:
        from_attributes = True

class ChatStreamRequest(BaseModel):
    conversation_id: int
    message: str
    provider: str = "openai" # 'openai', 'google', 'ollama'
    model: str = "gpt-4"
