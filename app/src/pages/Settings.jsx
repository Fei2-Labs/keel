import { useEffect, useState } from "react";
import { api } from "../api";
import { CheckCircle2, XCircle, RefreshCw } from "lucide-react";

export default function SettingsPage() {
  const [providers, setProviders] = useState(null);
  const [loading, setLoading] = useState(false);

  async function refresh() {
    setLoading(true);
    try {
      const res = await api.providers();
      setProviders(res);
    } catch (e) {
      setProviders({ error: e.message });
    }
    setLoading(false);
  }

  useEffect(() => { refresh(); }, []);

  return (
    <div className="p-6 max-w-3xl mx-auto space-y-6">
      <h1 className="text-xl font-semibold">Settings</h1>
      <section className="bg-surface border border-border rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-medium text-sm">LLM Providers</h2>
          <button onClick={refresh} disabled={loading} className="text-xs text-primary flex items-center gap-1 cursor-pointer hover:underline">
            <RefreshCw size={12} className={loading ? "animate-spin" : ""} /> Refresh
          </button>
        </div>
        {providers?.error && <p className="text-sm text-danger">{providers.error}</p>}
        {providers?.providers && (
          <div className="space-y-2">
            {providers.providers.map((p, i) => (
              <div key={i} className="flex items-center gap-3 px-3 py-2.5 rounded-lg bg-bg">
                <CheckCircle2 size={16} className="text-success" />
                <span className="text-sm font-medium">{p.name}</span>
                <span className="text-xs text-text-muted ml-auto font-mono">{p.model}</span>
              </div>
            ))}
          </div>
        )}
        <div className="flex items-center gap-3 px-3 py-2.5 rounded-lg bg-bg">
          {providers?.kiro_cli ? (
            <><CheckCircle2 size={16} className="text-success" /><span className="text-sm">Kiro CLI</span><span className="text-xs text-text-muted ml-auto font-mono">{providers.kiro_cli}</span></>
          ) : (
            <><XCircle size={16} className="text-danger" /><span className="text-sm">Kiro CLI not found</span><span className="text-xs text-text-muted ml-auto">Install kiro-cli or set KIRO_BIN</span></>
          )}
        </div>
      </section>
      <section className="bg-surface border border-border rounded-xl p-5 space-y-3">
        <h2 className="font-medium text-sm">Templates</h2>
        <p className="text-xs text-text-muted">Upload PPT/Excel templates via the Artifacts page or drop files into <code className="font-mono bg-bg px-1 rounded">templates/ppt/</code> and <code className="font-mono bg-bg px-1 rounded">templates/xlsx/</code>.</p>
      </section>
      <section className="bg-surface border border-border rounded-xl p-5 space-y-3">
        <h2 className="font-medium text-sm">API Server</h2>
        <p className="text-xs text-text-muted">The backend API runs at <code className="font-mono bg-bg px-1 rounded">http://127.0.0.1:8457</code>. Start it with <code className="font-mono bg-bg px-1 rounded">python3 api/server.py</code>.</p>
      </section>
    </div>
  );
}
