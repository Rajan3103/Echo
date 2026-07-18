import asyncio
from app.models.workflow import Workflow, Node, Edge, NodeData
from app.services.workflow.engine import WorkflowEngine

async def test_workflow():
    print("--- 1. Creating Mock Workflow ---")
    
    workflow = Workflow(
        name="Test Workflow",
        nodes=[
            Node(id="n1", type="custom", position={"x": 0, "y": 0}, data=NodeData(label="Start", type="trigger")),
            Node(id="n2", type="custom", position={"x": 0, "y": 0}, data=NodeData(label="Delay Node", type="delay", config={"seconds": 2})),
            Node(id="n3", type="custom", position={"x": 0, "y": 0}, data=NodeData(label="Email Boss", type="email", config={"to": "boss@echo.local", "subject": "Done"}))
        ],
        edges=[
            Edge(id="e1", source="n1", target="n2"),
            Edge(id="e2", source="n2", target="n3")
        ]
    )
    
    print("Workflow built.")
    print("\n--- 2. Executing Workflow ---")
    
    engine = WorkflowEngine()
    result = await engine.execute(workflow)
    
    print("\n--- 3. Results ---")
    print(f"Status: {result.status}")
    print("Execution Logs:")
    for log in result.logs:
        print(f"  > {log}")
        
    print("\nFinal State:")
    print(result.final_output)

if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_workflow())
