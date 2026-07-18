import asyncio
import logging
from typing import Dict, Any

from app.models.orchestrator import DAG, TaskState, OrchestratorTask

logger = logging.getLogger(__name__)

class ExecutionEngine:
    def __init__(self, db_session, user_id: int):
        self.db = db_session
        self.user_id = user_id
        # In a real distributed system, we'd use importlib to instantiate dynamically based on Registry.
        # For this MVP, we simulate dispatching by returning dummy success if agent is recognized.

    async def _execute_task_stub(self, task: OrchestratorTask) -> Dict[str, Any]:
        """Simulates sending a task to an agent."""
        logger.info(f"Executing task [{task.id}] on agent [{task.target_agent}]")
        await asyncio.sleep(1) # Simulate work
        return {"status": "success", "agent_output": f"Completed by {task.target_agent}"}

    async def _worker(self, task: OrchestratorTask, dag: DAG):
        """Worker that executes a single task with retries."""
        task.state = TaskState.RUNNING
        logger.info(f"Task {task.id} started.")
        
        while task.retries <= task.max_retries:
            try:
                # 1. Check Approval
                if task.requires_approval:
                    task.state = TaskState.WAITING_APPROVAL
                    # In a real engine, we'd yield here and wait for an API trigger.
                    # For this MVP, we simulate approval after 1s.
                    await asyncio.sleep(1)
                    task.state = TaskState.RUNNING
                
                # 2. Execute
                result = await self._execute_task_stub(task)
                
                task.result = result
                task.state = TaskState.COMPLETED
                logger.info(f"Task {task.id} completed.")
                return
                
            except Exception as e:
                task.retries += 1
                logger.warning(f"Task {task.id} failed (Attempt {task.retries}/{task.max_retries}): {e}")
                if task.retries > task.max_retries:
                    task.state = TaskState.FAILED
                    task.error = str(e)
                    logger.error(f"Task {task.id} permanently failed.")
                    dag.status = TaskState.FAILED
                    return
                await asyncio.sleep(1) # Backoff before retry

    async def execute_dag(self, dag: DAG):
        """Executes the DAG using asyncio, respecting dependencies."""
        dag.status = TaskState.RUNNING
        
        while dag.status == TaskState.RUNNING:
            executable = dag.get_executable_tasks()
            
            if not executable:
                # Check if we are done or deadlocked
                all_completed = all(t.state == TaskState.COMPLETED for t in dag.tasks.values())
                any_failed = any(t.state == TaskState.FAILED for t in dag.tasks.values())
                
                if all_completed:
                    dag.status = TaskState.COMPLETED
                    logger.info(f"DAG {dag.id} completed successfully.")
                    break
                elif any_failed:
                    dag.status = TaskState.FAILED
                    logger.error(f"DAG {dag.id} failed due to task failure.")
                    break
                else:
                    # Tasks are currently running, wait a bit before checking for newly executable tasks
                    await asyncio.sleep(0.5)
                    continue

            # Launch all currently executable tasks in parallel
            workers = [self._worker(task, dag) for task in executable]
            await asyncio.gather(*workers)
            
        return dag
