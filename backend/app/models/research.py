from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid

class Citation(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source: str = Field(..., description="The URL or title of the source (e.g. arXiv ID, URL, book name)")
    author: Optional[str] = Field(None, description="Author or organization")
    title: Optional[str] = Field(None, description="Title of the article or paper")
    snippet: str = Field(..., description="The specific quote or fact extracted from the source")
    date_accessed: datetime = Field(default_factory=datetime.utcnow)

class ResearchReport(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    topic: str = Field(..., description="The main topic of research")
    content: str = Field(..., description="The synthesized markdown report")
    citations: List[Citation] = Field(default_factory=list)
    knowledge_graph: Optional[Dict[str, Any]] = Field(None, description="A serialized networkx graph representation")
    created_at: datetime = Field(default_factory=datetime.utcnow)
