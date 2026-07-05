"use client";

import { motion } from "framer-motion";
import { Box, Download, CheckCircle, ExternalLink } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";

const plugins = [
  { id: 1, name: "GitHub Integration", author: "Core Team", desc: "Read and write to GitHub repositories.", installed: true },
  { id: 2, name: "Notion Sync", author: "Community", desc: "Sync memory vectors directly with Notion pages.", installed: false },
  { id: 3, name: "Docker Manager", author: "Core Team", desc: "Control local docker containers via CLI.", installed: true },
  { id: 4, name: "Spotify Controller", author: "Community", desc: "Control music playback.", installed: false },
];

export default function PluginsPage() {
  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8">
      <div className="flex items-center justify-between">
        <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }}>
          <h1 className="text-4xl font-bold tracking-tight text-white mb-2 text-glow">
            Plugin Ecosystem
          </h1>
          <p className="text-white/60">Extend JARVIS capabilities with modular plugins.</p>
        </motion.div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {plugins.map((plugin, i) => (
          <GlassCard key={plugin.id} delay={i * 0.1} className="flex flex-col h-full">
            <div className="flex items-start justify-between mb-4">
              <div className="flex items-center gap-4">
                <div className="p-3 bg-white/5 rounded-xl border border-white/10">
                  <Box className="w-6 h-6 text-white/70" />
                </div>
                <div>
                  <h3 className="font-semibold text-white text-lg">{plugin.name}</h3>
                  <p className="text-xs text-white/40">by {plugin.author}</p>
                </div>
              </div>
              <button className="text-white/30 hover:text-white transition-colors">
                <ExternalLink className="w-4 h-4" />
              </button>
            </div>
            
            <p className="text-white/60 text-sm mb-6 flex-1">
              {plugin.desc}
            </p>
            
            <div className="mt-auto border-t border-white/5 pt-4">
              {plugin.installed ? (
                <button className="w-full flex items-center justify-center gap-2 py-2 rounded-lg bg-white/5 text-white/60 border border-white/10 cursor-default">
                  <CheckCircle className="w-4 h-4 text-green-400" />
                  Installed
                </button>
              ) : (
                <button className="w-full flex items-center justify-center gap-2 py-2 rounded-lg bg-jarvis-blue/10 text-jarvis-blue border border-jarvis-blue/20 hover:bg-jarvis-blue/20 transition-colors">
                  <Download className="w-4 h-4" />
                  Install Plugin
                </button>
              )}
            </div>
          </GlassCard>
        ))}
      </div>
    </div>
  );
}
