import { useEffect, useState } from "react";
import { api } from "../api";
import { open } from "@tauri-apps/plugin-dialog";
import { Plus, FolderOpen, FolderInput, FileText, AlertTriangle, CheckSquare, Users, Trash2 } from "lucide-react";

function ProjectDetail({ slug }) {
  const [data, setData] = useState(null);
  useEffect(() => { api.project(slug).then(setData).catch(() => {}); }, [slug]);
  if (!data) return <p className="text-sm text-text-muted p-4">Loading...</p>;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[["Tasks", data.files?.["tasks.md"], CheckSquare], ["Decisions", data.files?.["decisions.md"], FileText],
          ["RAID", data.files?.["raid.md"], AlertTriangle], ["Stakeholders", data.files?.["stakeholders.md"], Users]
        ].map(([label, content, Icon]) => (
          <div key={label} className="bg-bg rounded-lg p-3 text-xs">
            <div className="flex items-center gap-1.5 mb-1 font-medium"><Icon size={14} />{label}</div>
            <p className="text-text-muted truncate">{content ? `${content.split("\n").length} lines` : "Empty"}</p>
          </div>
        ))}
      </div>
      {data.meetings?.length > 0 && (
        <div>
          <h3 className="text-xs font-medium mb-2">Recent Meetings</h3>
          <ul className="space-y-1">{data.meetings.slice(0, 5).map((m) => <li key={m} className="text-xs text-text-muted bg-bg rounded px-3 py-1.5">{m}</li>)}</ul>
        </div>
      )}
      {data.deliverables?.length > 0 && (
        <div>
          <h3 className="text-xs font-medium mb-2">Deliverables</h3>
          <ul className="space-y-1">{data.deliverables.slice(0, 5).map((d) => <li key={d} className="text-xs text-text-muted bg-bg rounded px-3 py-1.5">{d}</li>)}</ul>
        </div>
      )}
    </div>
  );
}

export default function Projects() {
  const [projects, setProjects] = useState([]);
  const [selected, setSelected] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ slug: "", title: "", one_liner: "", source_path: "" });
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [removeLocal, setRemoveLocal] = useState(false);

  useEffect(() => { api.projects().then((d) => setProjects(d.projects || [])).catch(() => {}); }, []);

  async function pickFolder() {
    const selected = await open({ directory: true, title: "Choose existing project folder" });
    if (selected) {
      const name = selected.split("/").pop().split("\\").pop();
      setForm((f) => ({ ...f, source_path: selected, slug: f.slug || name, title: f.title || name }));
    }
  }

  async function create() {
    if (!form.slug || !form.title) return;
    await api.createProject(form);
    setProjects((p) => [...p, form.slug]);
    setShowCreate(false);
    setForm({ slug: "", title: "", one_liner: "", source_path: "" });
    setSelected(form.slug);
  }

  async function handleDelete() {
    if (!confirmDelete) return;
    await api.deleteProject(confirmDelete, removeLocal);
    setProjects((p) => p.filter((x) => x !== confirmDelete));
    if (selected === confirmDelete) setSelected(null);
    setConfirmDelete(null);
    setRemoveLocal(false);
  }

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Projects</h1>
        <button onClick={() => setShowCreate(!showCreate)} className="flex items-center gap-1.5 bg-primary text-white text-sm px-4 py-2 rounded-lg hover:bg-primary-light cursor-pointer">
          <Plus size={16} /> New Project
        </button>
      </div>
      {showCreate && (
        <div className="bg-surface border border-border rounded-xl p-4 space-y-3">
          <div className="flex gap-2">
            <button onClick={pickFolder} className="flex items-center gap-1.5 border border-border rounded-lg px-3 py-2 text-sm hover:bg-bg cursor-pointer">
              <FolderInput size={16} /> Choose Existing Folder
            </button>
            {form.source_path && <span className="text-xs text-text-muted self-center truncate max-w-xs">{form.source_path}</span>}
          </div>
          {!form.source_path && <p className="text-xs text-text-muted">Or create a new empty project:</p>}
          <input placeholder="Slug (e.g. alpha-launch)" value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })}
            className="w-full border border-border rounded-lg px-3 py-2 text-sm bg-bg" />
          <input placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })}
            className="w-full border border-border rounded-lg px-3 py-2 text-sm bg-bg" />
          <input placeholder="One-liner (optional)" value={form.one_liner} onChange={(e) => setForm({ ...form, one_liner: e.target.value })}
            className="w-full border border-border rounded-lg px-3 py-2 text-sm bg-bg" />
          <button onClick={create} className="bg-primary text-white text-sm px-4 py-2 rounded-lg hover:bg-primary-light cursor-pointer">
            {form.source_path ? "Import Folder" : "Create"}
          </button>
        </div>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="space-y-1">
          {projects.map((p) => (
            <div key={p} className="flex items-center gap-1">
              <button onClick={() => setSelected(p)}
                className={`flex-1 text-left flex items-center gap-2 px-3 py-2.5 rounded-lg text-sm cursor-pointer ${selected === p ? "bg-primary/10 text-primary font-medium" : "hover:bg-bg text-text-muted"}`}>
                <FolderOpen size={16} /> {p}
              </button>
              <button onClick={() => setConfirmDelete(p)} className="p-1.5 rounded hover:bg-red-100 text-text-muted hover:text-red-600 cursor-pointer" title="Remove project">
                <Trash2 size={14} />
              </button>
            </div>
          ))}
          {projects.length === 0 && <p className="text-sm text-text-muted px-3">No projects yet.</p>}
        </div>
        <div className="lg:col-span-2 bg-surface border border-border rounded-xl p-5">
          {selected ? <ProjectDetail slug={selected} /> : <p className="text-sm text-text-muted">Select a project</p>}
        </div>
      </div>
      {confirmDelete && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-surface border border-border rounded-xl p-6 max-w-sm w-full space-y-4">
            <h3 className="font-semibold">Remove "{confirmDelete}"?</h3>
            <label className="flex items-center gap-2 text-sm cursor-pointer">
              <input type="checkbox" checked={removeLocal} onChange={(e) => setRemoveLocal(e.target.checked)} className="rounded" />
              Also delete local folder from disk
            </label>
            {removeLocal && <p className="text-xs text-red-600">This will permanently delete all project files. This cannot be undone.</p>}
            {!removeLocal && <p className="text-xs text-text-muted">The folder will be archived as _archived_{confirmDelete} and can be restored.</p>}
            <div className="flex gap-2 justify-end">
              <button onClick={() => { setConfirmDelete(null); setRemoveLocal(false); }} className="px-4 py-2 text-sm rounded-lg border border-border hover:bg-bg cursor-pointer">Cancel</button>
              <button onClick={handleDelete} className="px-4 py-2 text-sm rounded-lg bg-red-600 text-white hover:bg-red-700 cursor-pointer">Remove</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
