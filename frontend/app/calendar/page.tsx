"use client";

import { useState, useEffect } from "react";

export default function CalendarDashboard() {
  const [events, setEvents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiResult, setAiResult] = useState<any>(null);
  const [intentInput, setIntentInput] = useState("");

  useEffect(() => {
    fetch("http://localhost:8000/api/v1/calendar/agenda?days=7")
      .then(async (res) => {
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail);
        setEvents(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error("Failed to load events", err);
        setError(err instanceof TypeError ? "Can't reach the Echo backend." : err.message);
        setLoading(false);
      });
  }, []);

  const triggerAI = async (action: string) => {
    setAiLoading(true);
    setAiResult(null);

    let endpoint = "";
    let payload = { user_id: 1 } as any;

    if (action === "briefing") {
      endpoint = "/api/v1/calendar/briefing";
      // This is a GET request, so no payload
    } else if (action === "free-time" && intentInput) {
      endpoint = "/api/v1/calendar/free-time";
      payload = { ...payload, intent: intentInput };
    } else if (action === "schedule" && intentInput) {
      endpoint = "/api/v1/calendar/schedule";
      payload = { ...payload, intent: intentInput };
    }

    try {
      const options: RequestInit = {
        method: action === "briefing" ? "GET" : "POST",
        headers: action === "briefing" ? {} : { "Content-Type": "application/json" },
      };
      
      if (action !== "briefing") {
        options.body = JSON.stringify(payload);
      }
      
      const res = await fetch(`http://localhost:8000${endpoint}`, options);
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
      {/* Main Calendar View */}
      <div className="flex-1 flex flex-col">
        <div className="p-6 border-b border-gray-200 bg-white flex justify-between items-center shadow-sm">
          <h1 className="text-2xl font-bold text-gray-800">My Calendar</h1>
          <div className="flex space-x-2">
            <button className="px-4 py-2 bg-white border border-gray-300 rounded shadow-sm text-sm font-medium hover:bg-gray-50">Today</button>
            <button className="px-4 py-2 bg-white border border-gray-300 rounded shadow-sm text-sm font-medium hover:bg-gray-50">&lt;</button>
            <button className="px-4 py-2 bg-white border border-gray-300 rounded shadow-sm text-sm font-medium hover:bg-gray-50">&gt;</button>
          </div>
        </div>
        
        {/* Simple List View (Instead of complex grid for MVP) */}
        <div className="flex-1 overflow-y-auto p-6 bg-gray-50">
          {loading ? (
            <div className="text-gray-500">Loading events...</div>
          ) : error ? (
            <div className="text-gray-500">{error}</div>
          ) : events.length === 0 ? (
            <div className="text-gray-500">No events found.</div>
          ) : (
            <div className="space-y-4">
              {events.map((event) => {
                const start = new Date(event.start_time);
                const end = new Date(event.end_time);
                return (
                  <div key={event.id} className="bg-white p-4 rounded-xl shadow-sm border border-gray-100 flex items-start">
                    <div className="w-20 pt-1 text-center border-r border-gray-100 pr-4 mr-4">
                      <div className="text-xs text-gray-500 uppercase font-bold tracking-wider">{start.toLocaleDateString([], {weekday: 'short'})}</div>
                      <div className="text-2xl font-light text-gray-900">{start.getDate()}</div>
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center space-x-2 mb-1">
                        <div className={`w-3 h-3 rounded-full bg-${event.color || 'blue'}-500`}></div>
                        <h3 className="font-bold text-gray-900 text-lg">{event.title}</h3>
                      </div>
                      <div className="text-sm text-gray-600 mb-2">
                        {start.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})} - {end.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}
                      </div>
                      <div className="text-sm text-gray-700 flex items-center">
                        <span className="mr-2">📍</span> {event.location || 'No location'}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* AI Assistant Sidebar */}
      <div className="w-96 bg-white border-l border-gray-200 p-6 flex flex-col shadow-lg z-10">
        <div className="flex items-center space-x-2 mb-8">
          <div className="h-2 w-2 bg-purple-500 rounded-full animate-pulse"></div>
          <h3 className="text-xl font-bold text-gray-900">Echo Scheduler</h3>
        </div>
        
        <button
          onClick={() => triggerAI("briefing")}
          className="w-full text-left px-4 py-3 bg-purple-50 border border-purple-200 text-purple-700 rounded-xl shadow-sm hover:bg-purple-100 transition-all text-sm font-bold flex items-center group mb-8"
        >
          <span className="mr-3 text-lg group-hover:scale-110 transition-transform">🌅</span> Get Morning Briefing
        </button>

        <div className="mb-6">
          <label className="block text-sm font-semibold text-gray-700 mb-2">Ask Echo to schedule or find time:</label>
          <textarea
            value={intentInput}
            onChange={(e) => setIntentInput(e.target.value)}
            placeholder="e.g. Find 30 mins tomorrow for a sync with Sarah..."
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-purple-500 focus:border-transparent resize-none h-24 mb-3"
          ></textarea>
          <div className="flex space-x-2">
            <button
              onClick={() => triggerAI("free-time")}
              className="flex-1 py-2 bg-white border border-gray-300 rounded-lg shadow-sm hover:bg-gray-50 font-medium text-sm text-gray-700"
            >
              Find Time
            </button>
            <button
              onClick={() => triggerAI("schedule")}
              className="flex-1 py-2 bg-gray-900 text-white rounded-lg shadow-sm hover:bg-gray-800 font-medium text-sm"
            >
              Schedule It
            </button>
          </div>
        </div>

        {/* AI Results Area */}
        <div className="flex-1 bg-gray-50 border border-gray-200 rounded-xl p-4 overflow-y-auto shadow-inner">
          {aiLoading ? (
            <div className="flex flex-col items-center justify-center h-full text-gray-400 space-y-3">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-purple-500"></div>
              <span className="text-sm font-medium animate-pulse">Thinking...</span>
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
              <span className="text-3xl mb-2 opacity-50">🤖</span>
              <span className="text-sm font-medium">I can manage your calendar automatically.</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
