import { useState, useRef, useEffect } from "react";
import { api } from "../api";
import { Send, Loader2 } from "lucide-react";

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [project, setProject] = useState("");
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    api.projects().then((d) => {
      const list = d.projects || [];
      setProjects(list);
      if (list.length > 0 && !project) setProject(list[0]);
    }).catch(() => {});
  }, []);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  async function send() {
    if (!input.trim() || loading) return;
    const userMsg = input.trim();
    setInput("");
    setMessages((m) => [...m, { role: "user", content: userMsg }]);
    setLoading(true);
    try {
      const res = await api.chat(userMsg, project || undefined);
      setMessages((m) => [...m, { role: "assistant", content: res.response }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: `Error: ${e.message}` }]);
    }
    setLoading(false);
  }

  return (
    <div className="flex flex-col h-full">
      <div className="h-14 border-b border-border flex items-center px-6 gap-4 shrink-0">
        <h1 className="text-sm font-semibold">Chat</h1>
        <select value={project} onChange={(e) => setProject(e.target.value)}
          className="ml-auto text-xs border border-border rounded-lg px-3 py-1.5 bg-surface cursor-pointer">
          <option value="">No project context</option>
          {projects.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
      </div>
      <div className="flex-1 overflow-auto p-6 space-y-4">
        {messages.length === 0 && (
          <div className="text-center text-text-muted text-sm mt-20">
            <p className="text-lg mb-2">Ask me anything about your projects</p>
            <p>Try: "Summarize project status" or "What are the open risks?"</p>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[70%] rounded-xl px-4 py-3 text-sm whitespace-pre-wrap ${
              m.role === "user" ? "bg-primary text-white" : "bg-surface border border-border"
            }`}>{m.content}</div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-surface border border-border rounded-xl px-4 py-3">
              <Loader2 size={16} className="animate-spin text-primary" />
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>
      <div className="border-t border-border p-4 shrink-0">
        <div className="flex gap-2 max-w-3xl mx-auto">
          <input value={input} onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && send()}
            placeholder="Type a message..." className="flex-1 border border-border rounded-xl px-4 py-2.5 text-sm bg-surface focus:outline-none focus:ring-2 focus:ring-primary/30" />
          <button onClick={send} disabled={loading || !input.trim()}
            className="bg-primary text-white rounded-xl px-4 py-2.5 hover:bg-primary-light disabled:opacity-40 cursor-pointer">
            <Send size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}
