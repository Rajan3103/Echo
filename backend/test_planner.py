import asyncio
import os

from app.models.planner import TaskStatus
from app.services.planner.agent import PlannerAgent

class MockSession:
    async def execute(self, *args, **kwargs):
        class MockResult:
            def scalar_one_or_none(self):
                from app.models.tool import ToolPermission
                p = ToolPermission()
                p.is_granted = True
                return p
        return MockResult()

async def test_planner():
    db = MockSession()
    agent = PlannerAgent(db, user_id=1)
    
    goal = "Write a python file named hello.py that prints 'Hello World', read its contents, and then delete it."
    print(f"Goal: {goal}\n")
    
    print("1. Generating Plan...")
    plan = await agent.generate_plan(goal)
    print("Plan Subtasks:")
    for i, task in enumerate(plan.subtasks):
        print(f"  {i+1}. {task.description}")
        
    print("\n2. Executing Plan...")
    while plan.status == TaskStatus.IN_PROGRESS:
        current = plan.get_current_subtask()
        print(f"\nExecuting Subtask: {current.description}")
        plan = await agent.execute_next_step(plan)
        
        if current.status == TaskStatus.REQUIRES_APPROVAL:
            print(">>> Subtask requires approval! Simulating user approval...")
            if current.tool_calls and "pending_call" in current.tool_calls[-1]:
                current.tool_calls[-1]["pending_call"]["approved"] = True
            current.status = TaskStatus.IN_PROGRESS
            plan = await agent.execute_next_step(plan)
            
        print(f"Result: {current.result}")
        print(f"Status: {current.status}")
        if current.error:
            print(f"Error: {current.error}")
            
    print(f"\nFinal Plan Status: {plan.status}")

if __name__ == "__main__":
    asyncio.run(test_planner())
