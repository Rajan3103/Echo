from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

class MemoryBase(BaseModel):
    content: str
    memory_type: str # 'short_term', 'long_term', 'semantic', 'episodic', 'procedural'
    category: str # 'projects', 'preferences', 'people', 'tasks', 'goals', 'documents'

class MemoryCreate(MemoryBase):
    pass

class MemoryResponse(MemoryBase):
    id: int
    user_id: int
    relevance_score: float
    access_count: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class MemorySearchRequest(BaseModel):
    query: str
    limit: Optional[int] = 5
