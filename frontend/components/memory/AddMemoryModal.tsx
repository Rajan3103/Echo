import { useState } from "react";
import { X, Save, Loader2 } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";
import api from "@/lib/api";

interface AddMemoryModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function AddMemoryModal({ isOpen, onClose, onSuccess }: AddMemoryModalProps) {
  const [content, setContent] = useState("");
  const [type, setType] = useState("semantic");
  const [category, setCategory] = useState("preferences");
  const [isLoading, setIsLoading] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!content.trim()) return;
    
    setIsLoading(true);
    try {
      await api.post("/memory/", {
        content,
        memory_type: type,
        category: category
      });
      setContent("");
      onSuccess();
      onClose();
    } catch (err) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
      <GlassCard className="w-full max-w-md animate-in fade-in zoom-in duration-200">
        <div className="flex items-center justify-between mb-4 border-b border-white/10 pb-4">
          <h2 className="text-xl font-semibold text-white">Teach JARVIS</h2>
          <button onClick={onClose} className="p-1 hover:bg-white/10 rounded text-white/50 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs text-white/50 uppercase tracking-wider mb-2">Category</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full bg-black/40 border border-white/10 rounded-lg p-3 text-white focus:outline-none focus:border-jarvis-blue/50"
            >
              <option value="preferences">Preferences</option>
              <option value="people">People</option>
              <option value="projects">Projects</option>
              <option value="tasks">Tasks</option>
              <option value="goals">Goals</option>
              <option value="documents">Documents</option>
            </select>
          </div>

          <div>
            <label className="block text-xs text-white/50 uppercase tracking-wider mb-2">Memory Type</label>
            <select
              value={type}
              onChange={(e) => setType(e.target.value)}
              className="w-full bg-black/40 border border-white/10 rounded-lg p-3 text-white focus:outline-none focus:border-jarvis-blue/50"
            >
              <option value="semantic">Semantic (Facts)</option>
              <option value="episodic">Episodic (Events)</option>
              <option value="procedural">Procedural (How-to)</option>
              <option value="short_term">Short-term</option>
              <option value="long_term">Long-term</option>
            </select>
          </div>

          <div>
            <label className="block text-xs text-white/50 uppercase tracking-wider mb-2">Memory Content</label>
            <textarea
              required
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="e.g., I prefer Python for backend development."
              className="w-full bg-black/40 border border-white/10 rounded-lg p-3 text-white focus:outline-none focus:border-jarvis-blue/50 min-h-[100px] resize-none"
            />
          </div>

          <div className="pt-4 flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-sm text-white/60 hover:text-white transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isLoading || !content.trim()}
              className="bg-jarvis-blue text-white px-6 py-2 rounded-lg text-sm font-medium hover:bg-blue-500 transition-colors flex items-center gap-2 disabled:opacity-50"
            >
              {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              Save Memory
            </button>
          </div>
        </form>
      </GlassCard>
    </div>
  );
}
