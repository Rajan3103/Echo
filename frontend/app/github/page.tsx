"use client";

import { useState, useEffect } from "react";

export default function GitHubDashboard() {
  const [repoData, setRepoData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiResult, setAiResult] = useState<any>(null);
  const [repoInput, setRepoInput] = useState("mock/echo-ai");

  const loadRepo = () => {
    setLoading(true);
    fetch(`http://localhost:8000/api/github/repo/${repoInput}`)
      .then((res) => res.json())
      .then((data) => {
        setRepoData(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error("Failed to load repo", err);
        setLoading(false);
      });
  };

  useEffect(() => {
    loadRepo();
  }, []);

  const triggerAI = async (action: string, prNumber?: int) => {
    setAiLoading(true);
    setAiResult(null);

    let endpoint = "";
    let payload = { repo_name: repoInput, user_id: 1 } as any;

    if (action === "analyze") {
      endpoint = "/api/github/analyze";
    } else if (action === "release-notes") {
      endpoint = "/api/github/release-notes";
    } else if (action === "review" && prNumber) {
      endpoint = "/api/github/pr/review";
      payload = { ...payload, pr_number: prNumber };
    }

    try {
      const res = await fetch(`http://localhost:8000${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      setAiResult(data);
    } catch (e) {
      console.error(e);
      setAiResult({ error: "Failed to reach AI service." });
    }
    setAiLoading(false);
  };

  return (
    <div className="flex h-screen bg-[#0d1117] text-[#c9d1d9] font-sans">
      {/* Sidebar / Repo Selector */}
      <div className="w-64 bg-[#161b22] border-r border-[#30363d] p-4 flex flex-col">
        <div className="flex items-center space-x-2 mb-6">
          <svg height="32" viewBox="0 0 16 16" version="1.1" width="32" className="fill-white">
            <path d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"></path>
          </svg>
          <h1 className="text-xl font-bold tracking-tight text-white">DevOps</h1>
        </div>
        
        <div className="mb-6">
          <label className="block text-xs font-semibold text-[#8b949e] mb-2 uppercase">Repository</label>
          <input
            type="text"
            value={repoInput}
            onChange={(e) => setRepoInput(e.target.value)}
            className="w-full bg-[#0d1117] border border-[#30363d] rounded-md px-3 py-1.5 text-sm focus:outline-none focus:border-[#58a6ff] focus:ring-1 focus:ring-[#58a6ff]"
          />
          <button 
            onClick={loadRepo}
            className="mt-2 w-full bg-[#238636] text-white rounded-md px-3 py-1.5 text-sm font-medium hover:bg-[#2ea043] transition-colors"
          >
            Load
          </button>
        </div>

        <nav className="flex-1 space-y-1">
          <button className="w-full text-left px-3 py-2 rounded-md bg-[#1f2428] text-white font-medium border-l-2 border-[#f78166]">Overview</button>
          <button className="w-full text-left px-3 py-2 rounded-md hover:bg-[#1f2428] text-[#8b949e]">Pull Requests</button>
          <button className="w-full text-left px-3 py-2 rounded-md hover:bg-[#1f2428] text-[#8b949e]">Issues</button>
        </nav>
      </div>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col border-r border-[#30363d] overflow-hidden">
        {loading ? (
          <div className="flex-1 flex items-center justify-center text-[#8b949e]">Loading repository data...</div>
        ) : repoData ? (
          <div className="flex-1 overflow-y-auto p-8">
            <div className="flex items-center justify-between mb-8">
              <div>
                <h2 className="text-3xl font-bold text-white mb-2">{repoData.repo.name}</h2>
                <p className="text-[#8b949e] text-lg">{repoData.repo.description}</p>
              </div>
              <div className="flex space-x-4 text-sm text-[#8b949e]">
                <div className="flex items-center"><span className="mr-1">⭐</span> {repoData.repo.stars}</div>
                <div className="flex items-center"><span className="mr-1">🍴</span> {repoData.repo.forks}</div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-6">
              {/* Pull Requests */}
              <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-5">
                <div className="flex items-center justify-between mb-4 border-b border-[#30363d] pb-2">
                  <h3 className="text-lg font-semibold text-white">Pull Requests</h3>
                  <span className="bg-[#238636] text-white text-xs px-2 py-0.5 rounded-full">{repoData.prs.length}</span>
                </div>
                <div className="space-y-3">
                  {repoData.prs.map((pr: any) => (
                    <div key={pr.number} className="p-3 border border-[#30363d] rounded-lg hover:bg-[#1f2428] transition-colors">
                      <div className="flex items-start justify-between">
                        <div className="flex items-start space-x-2">
                          <span className="text-[#3fb950] mt-1">
                            <svg viewBox="0 0 16 16" width="16" height="16" className="fill-current"><path d="M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 2.5h-1V4h1a1.5 1.5 0 011.5 1.5v5.628a2.251 2.251 0 101.5 0V5.5A3 3 0 0011 2.5zm1 10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z"></path></svg>
                          </span>
                          <div>
                            <div className="text-[#58a6ff] font-semibold hover:underline cursor-pointer">{pr.title}</div>
                            <div className="text-xs text-[#8b949e] mt-1">#{pr.number} opened on {new Date(pr.created_at).toLocaleDateString()}</div>
                          </div>
                        </div>
                        <button 
                          onClick={() => triggerAI("review", pr.number)}
                          className="text-xs bg-[#21262d] border border-[#30363d] hover:bg-[#30363d] text-white px-2 py-1 rounded"
                        >
                          AI Review
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Issues */}
              <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-5">
                <div className="flex items-center justify-between mb-4 border-b border-[#30363d] pb-2">
                  <h3 className="text-lg font-semibold text-white">Issues</h3>
                  <span className="bg-[#30363d] text-white text-xs px-2 py-0.5 rounded-full">{repoData.issues.length}</span>
                </div>
                <div className="space-y-3">
                  {repoData.issues.map((issue: any) => (
                    <div key={issue.number} className="p-3 border border-[#30363d] rounded-lg hover:bg-[#1f2428] transition-colors">
                      <div className="flex items-start space-x-2">
                        <span className="text-[#3fb950] mt-1">
                          <svg viewBox="0 0 16 16" width="16" height="16" className="fill-current"><path d="M8 9.5a1.5 1.5 0 100-3 1.5 1.5 0 000 3z"></path><path fillRule="evenodd" d="M8 0a8 8 0 100 16A8 8 0 008 0zM1.5 8a6.5 6.5 0 1113 0 6.5 6.5 0 01-13 0z"></path></svg>
                        </span>
                        <div>
                          <div className="text-white font-semibold">{issue.title}</div>
                          <div className="text-xs text-[#8b949e] mt-1">#{issue.number} opened on {new Date(issue.created_at).toLocaleDateString()}</div>
                          <div className="flex space-x-1 mt-2">
                            {issue.labels.map((l: string) => (
                              <span key={l} className="text-[10px] px-1.5 py-0.5 rounded-full border border-[#30363d] text-[#8b949e]">{l}</span>
                            ))}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center text-[#8b949e]">
            <span className="text-6xl mb-4 opacity-20">🐙</span>
            <span className="text-lg">No repository loaded</span>
          </div>
        )}
      </div>

      {/* AI Assistant Sidebar */}
      <div className="w-96 bg-[#161b22] p-6 flex flex-col z-10">
        <div className="flex items-center space-x-2 mb-8">
          <div className="h-2 w-2 bg-[#58a6ff] rounded-full animate-pulse"></div>
          <h3 className="text-xl font-bold text-white">Echo DevOps</h3>
        </div>
        
        <div className="space-y-3 mb-8">
          <button
            onClick={() => triggerAI("analyze")}
            className="w-full text-left px-4 py-3 bg-[#21262d] border border-[#30363d] rounded-xl hover:border-[#8b949e] transition-all text-sm font-medium text-white flex items-center group"
          >
            <span className="mr-3 text-lg group-hover:scale-110 transition-transform">📊</span> Analyze Repository
          </button>
          <button
            onClick={() => triggerAI("release-notes")}
            className="w-full text-left px-4 py-3 bg-[#21262d] border border-[#30363d] rounded-xl hover:border-[#8b949e] transition-all text-sm font-medium text-white flex items-center group"
          >
            <span className="mr-3 text-lg group-hover:scale-110 transition-transform">📝</span> Generate Release Notes
          </button>
        </div>

        {/* AI Results Area */}
        <div className="flex-1 bg-[#0d1117] border border-[#30363d] rounded-xl p-4 overflow-y-auto shadow-inner">
          {aiLoading ? (
            <div className="flex flex-col items-center justify-center h-full text-[#8b949e] space-y-3">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-[#58a6ff]"></div>
              <span className="text-sm font-medium animate-pulse">Analyzing codebase...</span>
            </div>
          ) : aiResult ? (
            <div className="text-sm">
              <div className="font-semibold text-[#8b949e] uppercase text-xs mb-3 tracking-wider border-b border-[#30363d] pb-2">AI Output</div>
              <div className="prose prose-invert max-w-none prose-sm font-sans text-[#c9d1d9] leading-relaxed whitespace-pre-wrap">
                {aiResult.review || aiResult.notes || aiResult.analysis || JSON.stringify(aiResult, null, 2)}
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center h-full text-[#8b949e] text-center px-4">
              <span className="text-3xl mb-2 opacity-50">🤖</span>
              <span className="text-sm font-medium">Select an action to run AI operations.</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
