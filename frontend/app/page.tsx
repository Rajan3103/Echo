"use client";

import { motion } from "framer-motion";
import { GlassCard } from "@/components/ui/GlassCard";
import { Activity, Brain, Cpu, Database, Network, ShieldAlert, Users, Zap } from "lucide-react";
import { cn } from "@/lib/utils";

const stats = [
  { name: "Core Intelligence", value: "99.9%", icon: Brain, color: "text-echo-blue" },
  { name: "Memory Nodes", value: "4.2M", icon: Database, color: "text-purple-400" },
  { name: "Active Agents", value: "12", icon: Users, color: "text-green-400" },
  { name: "System Load", value: "24%", icon: Cpu, color: "text-orange-400" },
];

const activityLog = [
  { time: "10:42 AM", event: "Analyzed code repository 'Echo'", type: "info" },
  { time: "10:38 AM", event: "Optimized vector embeddings", type: "success" },
  { time: "10:15 AM", event: "Detected unusual API latency", type: "warning" },
  { time: "09:00 AM", event: "System boot sequence completed", type: "info" },
];

export default function Dashboard() {
  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8 pb-32">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center justify-between"
      >
        <div>
          <h1 className="text-4xl font-bold tracking-tight text-white mb-2 text-glow">
            System Overview
          </h1>
          <p className="text-white/60">
            Echo Core OS v1.0.0 is running optimally.
          </p>
        </div>
        <div className="flex items-center gap-3 bg-white/5 backdrop-blur-md px-4 py-2 rounded-full border border-white/10">
          <span className="w-2.5 h-2.5 rounded-full bg-green-500 shadow-[0_0_10px_#22c55e] animate-pulse" />
          <span className="text-sm font-medium text-white/80">All Systems Nominal</span>
        </div>
      </motion.div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {stats.map((stat, i) => (
          <GlassCard key={stat.name} delay={i * 0.1} glow>
            <div className="flex items-start justify-between">
              <div>
                <p className="text-sm font-medium text-white/50 mb-1">{stat.name}</p>
                <h3 className="text-3xl font-bold text-white">{stat.value}</h3>
              </div>
              <div className={`p-3 rounded-xl bg-white/5 ${stat.color}`}>
                <stat.icon className="w-6 h-6" />
              </div>
            </div>
          </GlassCard>
        ))}
      </div>

      {/* Main Content Area */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Left Column - Neural Network Status */}
        <div className="lg:col-span-2 space-y-6">
          <GlassCard delay={0.4} className="h-96 flex flex-col">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-lg font-semibold text-white flex items-center gap-2">
                <Network className="w-5 h-5 text-echo-blue" />
                Neural Processing Activity
              </h3>
              <div className="text-xs text-white/40 font-mono">Live Feed</div>
            </div>
            
            <div className="flex-1 relative flex items-center justify-center border border-white/5 rounded-xl bg-black/20 overflow-hidden group">
              {/* Abstract visualization of a neural network or activity */}
              <div className="absolute inset-0 opacity-20 group-hover:opacity-40 transition-opacity duration-1000 bg-[radial-gradient(ellipse_at_center,_var(--tw-gradient-stops))] from-echo-blue/40 via-transparent to-transparent" />
              
              <div className="relative z-10 text-center">
                <Activity className="w-16 h-16 text-echo-blue/50 mx-auto mb-4 animate-pulse-glow" />
                <p className="text-white/40 text-sm font-mono tracking-widest">AWAITING INPUT_STREAM</p>
              </div>

              {/* Decorative grid lines */}
              <div className="absolute inset-0" style={{
                backgroundImage: `linear-gradient(rgba(255,255,255,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.03) 1px, transparent 1px)`,
                backgroundSize: '30px 30px'
              }} />
            </div>
          </GlassCard>

          <div className="grid grid-cols-2 gap-6">
            <GlassCard delay={0.5}>
               <h3 className="text-sm font-medium text-white/50 mb-4 flex items-center gap-2">
                 <Zap className="w-4 h-4 text-yellow-400" />
                 Active Automations
               </h3>
               <div className="text-2xl font-bold text-white mb-2">8 Running</div>
               <p className="text-xs text-white/40">3 completed in last hour</p>
            </GlassCard>
            <GlassCard delay={0.6}>
               <h3 className="text-sm font-medium text-white/50 mb-4 flex items-center gap-2">
                 <ShieldAlert className="w-4 h-4 text-orange-400" />
                 Security Events
               </h3>
               <div className="text-2xl font-bold text-white mb-2">0 Alerts</div>
               <p className="text-xs text-white/40">Firewall status: Active</p>
            </GlassCard>
          </div>
        </div>

        {/* Right Column - Activity Log */}
        <div className="space-y-6">
          <GlassCard delay={0.5} className="h-full">
            <h3 className="text-lg font-semibold text-white mb-6">Recent Operations</h3>
            <div className="space-y-6 relative before:absolute before:inset-0 before:ml-2.5 before:-translate-x-px md:before:mx-auto md:before:translate-x-0 before:h-full before:w-0.5 before:bg-gradient-to-b before:from-transparent before:via-white/10 before:to-transparent">
              {activityLog.map((log, i) => (
                <div key={i} className="relative flex items-center justify-between md:justify-normal md:odd:flex-row-reverse group is-active">
                  <div className="flex items-center justify-center w-5 h-5 rounded-full border border-white/20 bg-echo-darker text-echo-blue/50 shadow shrink-0 md:order-1 md:group-odd:-translate-x-1/2 md:group-even:translate-x-1/2">
                    <div className={cn(
                      "w-2 h-2 rounded-full",
                      log.type === "info" ? "bg-echo-blue" :
                      log.type === "success" ? "bg-green-500" :
                      "bg-orange-500"
                    )} />
                  </div>
                  <div className="w-[calc(100%-2.5rem)] md:w-[calc(50%-1.25rem)] p-4 rounded-xl bg-white/5 border border-white/5 shadow-md">
                    <div className="flex items-center justify-between mb-1">
                      <div className="text-xs font-mono text-white/40">{log.time}</div>
                    </div>
                    <div className="text-sm text-white/80">{log.event}</div>
                  </div>
                </div>
              ))}
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
