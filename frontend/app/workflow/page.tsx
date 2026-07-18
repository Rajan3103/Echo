"use client";

import { useState, useCallback } from "react";
import ReactFlow, {
  MiniMap,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  addEdge,
  Connection,
  Edge
} from "reactflow";
import "reactflow/dist/style.css";
import Link from "next/link";

const initialNodes = [
  { id: "1", type: "input", position: { x: 250, y: 50 }, data: { label: "Manual Trigger" }, className: "bg-green-100 border-2 border-green-500 rounded font-bold" },
];
const initialEdges: Edge[] = [];

let id = 1;
const getId = () => `${++id}`;

export default function WorkflowBuilder() {
  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);
  const [isExecuting, setIsExecuting] = useState(false);
  const [executionLogs, setExecutionLogs] = useState<string[]>([]);

  const onConnect = useCallback((params: Edge | Connection) => setEdges((eds) => addEdge(params, eds)), [setEdges]);

  const onDragOver = useCallback((event: any) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
  }, []);

  const onDrop = useCallback(
    (event: any) => {
      event.preventDefault();

      const type = event.dataTransfer.getData("application/reactflow");
      const label = event.dataTransfer.getData("application/label");
      const configStr = event.dataTransfer.getData("application/config");

      if (typeof type === "undefined" || !type) {
        return;
      }

      // In a real app we'd calculate projection, for MVP we use a simple offset
      const position = {
        x: event.clientX - 350,
        y: event.clientY - 100,
      };

      const newNode = {
        id: getId(),
        type: 'default',
        position,
        data: { 
          label,
          type, // the internal engine type
          config: configStr ? JSON.parse(configStr) : {} 
        },
        className: type === 'llm' ? 'bg-indigo-100 border-2 border-indigo-500 rounded font-bold' :
                   type === 'email' ? 'bg-yellow-100 border-2 border-yellow-500 rounded font-bold' :
                   type === 'delay' ? 'bg-gray-100 border-2 border-gray-500 rounded font-bold' :
                   'bg-white border-2 border-gray-400 rounded font-bold'
      };

      setNodes((nds) => nds.concat(newNode));
    },
    [setNodes]
  );

  const onDragStart = (event: any, nodeType: string, label: string, config: any = {}) => {
    event.dataTransfer.setData("application/reactflow", nodeType);
    event.dataTransfer.setData("application/label", label);
    event.dataTransfer.setData("application/config", JSON.stringify(config));
    event.dataTransfer.effectAllowed = "move";
  };

  const handleExecute = async () => {
    setIsExecuting(true);
    setExecutionLogs(["Compiling graph...", "Sending to execution engine..."]);
    
    // Transform ReactFlow graph to our Backend Graph model
    const payload = {
      name: "User Created Workflow",
      nodes: nodes.map(n => ({
        id: n.id,
        type: "custom",
        position: n.position,
        data: {
          label: n.data.label,
          type: n.data.type || 'trigger',
          config: n.data.config || {}
        }
      })),
      edges: edges.map(e => ({
        id: e.id,
        source: e.source,
        target: e.target
      }))
    };

    try {
      // 1. Save workflow
      const saveRes = await fetch("http://localhost:8000/api/workflow/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const saveData = await saveRes.json();
      const workflowId = saveData.id;

      // 2. Execute workflow
      const execRes = await fetch(`http://localhost:8000/api/workflow/${workflowId}/execute`, {
        method: "POST"
      });
      const execData = await execRes.json();
      
      setExecutionLogs(execData.logs || ["Execution finished with no logs."]);
      if (execData.status === 'failed') {
        alert("Workflow failed: " + execData.final_output.error);
      }
      
    } catch (e) {
      setExecutionLogs(["Network error. Failed to reach backend."]);
    } finally {
      setIsExecuting(false);
    }
  };

  return (
    <div className="flex h-screen bg-gray-50 font-sans text-gray-900 overflow-hidden">
      
      {/* Node Palette Sidebar */}
      <aside className="w-72 bg-white border-r border-gray-200 flex flex-col z-10">
        <div className="p-4 border-b border-gray-200 flex items-center space-x-3 bg-indigo-50">
          <Link href="/" className="text-indigo-600 hover:text-indigo-800">
             <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10 19l-7-7m0 0l7-7m-7 7h18"></path></svg>
          </Link>
          <h1 className="text-xl font-black tracking-tight text-indigo-900">ECHO BUILDER</h1>
        </div>
        
        <div className="p-4 overflow-y-auto">
          <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-4">Drag nodes to canvas</p>
          
          <div className="space-y-3">
            <div
              className="bg-indigo-50 border-2 border-indigo-400 text-indigo-800 p-3 rounded-lg cursor-grab font-bold shadow-sm"
              onDragStart={(event) => onDragStart(event, "llm", "Research LLM", { prompt: "Summarize top news" })}
              draggable
            >
              🧠 LLM Agent
            </div>
            
            <div
              className="bg-yellow-50 border-2 border-yellow-400 text-yellow-800 p-3 rounded-lg cursor-grab font-bold shadow-sm"
              onDragStart={(event) => onDragStart(event, "email", "Send Email", { to: "user@echo.local", subject: "Automated Report" })}
              draggable
            >
              📧 Send Email
            </div>
            
            <div
              className="bg-purple-50 border-2 border-purple-400 text-purple-800 p-3 rounded-lg cursor-grab font-bold shadow-sm"
              onDragStart={(event) => onDragStart(event, "github", "GitHub PR Review")}
              draggable
            >
              🐙 GitHub Action
            </div>
            
            <div
              className="bg-gray-50 border-2 border-gray-400 text-gray-800 p-3 rounded-lg cursor-grab font-bold shadow-sm"
              onDragStart={(event) => onDragStart(event, "delay", "Wait 2s", { seconds: 2 })}
              draggable
            >
              ⏱️ Delay (2s)
            </div>
          </div>
        </div>
      </aside>

      {/* ReactFlow Canvas */}
      <main className="flex-1 relative flex flex-col">
        {/* Top bar controls */}
        <div className="absolute top-4 right-4 z-10 flex space-x-3">
          <button 
            className="bg-white border border-gray-300 text-gray-700 px-4 py-2 rounded-lg font-medium shadow-sm hover:bg-gray-50"
            onClick={() => {setNodes(initialNodes); setEdges(initialEdges);}}
          >
            Clear
          </button>
          <button 
            onClick={handleExecute}
            disabled={isExecuting}
            className={`px-6 py-2 rounded-lg font-bold shadow-sm text-white flex items-center ${isExecuting ? 'bg-indigo-400 cursor-wait' : 'bg-indigo-600 hover:bg-indigo-700'}`}
          >
            {isExecuting ? (
              <>
                <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
                Executing...
              </>
            ) : "▶ Run Workflow"}
          </button>
        </div>

        <div className="flex-1" onDrop={onDrop} onDragOver={onDragOver}>
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            fitView
          >
            <Controls />
            <MiniMap />
            <Background gap={12} size={1} />
          </ReactFlow>
        </div>
        
        {/* Logs Panel */}
        <div className="h-48 bg-gray-900 text-gray-300 border-t border-gray-700 flex flex-col z-20">
          <div className="bg-gray-800 px-4 py-2 text-xs font-bold uppercase tracking-wider text-gray-400 border-b border-gray-700">
            Execution Console
          </div>
          <div className="flex-1 p-4 font-mono text-sm overflow-y-auto">
            {executionLogs.length === 0 ? (
              <p className="text-gray-600">No logs. Run a workflow to see output.</p>
            ) : (
              executionLogs.map((log, idx) => (
                <div key={idx} className="mb-1">
                  <span className="text-green-400">➜</span> {log}
                </div>
              ))
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
