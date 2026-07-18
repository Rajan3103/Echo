from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import uuid
from datetime import datetime

class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    REQUIRES_APPROVAL = "requires_approval"

class Subtask(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str = Field(..., description="A clear, actionable description of the subtask")
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    result: Optional[str] = Field(default=None, description="The output or result of executing this task")
    error: Optional[str] = Field(default=None, description="Any error encountered during execution")
    retries: int = Field(default=0, description="Number of times this task has been retried")
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list, description="History of tool calls made for this task")

class Plan(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    goal: str = Field(..., description="The high-level goal this plan aims to achieve")
    subtasks: List[Subtask] = Field(default_factory=list)
    current_step_index: int = Field(default=0)
    status: TaskStatus = Field(default=TaskStatus.IN_PROGRESS)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    def get_current_subtask(self) -> Optional[Subtask]:
        if self.current_step_index < len(self.subtasks):
            return self.subtasks[self.current_step_index]
        return None
        
    def mark_completed(self):
        self.status = TaskStatus.COMPLETED
        self.updated_at = datetime.utcnow()
        
    def mark_failed(self):
        self.status = TaskStatus.FAILED
        self.updated_at = datetime.utcnow()
