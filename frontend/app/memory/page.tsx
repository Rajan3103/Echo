"use client";

import { useState, useEffect } from "react";
import { Brain, Search, Plus, Trash2, Network } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";
import { AddMemoryModal } from "@/components/memory/AddMemoryModal";
import api from "@/lib/api";
import { formatDistanceToNow } from "date-fns";

export default function MemoryPage() {
  const [memories, setMemories] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [activeCategory, setActiveCategory] = useState<string>("all");

  const categories = ["all", "preferences", "people", "projects", "tasks", "goals", "documents"];

  const fetchMemories = async () => {
    try {
      const url = activeCategory === "all" ? "/memory/" : `/memory/?category=${activeCategory}`;
      const res = await api.get(url);
      setMemories(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchMemories();
  }, [activeCategory]);

  const handleDelete = async (id: number) => {
    try {
      await api.delete(`/memory/${id}`);
      fetchMemories();
    } catch (err) {
      console.error(err);
    }
  };

  // Filter by local search
  const filteredMemories = memories.filter(m => 
    m.content.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="p-8 max-w-7xl mx-auto h-screen flex flex-col">
      <div className="flex items-center justify-between mb-8 shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-xl bg-purple-500/20 flex items-center justify-center border border-purple-500/30">
            <Brain className="w-6 h-6 text-purple-400" />
          </div>
          <div>
            <h1 className="text-3xl font-bold text-white text-glow">Memory Core</h1>
            <p className="text-white/50">Semantic & Episodic Vector Storage</p>
          </div>
        </div>
        
        <button 
          onClick={() => setIsModalOpen(true)}
          className="bg-purple-500 hover:bg-purple-400 text-white rounded-xl px-4 py-2 flex items-center gap-2 transition-colors shadow-[0_0_15px_rgba(168,85,247,0.3)]"
        >
          <Plus className="w-5 h-5" />
          Teach JARVIS
        </button>
      </div>

      {/* Network Visualization Placeholder */}
      <GlassCard className="h-48 mb-8 shrink-0 flex flex-col items-center justify-center relative overflow-hidden group">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,_var(--tw-gradient-stops))] from-purple-500/10 via-transparent to-transparent opacity-50"></div>
        <Network className="w-12 h-12 text-purple-400/50 mb-2 group-hover:scale-110 transition-transform duration-500" />
        <p className="text-white/40 text-sm">3D Vector Mapping Offline</p>
      </GlassCard>

      {/* Filters & Search */}
      <div className="flex flex-col md:flex-row gap-4 mb-6 shrink-0">
        <div className="flex-1 relative">
          <Search className="w-5 h-5 absolute left-3 top-1/2 -translate-y-1/2 text-white/40" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search memories..."
            className="w-full bg-white/5 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-white placeholder:text-white/40 focus:outline-none focus:border-purple-500/50"
          />
        </div>
        <div className="flex overflow-x-auto gap-2 pb-2 custom-scrollbar">
          {categories.map(cat => (
            <button
              key={cat}
              onClick={() => setActiveCategory(cat)}
              className={`px-4 py-2 rounded-lg text-sm whitespace-nowrap capitalize transition-colors ${
                activeCategory === cat 
                  ? "bg-purple-500/20 text-purple-300 border border-purple-500/30" 
                  : "bg-white/5 text-white/60 border border-white/5 hover:bg-white/10"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {/* Memory Feed */}
      <div className="flex-1 overflow-y-auto custom-scrollbar -mx-2 px-2">
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 pb-8">
          {filteredMemories.map((memory) => (
            <GlassCard key={memory.id} className="p-5 flex flex-col group relative">
              <div className="flex justify-between items-start mb-3">
                <span className="text-xs font-semibold px-2 py-1 rounded-md bg-white/10 text-white/70 uppercase tracking-wider">
                  {memory.memory_type}
                </span>
                <button 
                  onClick={() => handleDelete(memory.id)}
                  className="opacity-0 group-hover:opacity-100 p-1.5 hover:bg-red-500/20 text-red-400 rounded-md transition-all"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
              <p className="text-white/90 text-sm leading-relaxed flex-1">
                {memory.content}
              </p>
              <div className="mt-4 pt-4 border-t border-white/10 flex justify-between items-center text-xs text-white/40">
                <span className="capitalize">{memory.category}</span>
                <span>{formatDistanceToNow(new Date(memory.created_at))} ago</span>
              </div>
            </GlassCard>
          ))}
          {filteredMemories.length === 0 && (
            <div className="col-span-full text-center py-12 text-white/40">
              No memories found in this category.
            </div>
          )}
        </div>
      </div>

      <AddMemoryModal 
        isOpen={isModalOpen} 
        onClose={() => setIsModalOpen(false)} 
        onSuccess={fetchMemories} 
      />
    </div>
  );
}
