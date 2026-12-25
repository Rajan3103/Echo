"use client";

import { useState, useEffect } from "react";

export default function EmailDashboard() {
  const [emails, setEmails] = useState<any[]>([]);
  const [selectedEmail, setSelectedEmail] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiResult, setAiResult] = useState<any>(null);
  const [aiAction, setAiAction] = useState<string | null>(null);

  useEffect(() => {
    fetch("http://localhost:8000/api/v1/email/inbox")
      .then(async (res) => {
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail);
        setEmails(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error("Failed to load emails", err);
        setError(err instanceof TypeError ? "Can't reach the Echo backend." : err.message);
        setLoading(false);
      });
  }, []);

  const triggerAI = async (action: string) => {
    if (!selectedEmail) return;
    setAiLoading(true);
    setAiAction(action);
    setAiResult(null);

    let endpoint = "";
    let payload = { email_body: selectedEmail.body, user_id: 1 };

    if (action === "phishing") endpoint = "/api/v1/email/phishing";
    else if (action === "action-items") endpoint = "/api/v1/email/action-items";
    else if (action === "reply") {
      endpoint = "/api/v1/email/reply";
      payload = { ...payload, intent: "Write a polite reply acknowledging receipt." } as any;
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
    <div className="flex h-screen bg-gray-50 text-gray-900 font-sans">
      {/* Sidebar */}
      <div className="w-64 bg-white border-r border-gray-200 p-4 flex flex-col">
        <h1 className="text-xl font-bold mb-8 text-blue-600 tracking-tight">Echo Mail</h1>
        <nav className="flex-1 space-y-2">
          <button className="w-full text-left px-4 py-2 rounded bg-blue-50 text-blue-700 font-medium">Inbox</button>
          <button className="w-full text-left px-4 py-2 rounded hover:bg-gray-100 text-gray-700">Starred</button>
          <button className="w-full text-left px-4 py-2 rounded hover:bg-gray-100 text-gray-700">Sent</button>
          <button className="w-full text-left px-4 py-2 rounded hover:bg-gray-100 text-gray-700">Drafts</button>
        </nav>
      </div>

      {/* Email List */}
      <div className="w-1/3 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200 bg-gray-50/50 backdrop-blur-sm">
          <input
            type="text"
            placeholder="Search emails..."
            className="w-full px-4 py-2 rounded-lg border border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all"
          />
        </div>
        <div className="flex-1 overflow-y-auto">
          {loading ? (
            <div className="p-4 text-gray-500 flex justify-center mt-10">Loading inbox...</div>
          ) : error ? (
            <div className="p-4 text-gray-500 text-center mt-10">{error}</div>
          ) : (
            emails.map((email) => (
              <div
                key={email.id}
                onClick={() => setSelectedEmail(email)}
                className={`p-4 border-b border-gray-100 cursor-pointer transition-colors duration-200 ${
                  selectedEmail?.id === email.id ? "bg-blue-50" : "hover:bg-gray-50"
                }`}
              >
                <div className="flex justify-between items-baseline mb-1">
                  <span className={`font-semibold ${!email.is_read ? 'text-black' : 'text-gray-700'}`}>{email.sender}</span>
                  <span className="text-xs text-gray-500">
                    {new Date(email.date).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}
                  </span>
                </div>
                <div className={`text-sm mb-1 ${!email.is_read ? 'font-bold text-gray-900' : 'text-gray-800'}`}>
                  {email.subject}
                </div>
                <div className="text-xs text-gray-500 truncate">{email.body}</div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Email Detail & AI Panel */}
      <div className="flex-1 flex bg-white">
        {selectedEmail ? (
          <>
            {/* Main Email View */}
            <div className="flex-1 flex flex-col p-8 border-r border-gray-200 overflow-y-auto">
              <h2 className="text-3xl font-bold mb-6 text-gray-900">{selectedEmail.subject}</h2>
              <div className="flex items-center mb-8 pb-6 border-b border-gray-100">
                <div className="h-10 w-10 rounded-full bg-gradient-to-tr from-blue-500 to-purple-500 flex items-center justify-center text-white font-bold text-lg mr-4 shadow-sm">
                  {selectedEmail.sender[0].toUpperCase()}
                </div>
                <div>
                  <div className="font-semibold text-gray-900">{selectedEmail.sender}</div>
                  <div className="text-sm text-gray-500">to me</div>
                </div>
              </div>
              <div className="prose max-w-none text-gray-800 leading-relaxed whitespace-pre-wrap">
                {selectedEmail.body}
              </div>
            </div>

            {/* AI Assistant Sidebar */}
            <div className="w-80 bg-gray-50 p-6 flex flex-col">
              <div className="flex items-center space-x-2 mb-6">
                <div className="h-2 w-2 bg-blue-500 rounded-full animate-pulse"></div>
                <h3 className="text-lg font-bold text-gray-900">Echo Assistant</h3>
              </div>
              
              <div className="space-y-3 mb-8">
                <button
                  onClick={() => triggerAI("phishing")}
                  className="w-full text-left px-4 py-3 bg-white border border-gray-200 rounded-xl shadow-sm hover:border-blue-300 hover:shadow-md transition-all text-sm font-medium flex items-center group"
                >
                  <span className="mr-3 text-lg group-hover:scale-110 transition-transform">🛡️</span> Detect Phishing
                </button>
                <button
                  onClick={() => triggerAI("action-items")}
                  className="w-full text-left px-4 py-3 bg-white border border-gray-200 rounded-xl shadow-sm hover:border-blue-300 hover:shadow-md transition-all text-sm font-medium flex items-center group"
                >
                  <span className="mr-3 text-lg group-hover:scale-110 transition-transform">✅</span> Extract Actions
                </button>
                <button
                  onClick={() => triggerAI("reply")}
                  className="w-full text-left px-4 py-3 bg-white border border-gray-200 rounded-xl shadow-sm hover:border-blue-300 hover:shadow-md transition-all text-sm font-medium flex items-center group"
                >
                  <span className="mr-3 text-lg group-hover:scale-110 transition-transform">✍️</span> Draft Reply
                </button>
              </div>

              {/* AI Results Area */}
              <div className="flex-1 bg-white border border-gray-200 rounded-xl p-4 overflow-y-auto shadow-sm">
                {aiLoading ? (
                  <div className="flex flex-col items-center justify-center h-full text-gray-400 space-y-3">
                    <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
                    <span className="text-sm font-medium animate-pulse">Analyzing...</span>
                  </div>
                ) : aiResult ? (
                  <div className="text-sm">
                    <div className="font-semibold text-gray-400 uppercase text-xs mb-3 tracking-wider">Result</div>
                    <pre className="whitespace-pre-wrap font-sans text-gray-700 leading-relaxed">
                      {JSON.stringify(aiResult, null, 2)}
                    </pre>
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center h-full text-gray-400 text-center px-4">
                    <span className="text-3xl mb-2 opacity-50">✨</span>
                    <span className="text-sm font-medium">Select an action above to analyze this email.</span>
                  </div>
                )}
              </div>
            </div>
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center text-gray-400 bg-gray-50/50">
            <span className="text-6xl mb-4 opacity-20">✉️</span>
            <span className="text-lg font-medium">Select an email to read</span>
          </div>
        )}
      </div>
    </div>
  );
}
