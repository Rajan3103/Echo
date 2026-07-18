import asyncio
import logging
from typing import Dict, Any, List
from app.models.workflow import Workflow, WorkflowExecutionResult

logger = logging.getLogger(__name__)

class WorkflowEngine:
    """Executes a directed graph of AI workflow nodes."""
    
    def __init__(self):
        self.logs = []
        
    def _log(self, msg: str):
        self.logs.append(msg)
        logger.info(msg)

    async def _execute_node(self, node_id: str, workflow: Workflow, state: Dict[str, Any]) -> Any:
        """Recursively executes a node and passes its output to the next."""
        # Find the node
        node = next((n for n in workflow.nodes if n.id == node_id), None)
        if not node:
            self._log(f"Error: Node {node_id} not found.")
            return None
            
        self._log(f"Executing Node [{node.data.type}]: {node.data.label}")
        
        # Simulate execution based on type
        output = None
        if node.data.type == 'trigger':
            output = {"trigger_event": "manual"}
        elif node.data.type == 'llm':
            prompt = node.data.config.get("prompt", "")
            await asyncio.sleep(1) # Simulate LLM inference
            output = f"Simulated LLM response to: {prompt}"
        elif node.data.type == 'email':
            to = node.data.config.get("to", "")
            subject = node.data.config.get("subject", "")
            await asyncio.sleep(0.5)
            output = f"Email sent to {to} with subject '{subject}'"
        elif node.data.type == 'delay':
            seconds = int(node.data.config.get("seconds", 1))
            self._log(f"Waiting for {seconds} seconds...")
            await asyncio.sleep(seconds)
            output = f"Delayed for {seconds}s"
        else:
            output = f"Processed by {node.data.type}"
            
        # Update global state
        state[node_id] = output
        self._log(f"Node output: {output}")
        
        # Find outgoing edges to continue execution
        outgoing_edges = [e for e in workflow.edges if e.source == node_id]
        
        if not outgoing_edges:
            return output
            
        # For MVP, we execute the first outgoing path sequentially
        # A robust engine would handle branches concurrently or conditionally
        next_edge = outgoing_edges[0]
        return await self._execute_node(next_edge.target, workflow, state)

    async def execute(self, workflow: Workflow) -> WorkflowExecutionResult:
        self.logs = []
        self._log(f"Starting execution of workflow: {workflow.name}")
        
        state: Dict[str, Any] = {}
        
        # Find the trigger node
        trigger_node = next((n for n in workflow.nodes if n.data.type == 'trigger'), None)
        
        if not trigger_node:
            self._log("Error: No trigger node found in workflow.")
            return WorkflowExecutionResult(
                workflow_id=workflow.id,
                status="failed",
                logs=self.logs,
                final_output={"error": "No trigger node"}
            )
            
        try:
            final_output = await self._execute_node(trigger_node.id, workflow, state)
            self._log("Workflow execution completed successfully.")
            return WorkflowExecutionResult(
                workflow_id=workflow.id,
                status="success",
                logs=self.logs,
                final_output={"result": final_output, "state": state}
            )
        except Exception as e:
            self._log(f"Workflow failed: {str(e)}")
            return WorkflowExecutionResult(
                workflow_id=workflow.id,
                status="failed",
                logs=self.logs,
                final_output={"error": str(e)}
            )
