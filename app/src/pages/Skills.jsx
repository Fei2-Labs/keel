import { useState, useEffect } from "react";
import { api } from "../api";
import { Puzzle, Plus, Trash2, Eye, Server } from "lucide-react";

export default function Skills() {
  const [skills, setSkills] = useState([]);
  const [servers, setServers] = useState([]);
  const [selected, setSelected] = useState(null);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ name: "", content: "" });

  useEffect(() => {
    api.skills().then((d) => setSkills(d.skills || [])).catch(() => {});
    api.mcpServers().then((d) => setServers(d.servers || [])).catch(() => {});
  }, []);

  async function handleCreate() {
    if (!form.name || !form.content) return;
    await api.createSkill(form);
    setForm({ name: "", content: "" });
    setCreating(false);
    api.skills().then((d) => setSkills(d.skills || []));
  }

  async function handleDelete(name) {
    await api.deleteSkill(name);
    if (selected?.name === name) setSelected(null);
    api.skills().then((d) => setSkills(d.skills || []));
  }

  async function viewSkill(name) {
    try {
      const s = await api.skill(name);
      setSelected(s);
    } catch { /* ignore */ }
  }

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Skills & MCP</h1>
        <button onClick={() => setCreating(!creating)}
          className="flex items-center gap-1.5 bg-primary text-white text-sm px-4 py-2 rounded-lg hover:bg-primary-light cursor-pointer">
          <Plus size={16} /> New Skill
        </button>
      </div>

      {creating && (
        <div className="bg-surface border border-border rounded-xl p-4 space-y-3">
          <input placeholder="Skill name (e.g. weekly-report)" value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="w-full border border-border rounded-lg px-3 py-2 text-sm bg-bg" />
          <textarea placeholder="SKILL.md content (markdown instructions)" value={form.content}
            onChange={(e) => setForm({ ...form, content: e.target.value })} rows={8}
            className="w-full border border-border rounded-lg px-3 py-2 text-sm bg-bg font-mono" />
          <button onClick={handleCreate}
            className="bg-primary text-white text-sm px-4 py-2 rounded-lg hover:bg-primary-light cursor-pointer">
            Create
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="space-y-1">
          <h2 className="text-sm font-medium mb-2 flex items-center gap-1.5"><Puzzle size={16} /> Skills</h2>
          {skills.map((s) => (
            <div key={s.name} className="flex items-center gap-1">
              <button onClick={() => viewSkill(s.name)}
                className={`flex-1 text-left px-3 py-2 rounded-lg text-sm cursor-pointer ${
                  selected?.name === s.name ? "bg-primary/10 text-primary font-medium" : "hover:bg-bg text-text-muted"
                }`}>
                <span className="font-medium">{s.name}</span>
                <span className="text-xs text-text-muted ml-2">{s.source}</span>
              </button>
              {s.source === "user" && (
                <button onClick={() => handleDelete(s.name)}
                  className="p-1.5 rounded hover:bg-red-100 text-text-muted hover:text-red-600 cursor-pointer">
                  <Trash2 size={14} />
                </button>
              )}
            </div>
          ))}
          {skills.length === 0 && <p className="text-sm text-text-muted px-3">No skills yet.</p>}

          <h2 className="text-sm font-medium mt-4 mb-2 flex items-center gap-1.5"><Server size={16} /> MCP Servers</h2>
          {servers.length === 0 ? (
            <p className="text-xs text-text-muted px-3">
              No MCP servers configured. Add them in <code className="bg-bg px-1 rounded">~/.config/keel/config.json</code>
            </p>
          ) : servers.map((s) => (
            <div key={s.name} className="flex items-center gap-2 px-3 py-2 rounded-lg bg-bg text-sm">
              <span className={`w-2 h-2 rounded-full ${s.alive ? "bg-success" : "bg-danger"}`} />
              <span className="font-medium">{s.name}</span>
              <span className="text-xs text-text-muted ml-auto">{s.tools} tools</span>
            </div>
          ))}
        </div>

        <div className="lg:col-span-2 bg-surface border border-border rounded-xl p-5">
          {selected ? (
            <div>
              <div className="flex items-center gap-2 mb-3">
                <Eye size={16} className="text-primary" />
                <h3 className="font-medium text-sm">{selected.name}</h3>
                <span className="text-xs text-text-muted ml-auto">{selected.path}</span>
              </div>
              <pre className="text-xs bg-bg rounded-lg p-4 overflow-auto max-h-96 whitespace-pre-wrap">
                {selected.content}
              </pre>
              {selected.tools?.length > 0 && (
                <div className="mt-3">
                  <h4 className="text-xs font-medium mb-1">Custom Tools</h4>
                  <pre className="text-xs bg-bg rounded-lg p-3 overflow-auto">
                    {JSON.stringify(selected.tools, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-text-muted">Select a skill to view its instructions.</p>
          )}
        </div>
      </div>
    </div>
  );
}
