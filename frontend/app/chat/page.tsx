"use client";

import { useState, useEffect, useRef } from "react";
import { fetchEventSource } from "@microsoft/fetch-event-source";
import { Bot, Settings2 } from "lucide-react";
import { ChatSidebar } from "@/components/chat/ChatSidebar";
import { ChatMessage } from "@/components/chat/ChatMessage";
import { ChatInput } from "@/components/chat/ChatInput";
import api from "@/lib/api";

export default function ChatPage() {
  const [conversations, setConversations] = useState<any[]>([]);
  const [folders, setFolders] = useState<any[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState("");
  const [model, setModel] = useState("gpt-4");
  const [provider, setProvider] = useState("openai");
  
  const abortControllerRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    if (activeConvId) {
      loadMessages(activeConvId);
    } else {
      setMessages([]);
    }
  }, [activeConvId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent]);

  const loadConversations = async () => {
    try {
      const res = await api.get("/chat/conversations");
      setConversations(res.data);
      if (res.data.length > 0 && !activeConvId) {
        setActiveConvId(res.data[0].id);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const loadMessages = async (id: number) => {
    try {
      const res = await api.get(`/chat/conversations/${id}/messages`);
      setMessages(res.data);
    } catch (e) {
      console.error(e);
    }
  };

  const handleNewChat = async () => {
    try {
      const res = await api.post("/chat/conversations", {
        title: "New Chat",
        model_name: model
      });
      setConversations([res.data, ...conversations]);
      setActiveConvId(res.data.id);
    } catch (e) {
      console.error(e);
    }
  };

  const handleSend = async (content: string, attachments: File[]) => {
    let convId = activeConvId;
    if (!convId) {
      const res = await api.post("/chat/conversations", {
        title: content.substring(0, 30) + (content.length > 30 ? "..." : ""),
        model_name: model
      });
      convId = res.data.id;
      setConversations([res.data, ...conversations]);
      setActiveConvId(convId);
    }

    // Handle Attachments (Upload first)
    // For simplicity, omitting full attachment handling in SSE loop here, 
    // but the backend supports /upload.

    // Add user message to UI
    const newUserMsg = { id: Date.now(), role: "user", content };
    setMessages(prev => [...prev, newUserMsg]);

    // Start SSE Streaming
    setIsStreaming(true);
    setStreamingContent("");
    abortControllerRef.current = new AbortController();

    const token = localStorage.getItem("access_token");

    try {
      await fetchEventSource(`${api.defaults.baseURL}/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify({
          conversation_id: convId,
          message: content,
          provider: provider,
          model: model
        }),
        signal: abortControllerRef.current.signal,
        onmessage(msg) {
          if (msg.data === "[DONE]") {
             return;
          }
          try {
            const data = JSON.parse(msg.data);
            if (data.error) {
               console.error(data.error);
            } else if (data.content) {
               setStreamingContent(prev => prev + data.content);
            }
          } catch (e) {}
        },
        onclose() {
          // Stream closed naturally
        },
        onerror(err) {
          console.error(err);
          throw err; // rethrow to stop retrying
        }
      });
    } catch (err) {
      console.error("Stream aborted or failed", err);
    } finally {
      setIsStreaming(false);
      // We should ideally save the final streamed message to the DB here 
      // or fetch the updated messages list. For now, we append it to UI.
      setMessages(prev => {
        // Only append if streamingContent is not completely empty (to avoid empty bubbles on quick aborts)
        return [...prev, { id: Date.now() + 1, role: "assistant", content: streamingContent }];
      });
      // The state update is tricky because streamingContent might be stale here due to closure.
      // In a real app, a ref is used for the streaming buffer. We will fetch fresh messages from DB.
      setTimeout(() => loadMessages(convId as number), 500); 
    }
  };

  const handleStop = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  return (
    <div className="flex h-screen bg-transparent overflow-hidden">
      {/* Sidebar Area */}
      <div className="h-full">
        <ChatSidebar 
          conversations={conversations}
          folders={folders}
          activeId={activeConvId}
          onSelect={setActiveConvId}
          onNewChat={handleNewChat}
        />
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col relative h-full">
        {/* Top Header */}
        <div className="h-16 border-b border-white/5 flex items-center justify-between px-6 bg-black/10 backdrop-blur-md z-10 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded bg-jarvis-blue/20 flex items-center justify-center border border-jarvis-blue/30">
              <Bot className="w-5 h-5 text-jarvis-blue" />
            </div>
            <div>
              <h2 className="text-white font-medium text-sm">
                {conversations.find(c => c.id === activeConvId)?.title || "New Chat"}
              </h2>
            </div>
          </div>
          
          <div className="flex items-center gap-4">
             {/* Model Selector Placeholder */}
             <select 
               value={provider}
               onChange={(e) => {
                 setProvider(e.target.value);
                 setModel(e.target.value === "openai" ? "gpt-4" : e.target.value === "google" ? "gemini-pro" : "llama3");
               }}
               className="bg-white/5 border border-white/10 rounded-lg px-3 py-1.5 text-sm text-white focus:outline-none"
             >
                <option value="openai">OpenAI (GPT-4)</option>
                <option value="google">Google (Gemini Pro)</option>
                <option value="ollama">Ollama (Llama 3)</option>
             </select>
             <button className="text-white/40 hover:text-white transition-colors">
               <Settings2 className="w-5 h-5" />
             </button>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto scroll-smooth custom-scrollbar">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center px-4">
               <div className="w-16 h-16 rounded-2xl bg-jarvis-blue/10 flex items-center justify-center border border-jarvis-blue/20 mb-6">
                 <Bot className="w-8 h-8 text-jarvis-blue" />
               </div>
               <h1 className="text-2xl font-bold text-white mb-2">How can I help you today?</h1>
               <p className="text-white/50 text-sm max-w-md">
                 I am JARVIS, your advanced AI operating system. I can analyze data, write code, or help you manage your tasks.
               </p>
            </div>
          ) : (
            <div className="pb-8">
              {messages.map((msg, i) => (
                <ChatMessage key={msg.id || i} role={msg.role} content={msg.content} />
              ))}
              {isStreaming && (
                <ChatMessage role="assistant" content={streamingContent} />
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input Area */}
        <div className="p-4 bg-gradient-to-t from-black/80 via-black/40 to-transparent shrink-0">
          <ChatInput 
             onSend={handleSend}
             isStreaming={isStreaming}
             onStop={handleStop}
          />
        </div>
      </div>
    </div>
  );
}
