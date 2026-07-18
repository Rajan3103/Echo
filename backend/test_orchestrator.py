import asyncio
import os
from app.services.orchestrator.master import MasterAgent
from app.models.orchestrator import TaskState

class MockSession:
    pass

async def test_orchestrator():
    print("Initializing Master Agent...")
    db = MockSession()
    agent = MasterAgent(db, user_id=1)
    
    request_text = "Research the latest AI news and email a summary to user@example.com"
    print(f"\nSubmitting Request: '{request_text}'")
    
    # 1. Submit Request
    dag_id = await agent.handle_request(request_text)
    print(f"DAG Created with ID: {dag_id}")
    
    # 2. Poll Status
    print("\nPolling Execution Status (Simulating execution engine in background)...")
    dag = MasterAgent.get_dag_status(dag_id)
    
    if not dag:
        print("Failed to find DAG.")
        return

    print(f"Initial DAG Status: {dag.status}")
    print("Tasks created by Planner:")
    for t_id, task in dag.tasks.items():
        print(f" - [{t_id}] {task.description} -> Agent: {task.target_agent} (Deps: {task.dependencies})")
        
    while dag.status not in [TaskState.COMPLETED, TaskState.FAILED]:
        await asyncio.sleep(1)
        print("\n--- DAG Status Update ---")
        for t_id, task in dag.tasks.items():
            print(f" Task [{t_id}] State: {task.state}")
            if task.state == TaskState.COMPLETED:
                print(f"   Result: {task.result}")
        
    print(f"\nFinal DAG Status: {dag.status}")

if __name__ == "__main__":
    # We must configure logging to see engine logs
    import logging
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_orchestrator())
