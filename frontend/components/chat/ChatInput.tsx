import React, { useState, useRef, useEffect } from "react";
import { Send, Paperclip, Square, Image as ImageIcon, X } from "lucide-react";

interface ChatInputProps {
  onSend: (message: string, attachments: File[]) => void;
  isStreaming: boolean;
  onStop: () => void;
}

export function ChatInput({ onSend, isStreaming, onStop }: ChatInputProps) {
  const [text, setText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 200)}px`;
    }
  }, [text]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleSubmit = () => {
    if (text.trim() || files.length > 0) {
      onSend(text, files);
      setText("");
      setFiles([]);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setFiles(prev => [...prev, ...Array.from(e.target.files as FileList)]);
    }
  };

  return (
    <div className="relative w-full max-w-4xl mx-auto">
      {files.length > 0 && (
        <div className="flex gap-2 p-2 overflow-x-auto mb-2">
          {files.map((f, i) => (
            <div key={i} className="flex items-center gap-2 bg-white/10 rounded-lg pl-3 pr-1 py-1 text-sm border border-white/10 text-white shrink-0">
              {f.type.startsWith('image/') ? <ImageIcon className="w-4 h-4 text-blue-400" /> : <Paperclip className="w-4 h-4 text-white/50" />}
              <span className="truncate max-w-[150px]">{f.name}</span>
              <button onClick={() => setFiles(files.filter((_, idx) => idx !== i))} className="p-1 hover:bg-white/10 rounded-md">
                <X className="w-3 h-3 text-white/50" />
              </button>
            </div>
          ))}
        </div>
      )}
      
      <div className="relative flex items-end gap-2 bg-[#1a1f2e] border border-white/10 rounded-2xl shadow-xl p-2 transition-all focus-within:border-jarvis-blue/50 focus-within:ring-1 focus-within:ring-jarvis-blue/50">
        <button 
          onClick={() => fileInputRef.current?.click()}
          className="p-3 text-white/40 hover:text-white transition-colors shrink-0 rounded-xl hover:bg-white/5"
        >
          <Paperclip className="w-5 h-5" />
        </button>
        <input 
          type="file" 
          multiple 
          ref={fileInputRef} 
          onChange={handleFileChange} 
          className="hidden" 
        />
        
        <textarea
          ref={textareaRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Message JARVIS..."
          className="flex-1 max-h-[200px] min-h-[44px] bg-transparent text-white placeholder:text-white/30 resize-none outline-none py-3 overflow-y-auto custom-scrollbar"
          rows={1}
        />

        {isStreaming ? (
          <button 
            onClick={onStop}
            className="p-3 text-red-400 hover:text-red-300 hover:bg-red-400/10 transition-colors shrink-0 rounded-xl flex items-center justify-center"
          >
            <Square className="w-5 h-5 fill-current" />
          </button>
        ) : (
          <button 
            onClick={handleSubmit}
            disabled={!text.trim() && files.length === 0}
            className="p-3 bg-jarvis-blue hover:bg-blue-500 text-white transition-colors shrink-0 rounded-xl disabled:opacity-50 disabled:cursor-not-allowed shadow-[0_0_10px_rgba(56,189,248,0.3)]"
          >
            <Send className="w-5 h-5" />
          </button>
        )}
      </div>
      <div className="text-center mt-2">
        <span className="text-[10px] text-white/30">JARVIS can make mistakes. Consider verifying important information.</span>
      </div>
    </div>
  );
}
