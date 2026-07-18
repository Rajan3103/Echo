"use client";

import { useState } from "react";

export default function VSCodeDashboard() {
  const [code, setCode] = useState("def calculate_sum(a, b):\n    return a - b  # Bug here\n\nprint(calculate_sum(5, 10))\n");
  const [aiLoading, setAiLoading] = useState(false);
  const [aiResult, setAiResult] = useState<any>(null);
  const [intentInput, setIntentInput] = useState("");

  const triggerAI = async (action: string) => {
    setAiLoading(true);
    setAiResult(null);

    let endpoint = "";
    let payload = { file_path: "main.py", content: code, user_id: 1 } as any;

    if (action === "detect") {
      endpoint = "/api/vscode/error/detect";
    } else if (action === "edit" && intentInput) {
      endpoint = "/api/vscode/file/edit";
      payload = { ...payload, intent: intentInput };
    }

    try {
      const res = await fetch(`http://localhost:8000${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      setAiResult(data);
      
      // Auto-apply suggested code
      if (data.suggested_code) {
        setCode(data.suggested_code);
      }
    } catch (e) {
      console.error(e);
      setAiResult({ error: "Failed to reach AI service." });
    }
    setAiLoading(false);
  };

  return (
    <div className="flex h-screen bg-[#1e1e1e] text-[#cccccc] font-mono selection:bg-[#264f78]">
      {/* Activity Bar */}
      <div className="w-12 bg-[#333333] flex flex-col items-center py-4 space-y-6">
        <div className="text-white cursor-pointer opacity-100 border-l-2 border-[#007acc] pl-[-2px]">
          <svg width="24" height="24" viewBox="0 0 16 16" fill="currentColor"><path d="M14.5 1h-13l-.5.5v13l.5.5h13l.5-.5v-13l-.5-.5zM14 14H2V2h12v12z"/><path d="M4.25 4.5h7.5v1h-7.5zM4.25 7h7.5v1h-7.5zM4.25 9.5h7.5v1h-7.5z"/></svg>
        </div>
        <div className="text-white cursor-pointer opacity-40 hover:opacity-100">
          <svg width="24" height="24" viewBox="0 0 16 16" fill="currentColor"><path d="M15.7 13.3l-3.8-3.8c.7-1.1 1.1-2.4 1.1-3.7 0-4-3.3-7.2-7.3-7.2S-1.6 1.9-1.6 5.9c0 4 3.3 7.2 7.3 7.2 1.3 0 2.6-.4 3.7-1.1l3.8 3.8c.2.2.5.3.7.3.3 0 .5-.1.7-.3.4-.4.4-1.1.1-1.5zM5.7 11.2c-2.9 0-5.3-2.4-5.3-5.3 0-2.9 2.4-5.3 5.3-5.3s5.3 2.4 5.3 5.3c0 2.9-2.4 5.3-5.3 5.3z"/></svg>
        </div>
        <div className="text-white cursor-pointer opacity-40 hover:opacity-100">
          <svg width="24" height="24" viewBox="0 0 16 16" fill="currentColor"><path d="M6 5.5v-2l1-.5h6l1 .5v9l-1 .5h-6l-1-.5v-2H5.5v2L5 13H2l-.5-.5v-9L2 3h3l.5.5v2h.5zM3 12h2V9.5L4.5 9h-1l-.5.5V12zm0-8v2h1L4.5 6.5h1V4H3zm7 1V4H7v8h3V5zm3 6V5h-2v6h2z"/></svg>
        </div>
      </div>

      {/* Explorer Panel */}
      <div className="w-64 bg-[#252526] border-r border-[#333333] flex flex-col">
        <div className="px-4 py-2 text-xs font-semibold uppercase tracking-wider text-[#cccccc] mb-2">
          Explorer
        </div>
        <div className="px-4 py-1 flex items-center space-x-2 font-bold text-sm bg-[#37373d]">
          <span className="text-[10px]">▼</span> <span>ECHO-PROJECT</span>
        </div>
        <div className="px-4 py-1 flex items-center space-x-2 text-sm ml-4 bg-[#094771] text-white">
          <span className="text-[#519aba]">🐍</span> <span>main.py</span>
        </div>
        <div className="px-4 py-1 flex items-center space-x-2 text-sm ml-4 text-[#cccccc] hover:bg-[#2a2d2e] cursor-pointer">
          <span className="text-[#cbcb41]">JS</span> <span>utils.js</span>
        </div>
        <div className="px-4 py-1 flex items-center space-x-2 text-sm ml-4 text-[#cccccc] hover:bg-[#2a2d2e] cursor-pointer">
          <span className="text-[#c51f24]">📄</span> <span>README.md</span>
        </div>
      </div>

      {/* Main Editor Area */}
      <div className="flex-1 flex flex-col bg-[#1e1e1e]">
        {/* Tabs */}
        <div className="flex bg-[#2d2d2d] border-b border-[#1e1e1e] overflow-hidden">
          <div className="flex items-center space-x-2 px-4 py-2 bg-[#1e1e1e] border-t-2 border-[#007acc] text-white text-sm cursor-pointer">
            <span className="text-[#519aba]">🐍</span> <span>main.py</span> <span className="ml-2 text-gray-500 hover:text-white">×</span>
          </div>
        </div>

        {/* Editor */}
        <div className="flex-1 p-4 overflow-y-auto">
          <textarea
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className="w-full h-full bg-transparent text-[#d4d4d4] font-mono text-sm focus:outline-none resize-none"
            spellCheck={false}
          ></textarea>
        </div>

        {/* Terminal Area */}
        <div className="h-64 border-t border-[#333333] flex flex-col bg-[#1e1e1e]">
          <div className="flex px-4 py-2 text-xs space-x-4 uppercase tracking-wider text-[#cccccc] border-b border-[#333333]">
            <span className="cursor-pointer hover:text-white">Problems</span>
            <span className="cursor-pointer hover:text-white">Output</span>
            <span className="cursor-pointer text-white border-b border-[#007acc] pb-1">Terminal</span>
          </div>
          <div className="flex-1 p-4 text-[#cccccc] text-sm overflow-y-auto">
            <div><span className="text-[#00ff00]">echo@user</span>:<span className="text-[#0000ff]">~/project</span>$ python main.py</div>
            <div className="text-white mt-1">-5</div>
            <div className="mt-2"><span className="text-[#00ff00]">echo@user</span>:<span className="text-[#0000ff]">~/project</span>$ <span className="animate-pulse">_</span></div>
          </div>
        </div>
      </div>

      {/* Echo Copilot Panel */}
      <div className="w-80 bg-[#252526] border-l border-[#333333] flex flex-col z-10 shadow-xl">
        <div className="flex items-center space-x-2 px-4 py-3 bg-[#333333] border-b border-[#1e1e1e]">
          <div className="h-2 w-2 bg-[#007acc] rounded-full animate-pulse"></div>
          <h3 className="text-sm font-bold text-white tracking-wide">Echo Copilot</h3>
        </div>
        
        <div className="p-4 flex-1 flex flex-col overflow-hidden">
          <div className="space-y-3 mb-6">
            <button
              onClick={() => triggerAI("detect")}
              className="w-full text-left px-3 py-2 bg-[#333333] border border-[#3c3c3c] rounded hover:border-[#007acc] hover:bg-[#3c3c3c] transition-all text-xs font-medium text-white flex items-center"
            >
              <span className="mr-2">🐞</span> Detect Errors
            </button>
          </div>

          <div className="mb-6">
            <label className="block text-xs font-semibold text-[#cccccc] mb-2 uppercase tracking-wider">Ask Echo to edit code:</label>
            <textarea
              value={intentInput}
              onChange={(e) => setIntentInput(e.target.value)}
              placeholder="e.g. Change the subtract to an addition..."
              className="w-full px-3 py-2 bg-[#3c3c3c] border border-[#3c3c3c] rounded text-white text-xs focus:outline-none focus:border-[#007acc] resize-none h-20 mb-2"
            ></textarea>
            <button
              onClick={() => triggerAI("edit")}
              className="w-full py-2 bg-[#007acc] text-white rounded hover:bg-[#005f9e] transition-colors font-medium text-xs"
            >
              Apply Edit
            </button>
          </div>

          {/* AI Results Area */}
          <div className="flex-1 bg-[#1e1e1e] border border-[#333333] rounded p-3 overflow-y-auto">
            {aiLoading ? (
              <div className="flex flex-col items-center justify-center h-full text-[#8b949e] space-y-2">
                <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-[#007acc]"></div>
                <span className="text-xs font-medium animate-pulse">Thinking...</span>
              </div>
            ) : aiResult ? (
              <div className="text-xs">
                <div className="font-semibold text-[#007acc] uppercase text-[10px] mb-2 tracking-wider border-b border-[#333333] pb-1">AI Output</div>
                <div className="text-[#cccccc] whitespace-pre-wrap font-sans leading-relaxed">
                  {aiResult.analysis || (aiResult.suggested_code ? "✅ Code has been updated in the editor." : JSON.stringify(aiResult, null, 2))}
                </div>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center h-full text-[#666666] text-center px-2">
                <span className="text-2xl mb-2 opacity-50">🤖</span>
                <span className="text-xs">Select an action to run AI operations.</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
