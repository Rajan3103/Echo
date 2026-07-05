"use client";

import { motion } from "framer-motion";
import { Camera, Focus, ScanLine, Maximize, AlertCircle } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";

export default function VisionPage() {
  return (
    <div className="h-screen flex flex-col p-6 max-w-7xl mx-auto w-full">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white text-glow">
            Vision Analysis
          </h1>
          <p className="text-sm text-white/50">Real-time object detection and scene understanding.</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
          <span className="text-xs font-mono text-red-500">LIVE FEED</span>
        </div>
      </div>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-6 min-h-0">
        {/* Main Camera View */}
        <div className="lg:col-span-3 relative rounded-2xl overflow-hidden border border-white/10 bg-black flex items-center justify-center group">
          {/* Simulated Camera Feed Background */}
          <div className="absolute inset-0 bg-zinc-900 opacity-50" />
          
          <Camera className="w-16 h-16 text-white/10 absolute" />

          {/* HUD Overlay */}
          <div className="absolute inset-4 border border-jarvis-blue/30 rounded-xl pointer-events-none">
            {/* Corner Markers */}
            <div className="absolute top-0 left-0 w-8 h-8 border-t-2 border-l-2 border-jarvis-blue" />
            <div className="absolute top-0 right-0 w-8 h-8 border-t-2 border-r-2 border-jarvis-blue" />
            <div className="absolute bottom-0 left-0 w-8 h-8 border-b-2 border-l-2 border-jarvis-blue" />
            <div className="absolute bottom-0 right-0 w-8 h-8 border-b-2 border-r-2 border-jarvis-blue" />
            
            {/* Scanning Line */}
            <motion.div 
              animate={{ y: ["0%", "100%", "0%"] }}
              transition={{ duration: 4, repeat: Infinity, ease: "linear" }}
              className="absolute left-0 right-0 h-0.5 bg-jarvis-blue/50 shadow-[0_0_10px_#38bdf8]"
            />
          </div>

          {/* Detected Object Bounding Box Placeholder */}
          <motion.div 
            initial={{ opacity: 0, scale: 1.1 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 1 }}
            className="absolute top-1/4 left-1/4 w-1/3 h-1/3 border border-green-400 bg-green-400/10 pointer-events-none"
          >
            <div className="absolute -top-6 left-0 bg-green-400 text-black text-[10px] font-mono px-2 py-1 font-bold">
              LAPTOP [0.98]
            </div>
          </motion.div>

          <div className="absolute bottom-4 right-4 flex gap-2">
            <button className="p-2 bg-black/50 backdrop-blur-md rounded-lg text-white/70 hover:text-white border border-white/10">
              <Maximize className="w-5 h-5" />
            </button>
            <button className="p-2 bg-black/50 backdrop-blur-md rounded-lg text-white/70 hover:text-white border border-white/10">
              <Focus className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Analysis Sidebar */}
        <div className="flex flex-col gap-4 overflow-y-auto hide-scrollbar">
          <GlassCard className="p-4">
            <h3 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
              <ScanLine className="w-4 h-4 text-jarvis-blue" />
              Detected Objects
            </h3>
            <div className="space-y-3">
              <div className="flex justify-between items-center text-sm">
                <span className="text-white/80">Laptop</span>
                <span className="text-green-400 font-mono">98%</span>
              </div>
              <div className="flex justify-between items-center text-sm">
                <span className="text-white/80">Coffee Mug</span>
                <span className="text-green-400 font-mono">92%</span>
              </div>
              <div className="flex justify-between items-center text-sm">
                <span className="text-white/80">Person</span>
                <span className="text-orange-400 font-mono">75%</span>
              </div>
            </div>
          </GlassCard>

          <GlassCard className="p-4 flex-1">
            <h3 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-jarvis-blue" />
              Scene Context
            </h3>
            <p className="text-sm text-white/60 leading-relaxed">
              Indoor environment. Workstation setup detected. A person is sitting at a desk with a laptop and a coffee mug. Lighting is adequate. No immediate anomalies detected.
            </p>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
