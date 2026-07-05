"use client";

import { motion } from "framer-motion";
import { Play, Plus, Settings2, GitMerge, Clock, FileJson } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";

const workflows = [
  { id: 1, name: "Daily Standup Briefing", trigger: "Schedule (9:00 AM)", steps: 4, status: "active" },
  { id: 2, name: "Process Email Invoices", trigger: "Webhook", steps: 3, status: "active" },
  { id: 3, name: "GitHub PR Reviewer", trigger: "Event (Push)", steps: 6, status: "paused" },
];

export default function AutomationPage() {
  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8">
      <div className="flex items-center justify-between">
        <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }}>
          <h1 className="text-4xl font-bold tracking-tight text-white mb-2 text-glow">
            Automation Workflows
          </h1>
          <p className="text-white/60">Manage reactive and scheduled AI task chains.</p>
        </motion.div>
        
        <motion.button 
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className="flex items-center gap-2 bg-jarvis-blue text-white px-5 py-2.5 rounded-xl font-medium shadow-[0_0_20px_rgba(56,189,248,0.4)] hover:bg-blue-400 transition-colors"
        >
          <Plus className="w-5 h-5" />
          New Workflow
        </motion.button>
      </div>

      <div className="grid gap-4">
        {workflows.map((wf, i) => (
          <GlassCard key={wf.id} delay={i * 0.1} className="flex items-center justify-between p-4 group">
            <div className="flex items-center gap-6">
              <div className="flex items-center justify-center w-12 h-12 rounded-xl bg-white/5 border border-white/10 group-hover:border-jarvis-blue/50 transition-colors">
                <GitMerge className="w-6 h-6 text-white/70 group-hover:text-jarvis-blue" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-white">{wf.name}</h3>
                <div className="flex items-center gap-4 text-sm text-white/40 mt-1">
                  <span className="flex items-center gap-1"><Clock className="w-3.5 h-3.5" /> {wf.trigger}</span>
                  <span className="flex items-center gap-1"><FileJson className="w-3.5 h-3.5" /> {wf.steps} Steps</span>
                </div>
              </div>
            </div>
            
            <div className="flex items-center gap-3">
              <div className={`px-3 py-1 rounded-full text-xs font-medium border ${
                wf.status === 'active' ? 'bg-green-500/10 text-green-400 border-green-500/20' : 'bg-orange-500/10 text-orange-400 border-orange-500/20'
              }`}>
                {wf.status.toUpperCase()}
              </div>
              <button className="p-2 text-white/40 hover:text-white hover:bg-white/10 rounded-lg transition-colors">
                <Settings2 className="w-5 h-5" />
              </button>
              <button className="p-2 text-white/40 hover:text-jarvis-blue hover:bg-jarvis-blue/10 rounded-lg transition-colors">
                <Play className="w-5 h-5 ml-0.5" />
              </button>
            </div>
          </GlassCard>
        ))}
      </div>

      {/* Visual Workflow Builder Placeholder */}
      <GlassCard delay={0.4} className="h-80 flex flex-col items-center justify-center border-dashed">
        <GitMerge className="w-12 h-12 text-white/20 mb-4" />
        <h3 className="text-xl font-medium text-white/60 mb-2">Visual Builder</h3>
        <p className="text-white/40 text-sm max-w-sm text-center">
          Select a workflow to view its node-based configuration graph.
        </p>
      </GlassCard>
    </div>
  );
}
