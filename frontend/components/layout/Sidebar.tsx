"use client";

import { motion } from "framer-motion";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutDashboard, MessageSquare, Brain, Zap, Bot, Settings, Box, Mic, Eye, BarChart3, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

const navigation = [
  { name: "Dashboard", href: "/", icon: LayoutDashboard },
  { name: "Chat", href: "/chat", icon: MessageSquare },
  { name: "Memory", href: "/memory", icon: Brain },
  { name: "Automation", href: "/automation", icon: Zap },
  { name: "Agents", href: "/agents", icon: Bot },
  { name: "Plugins", href: "/plugins", icon: Box },
  { name: "Voice", href: "/voice", icon: Mic },
  { name: "Vision", href: "/vision", icon: Eye },
  { name: "Analytics", href: "/analytics", icon: BarChart3 },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <motion.aside 
      initial={{ x: -300, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      transition={{ duration: 0.5, ease: [0.4, 0, 0.2, 1] }}
      className="w-72 h-screen fixed left-0 top-0 border-r border-white/5 bg-jarvis-darker/50 backdrop-blur-2xl flex flex-col z-40"
    >
      {/* Brand Header */}
      <div className="h-20 flex items-center px-8 border-b border-white/5">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-jarvis-blue to-blue-600 flex items-center justify-center shadow-[0_0_15px_rgba(56,189,248,0.5)]">
            <span className="text-white font-bold text-lg">J</span>
          </div>
          <span className="text-xl font-semibold tracking-wide text-white text-glow">JARVIS AI</span>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto py-6 px-4 flex flex-col gap-2 hide-scrollbar">
        {navigation.map((item) => {
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.name}
              href={item.href}
              className={cn(
                "flex items-center justify-between px-4 py-3 rounded-xl transition-all duration-300 group relative overflow-hidden",
                isActive ? "text-white" : "text-white/60 hover:text-white"
              )}
            >
              {isActive && (
                <motion.div
                  layoutId="active-nav"
                  className="absolute inset-0 bg-white/10 rounded-xl"
                  initial={false}
                  transition={{ type: "spring", stiffness: 300, damping: 30 }}
                />
              )}
              
              <div className="flex items-center gap-4 relative z-10">
                <item.icon className={cn("w-5 h-5", isActive ? "text-jarvis-blue" : "group-hover:text-jarvis-blue transition-colors")} />
                <span className="font-medium">{item.name}</span>
              </div>
              
              <ChevronRight className={cn("w-4 h-4 relative z-10 transition-transform", isActive ? "opacity-100" : "opacity-0 -translate-x-2 group-hover:opacity-100 group-hover:translate-x-0")} />
            </Link>
          );
        })}
      </nav>

      {/* Footer / Settings */}
      <div className="p-4 border-t border-white/5">
        <Link
          href="/settings"
          className={cn(
            "flex items-center gap-4 px-4 py-3 rounded-xl transition-colors group",
            pathname === "/settings" ? "bg-white/10 text-white" : "text-white/60 hover:bg-white/5 hover:text-white"
          )}
        >
          <Settings className={cn("w-5 h-5", pathname === "/settings" ? "text-jarvis-blue" : "group-hover:text-jarvis-blue")} />
          <span className="font-medium">System Settings</span>
        </Link>
      </div>
    </motion.aside>
  );
}
