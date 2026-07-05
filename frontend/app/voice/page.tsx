"use client";

import { useState, useEffect, useRef } from "react";
import { Mic, MicOff, Activity, StopCircle, Zap } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";
import api from "@/lib/api";

export default function VoicePage() {
  const [isListening, setIsListening] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [mode, setMode] = useState<"always_on" | "conversation">("always_on");
  
  const pcRef = useRef<RTCPeerConnection | null>(null);
  const localStreamRef = useRef<MediaStream | null>(null);
  const audioElementRef = useRef<HTMLAudioElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  
  // Visualizer refs
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const animationFrameRef = useRef<number>(0);

  useEffect(() => {
    return () => {
      stopSession();
    };
  }, []);

  const startSession = async () => {
    setIsConnecting(true);
    try {
      // 1. Get Microphone
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      localStreamRef.current = stream;

      // 2. Setup WebRTC Peer Connection
      const pc = new RTCPeerConnection();
      pcRef.current = pc;

      // Add local audio track to PC
      stream.getTracks().forEach((track) => {
        pc.addTrack(track, stream);
      });

      // Handle incoming audio from Echo
      pc.ontrack = (event) => {
        if (event.track.kind === "audio" && audioElementRef.current) {
          audioElementRef.current.srcObject = event.streams[0];
          audioElementRef.current.play();
          setupVisualizer(event.streams[0]);
        }
      };

      // 3. Create Offer
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);

      // 4. Send Offer to Backend
      const res = await api.post("/voice/offer", {
        sdp: pc.localDescription?.sdp,
        type: pc.localDescription?.type
      });

      // 5. Set Remote Answer
      await pc.setRemoteDescription(new RTCSessionDescription({
        sdp: res.data.sdp,
        type: res.data.type
      }));

      setIsListening(true);
    } catch (err) {
      console.error("Failed to start voice session", err);
    } finally {
      setIsConnecting(false);
    }
  };

  const stopSession = () => {
    if (pcRef.current) {
      pcRef.current.close();
      pcRef.current = null;
    }
    if (localStreamRef.current) {
      localStreamRef.current.getTracks().forEach(t => t.stop());
      localStreamRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
    }
    setIsListening(false);
    
    // Clear canvas
    const canvas = canvasRef.current;
    if (canvas) {
      const ctx = canvas.getContext("2d");
      if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
  };

  const setupVisualizer = (stream: MediaStream) => {
    if (!audioContextRef.current) {
      audioContextRef.current = new (window.AudioContext || (window as any).webkitAudioContext)();
    }
    const audioCtx = audioContextRef.current;
    const analyser = audioCtx.createAnalyser();
    analyser.fftSize = 256;
    analyserRef.current = analyser;

    const source = audioCtx.createMediaStreamSource(stream);
    source.connect(analyser);

    drawVisualizer();
  };

  const drawVisualizer = () => {
    const canvas = canvasRef.current;
    const analyser = analyserRef.current;
    if (!canvas || !analyser) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    const draw = () => {
      animationFrameRef.current = requestAnimationFrame(draw);
      analyser.getByteFrequencyData(dataArray);

      ctx.clearRect(0, 0, canvas.width, canvas.height);

      const barWidth = (canvas.width / bufferLength) * 2.5;
      let barHeight;
      let x = 0;

      for (let i = 0; i < bufferLength; i++) {
        barHeight = dataArray[i] / 2;

        const r = barHeight + (25 * (i / bufferLength));
        const g = 250 * (i / bufferLength);
        const b = 250;

        ctx.fillStyle = `rgb(${r},${g},${b})`;
        ctx.fillRect(x, canvas.height - barHeight, barWidth, barHeight);

        x += barWidth + 1;
      }
    };
    draw();
  };

  return (
    <div className="p-8 max-w-7xl mx-auto h-screen flex flex-col items-center justify-center relative">
      <audio ref={audioElementRef} style={{ display: "none" }} />

      <div className="text-center mb-12">
        <h1 className="text-4xl font-bold text-white text-glow mb-4">Voice Core</h1>
        <p className="text-white/50 text-lg">Real-time ultra low-latency WebRTC streaming</p>
      </div>

      <GlassCard className="w-full max-w-2xl p-12 flex flex-col items-center relative overflow-hidden">
        {/* Visualizer Canvas */}
        <canvas 
          ref={canvasRef} 
          width={600} 
          height={200} 
          className="w-full h-48 mb-12 rounded-xl opacity-80"
        />

        {/* Controls */}
        <div className="flex items-center gap-6 z-10">
          <button
            onClick={isListening ? stopSession : startSession}
            disabled={isConnecting}
            className={`w-20 h-20 rounded-full flex items-center justify-center transition-all ${
              isListening 
                ? "bg-red-500 hover:bg-red-600 shadow-[0_0_30px_rgba(239,68,68,0.5)]" 
                : "bg-echo-blue hover:bg-blue-500 shadow-[0_0_30px_rgba(59,130,246,0.5)]"
            }`}
          >
            {isConnecting ? (
              <Activity className="w-8 h-8 text-white animate-spin" />
            ) : isListening ? (
              <StopCircle className="w-8 h-8 text-white" />
            ) : (
              <Mic className="w-8 h-8 text-white" />
            )}
          </button>
        </div>

        <div className="mt-8 text-white/40 font-medium text-sm">
          {isListening ? "Listening for 'Hey Echo'..." : "Tap to activate voice interface"}
        </div>
      </GlassCard>

      {/* Mode Toggles */}
      <div className="mt-12 flex items-center gap-4 bg-black/40 p-2 rounded-2xl border border-white/10">
        <button
          onClick={() => setMode("always_on")}
          className={`px-6 py-2.5 rounded-xl text-sm font-medium transition-colors ${
            mode === "always_on" ? "bg-white/10 text-white" : "text-white/50 hover:text-white"
          }`}
        >
          Always Listening
        </button>
        <button
          onClick={() => setMode("conversation")}
          className={`px-6 py-2.5 rounded-xl text-sm font-medium transition-colors flex items-center gap-2 ${
            mode === "conversation" ? "bg-echo-blue/20 text-echo-blue border border-echo-blue/30" : "text-white/50 hover:text-white"
          }`}
        >
          <Zap className="w-4 h-4" />
          Conversation Mode
        </button>
      </div>
    </div>
  );
}
