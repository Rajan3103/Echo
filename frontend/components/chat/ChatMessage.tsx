import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { atomDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import { Bot, User, Copy, Check } from "lucide-react";

interface ChatMessageProps {
  role: "user" | "assistant" | "system";
  content: string;
}

export function ChatMessage({ role, content }: ChatMessageProps) {
  const isAI = role === "assistant";
  const [copied, setCopied] = React.useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className={`flex gap-4 w-full ${isAI ? "bg-white/[0.02] border-y border-white/5 py-6 px-4 md:px-8" : "py-6 px-4 md:px-8"}`}>
      <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${isAI ? "bg-jarvis-blue/20 text-jarvis-blue border border-jarvis-blue/30" : "bg-white/10 text-white"}`}>
        {isAI ? <Bot className="w-5 h-5" /> : <User className="w-5 h-5" />}
      </div>
      
      <div className="flex-1 min-w-0 prose prose-invert prose-p:leading-relaxed prose-pre:p-0 max-w-none">
        {content ? (
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              code({ node, inline, className, children, ...props }: any) {
                const match = /language-(\w+)/.exec(className || "");
                return !inline && match ? (
                  <div className="relative rounded-xl overflow-hidden my-4 border border-white/10">
                    <div className="flex items-center justify-between px-4 py-2 bg-black/40 border-b border-white/10">
                      <span className="text-xs text-white/50">{match[1]}</span>
                    </div>
                    <SyntaxHighlighter
                      style={atomDark}
                      language={match[1]}
                      PreTag="div"
                      customStyle={{ margin: 0, padding: "1rem", background: "transparent" }}
                      {...props}
                    >
                      {String(children).replace(/\n$/, "")}
                    </SyntaxHighlighter>
                  </div>
                ) : (
                  <code className="bg-white/10 rounded px-1.5 py-0.5 text-sm text-pink-300" {...props}>
                    {children}
                  </code>
                );
              }
            }}
          >
            {content}
          </ReactMarkdown>
        ) : (
          <div className="flex items-center gap-1 h-6">
            <span className="w-2 h-2 bg-jarvis-blue rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
            <span className="w-2 h-2 bg-jarvis-blue rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
            <span className="w-2 h-2 bg-jarvis-blue rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
          </div>
        )}
      </div>

      {isAI && content && (
        <button onClick={handleCopy} className="opacity-0 group-hover:opacity-100 transition-opacity p-2 hover:bg-white/10 rounded-lg shrink-0 h-fit">
          {copied ? <Check className="w-4 h-4 text-green-400" /> : <Copy className="w-4 h-4 text-white/40" />}
        </button>
      )}
    </div>
  );
}
