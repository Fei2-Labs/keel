import { useEffect, useState } from "react";
import { api } from "../api";
import { Presentation, Table2, BarChart3, ShieldAlert, Loader2, Download } from "lucide-react";

const TYPES = [
  { id: "ppt", label: "Presentation", icon: Presentation, desc: "Generate PPT from project data" },
  { id: "excel", label: "Excel Report", icon: Table2, desc: "Generate Excel spreadsheet" },
  { id: "gantt", label: "Gantt Chart", icon: BarChart3, desc: "Interactive delivery plan" },
  { id: "risk", label: "Risk Matrix", icon: ShieldAlert, desc: "Risk analysis from RAID log" },
];

export default function Artifacts() {
  const [projects, setProjects] = useState([]);
  const [project, setProject] = useState("");
  const [loading, setLoading] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    api.projects().then((d) => {
      const list = d.projects || [];
      setProjects(list);
      if (list.length > 0) setProject(list[0]);
    }).catch(() => {});
  }, []);

  async function generate(type) {
    if (!project) return;
    setLoading(type);
    setResult(null);
    try {
      let res;
      if (type === "ppt") res = await api.generatePpt({ project });
      else if (type === "excel") res = await api.generateExcel({ project });
      else if (type === "gantt") res = await api.generateGantt({ project, tasks: [] });
      else res = await api.generateRisk({ project });
      setResult(res);
    } catch (e) {
      setResult({ status: "error", msg: e.message });
    }
    setLoading(null);
  }

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Artifacts</h1>
        <select value={project} onChange={(e) => setProject(e.target.value)}
          className="text-sm border border-border rounded-lg px-3 py-2 bg-surface cursor-pointer">
          {projects.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {TYPES.map(({ id, label, icon: Icon, desc }) => (
          <button key={id} onClick={() => generate(id)} disabled={loading || !project}
            className="bg-surface border border-border rounded-xl p-5 text-left hover:border-primary/40 hover:shadow-sm disabled:opacity-50 cursor-pointer group">
            <div className="w-10 h-10 rounded-lg bg-primary/10 flex items-center justify-center mb-3 group-hover:bg-primary/20">
              {loading === id ? <Loader2 size={20} className="animate-spin text-primary" /> : <Icon size={20} className="text-primary" />}
            </div>
            <p className="font-medium text-sm">{label}</p>
            <p className="text-xs text-text-muted mt-1">{desc}</p>
          </button>
        ))}
      </div>
      {result && (
        <div className={`rounded-xl border p-4 text-sm ${result.status === "error" ? "border-danger/30 bg-danger/5" : "border-success/30 bg-success/5"}`}>
          {result.status === "error" ? (
            <p className="text-danger">{result.msg}</p>
          ) : (
            <div className="flex items-center gap-3">
              <Download size={16} className="text-success" />
              <span>Generated: <code className="font-mono text-xs bg-bg px-1.5 py-0.5 rounded">{result.path || result.html || "done"}</code></span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
