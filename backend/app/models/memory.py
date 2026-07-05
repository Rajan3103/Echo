from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, Integer, Float, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from app.db.base import Base

class Memory(Base):
    __tablename__ = "memories"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    # Store the actual memory content
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Type: 'short_term', 'long_term', 'semantic', 'episodic', 'procedural'
    memory_type: Mapped[str] = mapped_column(String(50), nullable=False)
    
    # Category: 'projects', 'preferences', 'people', 'tasks', 'goals', 'documents'
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    
    # Usage metrics for fading/consolidation algorithms
    relevance_score: Mapped[float] = mapped_column(Float, default=1.0)
    access_count: Mapped[int] = mapped_column(Integer, default=0)
    last_accessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User")
