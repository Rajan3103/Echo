"use client";

import { motion } from "framer-motion";
import { Bot, Terminal, Code, Cpu, Activity, Settings } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";

const agents = [
  { id: "core", name: "JARVIS Core", role: "Orchestrator", status: "online", load: "12%", icon: Cpu },
  { id: "dev", name: "DevX Agent", role: "Code Generator", status: "online", load: "45%", icon: Code },
  { id: "sys", name: "SysAdmin", role: "Infrastructure", status: "standby", load: "0%", icon: Terminal },
  { id: "research", name: "DeepSearch", role: "Data Analyst", status: "busy", load: "89%", icon: Activity },
];

export default function AgentsPage() {
  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-4xl font-bold tracking-tight text-white mb-2 text-glow">
          Autonomous Agents
        </h1>
        <p className="text-white/60">Monitor and configure specialized AI sub-systems.</p>
      </motion.div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {agents.map((agent, i) => (
          <GlassCard key={agent.id} delay={i * 0.1} glow className="flex flex-col">
            <div className="flex items-start justify-between mb-6">
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-xl bg-white/5 border border-white/10 flex items-center justify-center">
                  <agent.icon className="w-6 h-6 text-jarvis-blue" />
                </div>
                <div>
                  <h3 className="text-xl font-semibold text-white">{agent.name}</h3>
                  <p className="text-sm text-white/50">{agent.role}</p>
                </div>
              </div>
              <button className="text-white/40 hover:text-white p-2">
                <Settings className="w-5 h-5" />
              </button>
            </div>
            
            <div className="mt-auto grid grid-cols-2 gap-4">
              <div className="bg-black/20 rounded-lg p-3 border border-white/5">
                <div className="text-xs text-white/40 mb-1 font-mono">STATUS</div>
                <div className="flex items-center gap-2">
                  <span className={`w-2 h-2 rounded-full ${
                    agent.status === 'online' ? 'bg-green-500 shadow-[0_0_8px_#22c55e]' : 
                    agent.status === 'busy' ? 'bg-orange-500 shadow-[0_0_8px_#f97316]' : 'bg-white/30'
                  }`} />
                  <span className="text-sm font-medium text-white capitalize">{agent.status}</span>
                </div>
              </div>
              <div className="bg-black/20 rounded-lg p-3 border border-white/5">
                <div className="text-xs text-white/40 mb-1 font-mono">SYS_LOAD</div>
                <div className="flex items-center gap-2">
                  <div className="flex-1 h-1.5 bg-white/10 rounded-full overflow-hidden">
                    <div 
                      className="h-full bg-jarvis-blue rounded-full" 
                      style={{ width: agent.load }} 
                    />
                  </div>
                  <span className="text-sm font-mono text-white/80">{agent.load}</span>
                </div>
              </div>
            </div>
          </GlassCard>
        ))}
      </div>
    </div>
  );
}
