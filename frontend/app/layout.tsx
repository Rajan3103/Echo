import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Sidebar } from "@/components/layout/Sidebar";
import { CommandPalette } from "@/components/layout/CommandPalette";
import { FloatingOrb } from "@/components/ui/FloatingOrb";

import { AuthProvider } from "@/hooks/useAuth";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "JARVIS AI - Personal Operating System",
  description: "Your advanced AI personal assistant",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className={inter.className}>
        <AuthProvider>
          <div className="flex min-h-screen">
            <Sidebar />
            <main className="flex-1 ml-72 relative min-h-screen flex flex-col">
              {/* Top decorative gradient */}
              <div className="absolute top-0 left-0 right-0 h-96 bg-gradient-to-b from-jarvis-blue/10 to-transparent pointer-events-none -z-10" />
              
              <div className="flex-1 w-full relative">
                {children}
              </div>
            </main>
          </div>
          <CommandPalette />
          <FloatingOrb />
        </AuthProvider>
      </body>
    </html>
  );
}
