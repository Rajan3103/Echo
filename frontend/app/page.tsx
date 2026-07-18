"use client";

import { useState, useEffect } from "react";
import Link from "next/link";

export default function MasterDashboard() {
  const [inputText, setInputText] = useState("");
  const [messages, setMessages] = useState<{ role: string; content: string; dagId?: string }[]>([]);
  const [activeDagId, setActiveDagId] = useState<string | null>(null);
  const [dagStatus, setDagStatus] = useState<any>(null);

  // Poll DAG status
  useEffect(() => {
    let interval: any;
    if (activeDagId) {
      interval = setInterval(async () => {
        try {
          const res = await fetch(`http://localhost:8000/api/orchestrator/status/${activeDagId}`);
          if (res.ok) {
            const data = await res.json();
            setDagStatus(data);
            if (data.status === "COMPLETED" || data.status === "FAILED") {
              clearInterval(interval);
              setMessages((prev) => [
                ...prev,
                { role: "assistant", content: `Task execution finished with status: ${data.status}.` },
              ]);
            }
          }
        } catch (e) {
          console.error(e);
        }
      }, 1000);
    }
    return () => clearInterval(interval);
  }, [activeDagId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim()) return;

    const userMessage = { role: "user", content: inputText };
    setMessages((prev) => [...prev, userMessage]);
    setInputText("");
    setActiveDagId(null);
    setDagStatus(null);

    try {
      const res = await fetch("http://localhost:8000/api/orchestrator/request", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: userMessage.content, user_id: 1 }),
      });
      const data = await res.json();

      if (data.status === "success") {
        setActiveDagId(data.dag_id);
        setMessages((prev) => [
          ...prev,
          { role: "assistant", content: "I've planned the task. Executing...", dagId: data.dag_id },
        ]);
      } else {
        setMessages((prev) => [...prev, { role: "assistant", content: "Failed to process request." }]);
      }
    } catch (e) {
      setMessages((prev) => [...prev, { role: "assistant", content: "Network error connecting to Master Agent." }]);
    }
  };

  return (
    <div className="flex h-screen bg-gray-50 font-sans text-gray-900">
      {/* Sidebar / Global Nav */}
      <div className="w-64 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200 flex items-center space-x-3">
          <div className="bg-indigo-600 text-white p-2 rounded-lg">
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 002-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"></path></svg>
          </div>
          <h1 className="text-xl font-black text-gray-900 tracking-tight">ECHO</h1>
        </div>
        
        <nav className="flex-1 p-4 space-y-1">
          <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 mt-4">Core</div>
          <Link href="/" className="flex items-center px-3 py-2 bg-indigo-50 text-indigo-700 rounded-md font-medium">
            <span className="mr-3">⚡</span> Orchestrator
          </Link>
          
          <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 mt-6">Subsystems</div>
          <Link href="/email" className="flex items-center px-3 py-2 text-gray-600 hover:bg-gray-50 rounded-md font-medium transition-colors">
            <span className="mr-3 text-gray-400">📧</span> Email
          </Link>
          <Link href="/calendar" className="flex items-center px-3 py-2 text-gray-600 hover:bg-gray-50 rounded-md font-medium transition-colors">
            <span className="mr-3 text-gray-400">📅</span> Calendar
          </Link>
          <Link href="/github" className="flex items-center px-3 py-2 text-gray-600 hover:bg-gray-50 rounded-md font-medium transition-colors">
            <span className="mr-3 text-gray-400">🐙</span> GitHub
          </Link>
          <Link href="/vscode" className="flex items-center px-3 py-2 text-gray-600 hover:bg-gray-50 rounded-md font-medium transition-colors">
            <span className="mr-3 text-gray-400">💻</span> VS Code
          </Link>
          
          <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 mt-6">Extensions</div>
          <Link href="/plugins" className="flex items-center px-3 py-2 text-gray-600 hover:bg-gray-50 rounded-md font-medium transition-colors">
            <span className="mr-3 text-gray-400">🧩</span> Plugins
          </Link>
        </nav>
      </div>

      {/* Main Orchestrator Interface */}
      <div className="flex-1 flex flex-col">
        {/* Top bar */}
        <header className="bg-white h-16 border-b border-gray-200 flex items-center px-8 shadow-sm z-10">
          <h2 className="text-lg font-semibold text-gray-800">Master Agent Console</h2>
        </header>

        {/* Content Area */}
        <div className="flex-1 flex overflow-hidden">
          
          {/* Chat Window */}
          <div className="flex-1 flex flex-col bg-gray-50 border-r border-gray-200 relative">
            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              {messages.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-center">
                  <div className="w-20 h-20 bg-indigo-100 rounded-full flex items-center justify-center mb-4">
                    <span className="text-4xl">🤖</span>
                  </div>
                  <h3 className="text-2xl font-bold text-gray-900 mb-2">How can I help you?</h3>
                  <p className="text-gray-500 max-w-md">
                    I am the Master Agent. I can coordinate tasks across email, calendar, github, and research agents to accomplish complex goals.
                  </p>
                </div>
              ) : (
                messages.map((msg, idx) => (
                  <div key={idx} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                    <div className={`max-w-2xl rounded-2xl px-5 py-3 shadow-sm ${
                      msg.role === "user" 
                        ? "bg-indigo-600 text-white" 
                        : "bg-white text-gray-800 border border-gray-100"
                    }`}>
                      {msg.content}
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Input Box */}
            <div className="p-4 bg-white border-t border-gray-200">
              <form onSubmit={handleSubmit} className="flex max-w-4xl mx-auto relative shadow-sm">
                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder="e.g. Research AI news and email it to my team..."
                  className="flex-1 rounded-l-xl border-y border-l border-gray-300 px-4 py-4 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                />
                <button
                  type="submit"
                  className="bg-indigo-600 text-white rounded-r-xl px-6 py-4 font-medium hover:bg-indigo-700 transition-colors"
                >
                  Send
                </button>
              </form>
            </div>
          </div>

          {/* Execution Graph Sidebar */}
          <div className="w-96 bg-white flex flex-col">
            <div className="p-4 border-b border-gray-200 bg-gray-50">
              <h3 className="font-semibold text-gray-800">Task Execution Graph</h3>
              <p className="text-xs text-gray-500 mt-1">Real-time DAG visualization</p>
            </div>
            
            <div className="flex-1 overflow-y-auto p-4 bg-gray-50">
              {!dagStatus ? (
                <div className="h-full flex items-center justify-center text-gray-400 text-sm">
                  No active tasks.
                </div>
              ) : (
                <div className="space-y-4 relative">
                  {/* Visual connector line */}
                  <div className="absolute left-6 top-6 bottom-6 w-0.5 bg-gray-200 z-0"></div>
                  
                  {Object.values(dagStatus.tasks).map((task: any, idx) => (
                    <div key={task.id} className="relative z-10 flex items-start">
                      <div className={`mt-1 h-4 w-4 rounded-full ring-4 ring-gray-50 flex-shrink-0 ${
                        task.state === 'COMPLETED' ? 'bg-green-500' :
                        task.state === 'RUNNING' ? 'bg-blue-500 animate-pulse' :
                        task.state === 'FAILED' ? 'bg-red-500' : 'bg-gray-300'
                      }`}></div>
                      <div className="ml-4 flex-1 bg-white p-3 rounded-lg border border-gray-200 shadow-sm">
                        <div className="flex justify-between items-start mb-1">
                          <span className="font-medium text-gray-900 text-sm">{task.description}</span>
                          <span className="text-[10px] uppercase font-bold text-gray-400">{task.target_agent}</span>
                        </div>
                        <div className="flex items-center justify-between mt-2">
                          <span className={`text-xs font-semibold ${
                            task.state === 'COMPLETED' ? 'text-green-600' :
                            task.state === 'RUNNING' ? 'text-blue-600' :
                            task.state === 'FAILED' ? 'text-red-600' : 'text-gray-500'
                          }`}>
                            {task.state}
                          </span>
                          {task.state === 'WAITING_APPROVAL' && (
                            <button className="text-xs bg-indigo-100 text-indigo-700 px-2 py-1 rounded font-medium hover:bg-indigo-200">
                              Approve
                            </button>
                          )}
                        </div>
                        {task.result && task.result.agent_output && (
                          <div className="mt-2 text-xs text-gray-600 bg-gray-50 p-2 rounded border border-gray-100">
                            {task.result.agent_output}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                  
                  {/* DAG Status Footer */}
                  <div className="mt-6 pt-4 border-t border-gray-200 text-center">
                    <span className="text-xs text-gray-500">Overall Status: </span>
                    <span className={`text-sm font-bold ${
                      dagStatus.status === 'COMPLETED' ? 'text-green-600' :
                      dagStatus.status === 'FAILED' ? 'text-red-600' : 'text-blue-600'
                    }`}>
                      {dagStatus.status}
                    </span>
                  </div>
                </div>
              )}
            </div>
          </div>

        </div>
      </div>
    </div>
  );
}
