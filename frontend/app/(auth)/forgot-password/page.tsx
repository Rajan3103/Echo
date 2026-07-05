"use client";

import { useState } from "react";
import Link from "next/link";
import { Mail, ArrowRight, Loader2, CheckCircle2 } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";
import api from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    try {
      await api.post(`/auth/forgot-password?email=${encodeURIComponent(email)}`);
      setIsSuccess(true);
    } catch (err) {
      console.error(err);
      // Even on failure, for security reasons we often show success to prevent email enumeration,
      // but if the API returns 404, we can handle it here if desired.
      setIsSuccess(true); 
    } finally {
      setIsLoading(false);
    }
  };

  if (isSuccess) {
    return (
      <GlassCard className="w-full text-center">
        <div className="flex justify-center mb-6">
          <div className="w-16 h-16 rounded-full bg-green-500/10 border border-green-500/20 flex items-center justify-center">
            <CheckCircle2 className="w-8 h-8 text-green-400" />
          </div>
        </div>
        <h1 className="text-2xl font-bold text-white text-glow mb-2">Check Your Email</h1>
        <p className="text-white/60 text-sm mb-8">
          If an account exists for {email}, we have sent a password reset link.
        </p>
        <Link href="/login" className="text-jarvis-blue font-medium hover:text-blue-400">
          Return to login
        </Link>
      </GlassCard>
    );
  }

  return (
    <GlassCard className="w-full">
      <div className="text-center mb-8">
        <h1 className="text-2xl font-bold text-white text-glow">Recover Access</h1>
        <p className="text-white/50 text-sm mt-2">Enter your email to reset your password</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <div className="relative">
            <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-white/40" />
            <input 
              type="email" 
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Email address"
              className="w-full bg-black/20 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-white placeholder:text-white/40 focus:outline-none focus:border-jarvis-blue/50 focus:ring-1 focus:ring-jarvis-blue/50 transition-all"
            />
          </div>
        </div>

        <button 
          type="submit" 
          disabled={isLoading}
          className="w-full bg-jarvis-blue text-white rounded-xl py-3 font-medium flex items-center justify-center gap-2 hover:bg-blue-400 transition-colors shadow-[0_0_20px_rgba(56,189,248,0.3)] mt-6 disabled:opacity-50"
        >
          {isLoading ? <Loader2 className="w-5 h-5 animate-spin" /> : (
             <>Send Reset Link <ArrowRight className="w-4 h-4" /></>
          )}
        </button>
      </form>

      <p className="mt-8 text-center text-sm text-white/50">
        Remember your password?{" "}
        <Link href="/login" className="text-jarvis-blue hover:text-blue-400">
          Sign in
        </Link>
      </p>
    </GlassCard>
  );
}
