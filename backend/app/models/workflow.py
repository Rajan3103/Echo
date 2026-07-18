from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import uuid

class NodeData(BaseModel):
    label: str
    type: str  # e.g., 'llm', 'email', 'condition'
    config: Dict[str, Any] = Field(default_factory=dict)

class Node(BaseModel):
    id: str
    type: str
    position: Dict[str, float]
    data: NodeData

class Edge(BaseModel):
    id: str
    source: str
    target: str
    sourceHandle: Optional[str] = None
    targetHandle: Optional[str] = None

class Workflow(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str = ""
    nodes: List[Node] = Field(default_factory=list)
    edges: List[Edge] = Field(default_factory=list)
    
class WorkflowExecutionResult(BaseModel):
    workflow_id: str
    status: str
    logs: List[str]
    final_output: Dict[str, Any]
