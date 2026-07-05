import { useState } from "react";
import { Folder, MessageSquare, Plus, Search, MoreVertical, Pin, Trash2, Edit2 } from "lucide-react";
import { formatDistanceToNow } from "date-fns";

interface ChatSidebarProps {
  conversations: any[];
  activeId: number | null;
  onSelect: (id: number) => void;
  onNewChat: () => void;
  folders: any[];
}

export function ChatSidebar({ conversations, activeId, onSelect, onNewChat, folders }: ChatSidebarProps) {
  const [search, setSearch] = useState("");

  const filtered = conversations.filter(c => c.title.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="w-80 border-r border-white/5 bg-black/20 flex flex-col h-full backdrop-blur-xl">
      <div className="p-4 flex gap-2">
        <button
          onClick={onNewChat}
          className="flex-1 bg-jarvis-blue hover:bg-blue-500 text-white rounded-xl py-2 flex items-center justify-center gap-2 transition-colors shadow-[0_0_15px_rgba(56,189,248,0.2)]"
        >
          <Plus className="w-4 h-4" />
          <span className="font-medium text-sm">New Chat</span>
        </button>
      </div>

      <div className="px-4 pb-4 border-b border-white/5">
        <div className="relative">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-white/40" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search chats..."
            className="w-full bg-white/5 border border-white/10 rounded-xl py-2 pl-9 pr-4 text-sm text-white placeholder:text-white/40 focus:outline-none focus:border-jarvis-blue/50"
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1 custom-scrollbar">
        {folders.length > 0 && (
          <div className="mb-4">
            <h3 className="px-2 text-xs font-semibold text-white/40 uppercase tracking-wider mb-2">Folders</h3>
            {folders.map(f => (
              <div key={f.id} className="flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-white/5 text-white/70 cursor-pointer">
                <Folder className="w-4 h-4" />
                <span className="text-sm truncate">{f.name}</span>
              </div>
            ))}
          </div>
        )}

        <h3 className="px-2 text-xs font-semibold text-white/40 uppercase tracking-wider mb-2 mt-4">Recent</h3>
        {filtered.map(chat => (
          <div
            key={chat.id}
            onClick={() => onSelect(chat.id)}
            className={`group flex items-center gap-3 p-2 rounded-xl cursor-pointer transition-colors ${
              activeId === chat.id ? "bg-jarvis-blue/20 border border-jarvis-blue/30" : "hover:bg-white/5 border border-transparent"
            }`}
          >
            <MessageSquare className={`w-4 h-4 shrink-0 ${activeId === chat.id ? "text-jarvis-blue" : "text-white/40"}`} />
            <div className="flex-1 min-w-0">
              <p className={`text-sm truncate ${activeId === chat.id ? "text-white" : "text-white/70"}`}>
                {chat.title}
              </p>
              <p className="text-[10px] text-white/40">
                {formatDistanceToNow(new Date(chat.updated_at), { addSuffix: true })}
              </p>
            </div>
            {chat.is_pinned && <Pin className="w-3 h-3 text-jarvis-blue shrink-0" />}
          </div>
        ))}
        {filtered.length === 0 && (
          <p className="text-center text-xs text-white/40 mt-10">No conversations found.</p>
        )}
      </div>
    </div>
  );
}
