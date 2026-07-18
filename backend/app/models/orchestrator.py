from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum
import uuid

class TaskState(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    WAITING_APPROVAL = "WAITING_APPROVAL"

class OrchestratorTask(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str
    target_agent: str
    dependencies: List[str] = Field(default_factory=list) # IDs of tasks that must complete first
    state: TaskState = TaskState.PENDING
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    priority: int = 0
    retries: int = 0
    max_retries: int = 3
    requires_approval: bool = False

class DAG(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    original_request: str
    tasks: Dict[str, OrchestratorTask]
    status: TaskState = TaskState.PENDING
    
    def get_executable_tasks(self) -> List[OrchestratorTask]:
        """Returns tasks that are PENDING and whose dependencies are COMPLETED."""
        executable = []
        for task in self.tasks.values():
            if task.state == TaskState.PENDING:
                can_run = True
                for dep_id in task.dependencies:
                    if dep_id in self.tasks and self.tasks[dep_id].state != TaskState.COMPLETED:
                        can_run = False
                        break
                if can_run:
                    executable.append(task)
        return executable
