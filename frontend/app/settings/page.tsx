"use client";

import { motion } from "framer-motion";
import { Key, Monitor, Shield, Database } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";

const tabs = [
  { id: "general", name: "General", icon: Monitor },
  { id: "api-keys", name: "API Keys", icon: Key },
  { id: "security", name: "Security", icon: Shield },
  { id: "database", name: "Database", icon: Database },
];

export default function SettingsPage() {
  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-4xl font-bold tracking-tight text-white mb-2 text-glow">
          System Settings
        </h1>
        <p className="text-white/60">Configure JARVIS AI core parameters and integrations.</p>
      </motion.div>

      <div className="flex flex-col md:flex-row gap-8">
        {/* Settings Navigation */}
        <div className="w-full md:w-64 space-y-2">
          {tabs.map((tab, i) => (
            <motion.button
              key={tab.id}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.1 }}
              className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl transition-all ${
                i === 0 ? "bg-white/10 text-white border border-white/10" : "text-white/50 hover:bg-white/5 hover:text-white"
              }`}
            >
              <tab.icon className="w-5 h-5" />
              <span className="font-medium">{tab.name}</span>
            </motion.button>
          ))}
        </div>

        {/* Settings Content */}
        <div className="flex-1 space-y-6">
          <GlassCard delay={0.2}>
            <h3 className="text-xl font-semibold text-white mb-6">General Configuration</h3>
            
            <div className="space-y-6">
              <div className="space-y-2">
                <label className="text-sm font-medium text-white/70">System Name</label>
                <input 
                  type="text" 
                  defaultValue="JARVIS Core" 
                  className="w-full bg-black/20 border border-white/10 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:border-jarvis-blue/50"
                />
              </div>

              <div className="space-y-2">
                <label className="text-sm font-medium text-white/70">Default LLM Provider</label>
                <select className="w-full bg-black/20 border border-white/10 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:border-jarvis-blue/50 appearance-none">
                  <option>OpenAI (GPT-4)</option>
                  <option>Google (Gemini Pro)</option>
                  <option>Local (Ollama)</option>
                </select>
              </div>

              <div className="flex items-center justify-between pt-4 border-t border-white/5">
                <div>
                  <h4 className="font-medium text-white">Debug Mode</h4>
                  <p className="text-sm text-white/50">Enable verbose system logging</p>
                </div>
                <div className="w-12 h-6 bg-jarvis-blue/20 rounded-full relative cursor-pointer border border-jarvis-blue/50">
                   <div className="absolute left-6 top-1 w-4 h-4 bg-jarvis-blue rounded-full shadow-[0_0_10px_#38bdf8]" />
                </div>
              </div>
            </div>
            
            <div className="mt-8 flex justify-end">
              <button className="bg-jarvis-blue text-white px-6 py-2 rounded-lg font-medium hover:bg-blue-400 transition-colors">
                Save Changes
              </button>
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
