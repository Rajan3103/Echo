"use client";

import { motion } from "framer-motion";

export function FloatingOrb() {
  return (
    <div className="fixed bottom-8 right-8 z-50 pointer-events-none">
      <motion.div
        animate={{
          scale: [1, 1.1, 1],
          opacity: [0.5, 0.8, 0.5],
        }}
        transition={{
          duration: 4,
          repeat: Infinity,
          ease: "easeInOut",
        }}
        className="relative w-24 h-24 flex items-center justify-center"
      >
        {/* Outer Glow */}
        <div className="absolute inset-0 rounded-full bg-jarvis-blue/20 blur-xl mix-blend-screen" />
        
        {/* Middle Ring */}
        <motion.div 
          animate={{ rotate: 360 }}
          transition={{ duration: 10, repeat: Infinity, ease: "linear" }}
          className="absolute inset-2 rounded-full border border-jarvis-blue/30 border-t-jarvis-blue/80" 
        />
        
        {/* Inner Core */}
        <div className="w-8 h-8 rounded-full bg-jarvis-blue shadow-[0_0_20px_#38bdf8] animate-pulse-glow" />
      </motion.div>
    </div>
  );
}
