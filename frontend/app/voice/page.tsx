"use client";

import { motion } from "framer-motion";
import { Mic, MicOff, Settings, Volume2 } from "lucide-react";
import { useState } from "react";

export default function VoicePage() {
  const [isListening, setIsListening] = useState(false);

  return (
    <div className="h-screen flex flex-col items-center justify-center p-8 relative overflow-hidden">
      {/* Decorative background circles */}
      <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
        <motion.div 
          animate={{ scale: isListening ? [1, 1.2, 1] : 1, opacity: isListening ? [0.1, 0.3, 0.1] : 0.1 }}
          transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
          className="w-[600px] h-[600px] rounded-full border border-jarvis-blue/20"
        />
        <motion.div 
          animate={{ scale: isListening ? [1, 1.5, 1] : 1, opacity: isListening ? [0.05, 0.15, 0.05] : 0.05 }}
          transition={{ duration: 3, repeat: Infinity, ease: "easeInOut", delay: 0.2 }}
          className="w-[800px] h-[800px] rounded-full border border-jarvis-blue/20 absolute"
        />
      </div>

      <div className="relative z-10 text-center space-y-12">
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
           <h1 className="text-3xl font-light tracking-wider text-white/50 mb-2">VOICE INTERFACE</h1>
           <p className="text-jarvis-blue font-mono">{isListening ? "LISTENING..." : "STANDBY"}</p>
        </motion.div>

        {/* Microphone Button */}
        <button 
          onClick={() => setIsListening(!isListening)}
          className={`relative w-32 h-32 rounded-full flex items-center justify-center transition-all duration-500 ${
            isListening 
              ? "bg-jarvis-blue/20 border border-jarvis-blue shadow-[0_0_50px_rgba(56,189,248,0.5)]" 
              : "bg-white/5 border border-white/10 hover:border-jarvis-blue/50 hover:bg-white/10"
          }`}
        >
          {isListening && (
            <motion.div 
              animate={{ scale: [1, 1.5], opacity: [0.5, 0] }}
              transition={{ duration: 1.5, repeat: Infinity, ease: "easeOut" }}
              className="absolute inset-0 bg-jarvis-blue rounded-full"
            />
          )}
          {isListening ? (
             <Mic className="w-12 h-12 text-jarvis-blue relative z-10" />
          ) : (
             <MicOff className="w-12 h-12 text-white/40 relative z-10" />
          )}
        </button>

        {/* Transcription Placeholder */}
        <div className="h-24 max-w-xl mx-auto flex items-center justify-center">
          {isListening ? (
            <motion.p 
              initial={{ opacity: 0 }} animate={{ opacity: 1 }}
              className="text-xl text-white/80 font-light"
            >
              "Jarvis, run a diagnostic on the main server..."
            </motion.p>
          ) : (
            <p className="text-white/30 font-light">Tap the microphone to speak</p>
          )}
        </div>
      </div>

      {/* Controls */}
      <div className="absolute bottom-12 flex items-center gap-4">
        <button className="p-4 rounded-full bg-white/5 border border-white/10 text-white/50 hover:text-white transition-colors">
          <Volume2 className="w-5 h-5" />
        </button>
        <button className="p-4 rounded-full bg-white/5 border border-white/10 text-white/50 hover:text-white transition-colors">
          <Settings className="w-5 h-5" />
        </button>
      </div>
    </div>
  );
}
