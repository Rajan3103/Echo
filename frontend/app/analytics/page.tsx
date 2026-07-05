"use client";

import { motion } from "framer-motion";
import { GlassCard } from "@/components/ui/GlassCard";
import { Activity, Clock, Zap } from "lucide-react";

export default function AnalyticsPage() {
  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8 pb-32">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-4xl font-bold tracking-tight text-white mb-2 text-glow">
          System Analytics
        </h1>
        <p className="text-white/60">Performance metrics and token consumption.</p>
      </motion.div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <GlassCard delay={0.1}>
          <div className="flex items-center gap-3 mb-2">
            <Activity className="w-5 h-5 text-jarvis-blue" />
            <h3 className="text-sm font-medium text-white/50">Total Requests</h3>
          </div>
          <div className="text-3xl font-bold text-white">12,450</div>
          <div className="text-xs text-green-400 mt-2">+12% from last week</div>
        </GlassCard>
        
        <GlassCard delay={0.2}>
          <div className="flex items-center gap-3 mb-2">
            <Zap className="w-5 h-5 text-purple-400" />
            <h3 className="text-sm font-medium text-white/50">Tokens Processed</h3>
          </div>
          <div className="text-3xl font-bold text-white">1.2M</div>
          <div className="text-xs text-purple-400 mt-2">Avg 400/req</div>
        </GlassCard>

        <GlassCard delay={0.3}>
          <div className="flex items-center gap-3 mb-2">
            <Clock className="w-5 h-5 text-orange-400" />
            <h3 className="text-sm font-medium text-white/50">Avg Response Time</h3>
          </div>
          <div className="text-3xl font-bold text-white">840ms</div>
          <div className="text-xs text-green-400 mt-2">-40ms improvement</div>
        </GlassCard>
      </div>

      {/* Main Chart Placeholder using Framer Motion for custom animated UI */}
      <GlassCard delay={0.4} className="h-[400px] flex flex-col">
        <h3 className="text-lg font-semibold text-white mb-6">Token Usage (Last 7 Days)</h3>
        
        <div className="flex-1 flex items-end gap-2 sm:gap-4 lg:gap-8 pt-4 border-b border-white/10 pb-1">
          {[40, 70, 45, 90, 65, 80, 100].map((height, i) => (
            <div key={i} className="flex-1 flex flex-col items-center gap-2 group">
              <div className="w-full relative flex items-end justify-center h-full">
                <motion.div 
                  initial={{ height: 0 }}
                  animate={{ height: `${height}%` }}
                  transition={{ duration: 1, delay: 0.5 + (i * 0.1), ease: "easeOut" }}
                  className="w-full bg-jarvis-blue/40 rounded-t-sm border-t border-jarvis-blue relative group-hover:bg-jarvis-blue/60 transition-colors"
                >
                  {/* Tooltip on hover */}
                  <div className="absolute -top-10 left-1/2 -translate-x-1/2 bg-white/10 backdrop-blur-md px-2 py-1 rounded text-xs text-white opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none border border-white/10">
                    {height * 1000}
                  </div>
                </motion.div>
              </div>
              <span className="text-xs text-white/40 font-mono">D-{6-i}</span>
            </div>
          ))}
        </div>
      </GlassCard>
    </div>
  );
}
