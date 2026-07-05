"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Search, Command, ArrowRight, Settings, Bot, Zap, Brain, MessageSquare, LayoutDashboard, Mic, Eye, Box } from "lucide-react";
import { useRouter } from "next/navigation";

const commands = [
  { id: "dashboard", name: "Go to Dashboard", icon: LayoutDashboard, path: "/" },
  { id: "chat", name: "New Chat", icon: MessageSquare, path: "/chat" },
  { id: "memory", name: "Search Memory", icon: Brain, path: "/memory" },
  { id: "automation", name: "Create Automation", icon: Zap, path: "/automation" },
  { id: "agents", name: "Manage Agents", icon: Bot, path: "/agents" },
  { id: "voice", name: "Start Voice Mode", icon: Mic, path: "/voice" },
  { id: "vision", name: "Start Vision Mode", icon: Eye, path: "/vision" },
  { id: "plugins", name: "Browse Plugins", icon: Box, path: "/plugins" },
  { id: "settings", name: "System Settings", icon: Settings, path: "/settings" },
];

export function CommandPalette() {
  const [isOpen, setIsOpen] = useState(false);
  const [search, setSearch] = useState("");
  const router = useRouter();

  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setIsOpen((open) => !open);
      }
      if (e.key === "Escape") setIsOpen(false);
    };

    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, []);

  const filteredCommands = commands.filter(cmd => 
    cmd.name.toLowerCase().includes(search.toLowerCase())
  );

  const executeCommand = (path: string) => {
    router.push(path);
    setIsOpen(false);
    setSearch("");
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setIsOpen(false)}
            className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm"
          />

          {/* Palette */}
          <div className="fixed inset-0 z-50 flex items-start justify-center pt-[15vh] pointer-events-none">
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: -20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: -20 }}
              transition={{ duration: 0.2, ease: "easeOut" }}
              className="w-full max-w-2xl bg-jarvis-dark/90 backdrop-blur-2xl border border-white/10 rounded-2xl shadow-[0_0_50px_rgba(56,189,248,0.1)] overflow-hidden pointer-events-auto flex flex-col"
            >
              {/* Search Input */}
              <div className="flex items-center px-4 border-b border-white/10">
                <Search className="w-5 h-5 text-jarvis-blue mr-3" />
                <input
                  type="text"
                  placeholder="Ask JARVIS or type a command..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  autoFocus
                  className="flex-1 h-16 bg-transparent border-none outline-none text-lg text-white placeholder:text-white/30"
                />
                <div className="flex items-center space-x-1 bg-white/5 rounded-md px-2 py-1 text-xs text-white/40">
                  <Command className="w-3 h-3" />
                  <span>K</span>
                </div>
              </div>

              {/* Results */}
              <div className="max-h-[60vh] overflow-y-auto p-2 hide-scrollbar">
                {filteredCommands.length === 0 ? (
                  <div className="py-14 text-center text-white/40">
                    No results found. Press Enter to ask JARVIS.
                  </div>
                ) : (
                  <div className="flex flex-col gap-1">
                    {filteredCommands.map((cmd, idx) => (
                      <button
                        key={cmd.id}
                        onClick={() => executeCommand(cmd.path)}
                        className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-white/5 group transition-colors text-left"
                      >
                        <div className="flex items-center gap-3">
                          <div className="p-2 rounded-lg bg-white/5 group-hover:bg-jarvis-blue/10 group-hover:text-jarvis-blue text-white/60 transition-colors">
                            <cmd.icon className="w-5 h-5" />
                          </div>
                          <span className="text-white/80 group-hover:text-white transition-colors">{cmd.name}</span>
                        </div>
                        <ArrowRight className="w-4 h-4 text-white/20 group-hover:text-jarvis-blue opacity-0 group-hover:opacity-100 transition-all -translate-x-2 group-hover:translate-x-0" />
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </motion.div>
          </div>
        </>
      )}
    </AnimatePresence>
  );
}
