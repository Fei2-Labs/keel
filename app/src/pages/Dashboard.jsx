import { useEffect, useState } from "react";
import { api } from "../api";
import { FolderKanban, Cpu, Activity, FileText } from "lucide-react";

function Card({ icon: Icon, label, value, color = "primary" }) {
  return (
    <div className="bg-surface rounded-xl border border-border p-5 flex items-center gap-4">
      <div className={`w-10 h-10 rounded-lg bg-${color}/10 flex items-center justify-center`}>
        <Icon size={20} className={`text-${color}`} />
      </div>
      <div>
        <p className="text-2xl font-semibold">{value}</p>
        <p className="text-xs text-text-muted">{label}</p>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [health, setHealth] = useState(null);
  const [projects, setProjects] = useState([]);
  const [episodes, setEpisodes] = useState([]);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ status: "offline" }));
    api.projects().then((d) => setProjects(d.projects || [])).catch(() => {});
    api.episodes(10).then((d) => setEpisodes(d.episodes || [])).catch(() => {});
  }, []);

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <h1 className="text-xl font-semibold">Dashboard</h1>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card icon={FolderKanban} label="Projects" value={projects.length} />
        <Card icon={Cpu} label="Providers" value={health?.providers?.length ?? "—"} color="primary-light" />
        <Card icon={Activity} label="Status" value={health?.status === "ok" ? "Online" : "Offline"} color={health?.status === "ok" ? "success" : "danger"} />
        <Card icon={FileText} label="Recent Events" value={episodes.length} color="accent" />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-surface rounded-xl border border-border p-5">
          <h2 className="font-medium mb-3 text-sm">Projects</h2>
          {projects.length === 0 ? (
            <p className="text-sm text-text-muted">No projects yet. Create one from the Projects tab.</p>
          ) : (
            <ul className="space-y-2">
              {projects.map((p) => (
                <li key={p} className="text-sm px-3 py-2 rounded-lg bg-bg hover:bg-primary/5 cursor-pointer">{p}</li>
              ))}
            </ul>
          )}
        </section>
        <section className="bg-surface rounded-xl border border-border p-5">
          <h2 className="font-medium mb-3 text-sm">Recent Activity</h2>
          {episodes.length === 0 ? (
            <p className="text-sm text-text-muted">No activity yet.</p>
          ) : (
            <ul className="space-y-2">
              {episodes.slice(0, 8).map((e, i) => (
                <li key={i} className="text-xs text-text-muted px-3 py-1.5 rounded bg-bg">
                  <span className="font-mono">{e.timestamp?.slice(0, 16) || ""}</span> — {e.summary?.slice(0, 80)}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
