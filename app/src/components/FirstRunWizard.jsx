import { useEffect, useState } from "react";
import { open } from "@tauri-apps/plugin-dialog";
import { api } from "../api";
import { FolderOpen, Sparkles, CheckCircle2, AlertCircle } from "lucide-react";

export default function FirstRunWizard({ onDone }) {
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [dataDir, setDataDir] = useState("");
  const [copyExample, setCopyExample] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const cfg = await api.config();
        setConfig(cfg);
        setDataDir(cfg.default_data_dir || "");
        if (cfg.initialized) onDone();
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  async function pickFolder() {
    try {
      const selected = await open({ directory: true, multiple: false, defaultPath: dataDir });
      if (selected) setDataDir(selected);
    } catch (e) {
      setError(e.message);
    }
  }

  async function submit() {
    if (!dataDir) {
      setError("Please choose a folder.");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      await api.initConfig({ data_dir: dataDir, copy_example: copyExample });
      onDone();
    } catch (e) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return null;
  if (config?.initialized) return null;

  return (
    <div className="fixed inset-0 z-50 bg-bg/95 backdrop-blur-sm flex items-center justify-center p-6">
      <div className="bg-surface border border-border rounded-2xl shadow-xl max-w-xl w-full p-8 space-y-6">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center">
            <Sparkles size={20} className="text-primary" />
          </div>
          <div>
            <h1 className="text-lg font-semibold">Welcome to PM Second-Brain</h1>
            <p className="text-xs text-text-muted">Let&apos;s set up where your projects will live.</p>
          </div>
        </div>

        <div className="space-y-3">
          <label className="block text-sm font-medium">Data folder</label>
          <p className="text-xs text-text-muted">
            Your projects, notes, decisions, and deliverables will be stored here.
            Pick a place you back up regularly (Dropbox, iCloud, OneDrive all work).
          </p>
          <div className="flex gap-2">
            <input
              type="text"
              className="flex-1 px-3 py-2 rounded-lg bg-bg border border-border font-mono text-sm"
              value={dataDir}
              onChange={(e) => setDataDir(e.target.value)}
              placeholder="~/PMSecondBrain"
            />
            <button
              onClick={pickFolder}
              className="px-3 py-2 rounded-lg border border-border bg-bg hover:bg-surface flex items-center gap-2 text-sm cursor-pointer"
            >
              <FolderOpen size={14} /> Browse
            </button>
          </div>
        </div>

        <div className="flex items-start gap-3 p-3 rounded-lg bg-bg">
          <input
            type="checkbox"
            id="copy-example"
            checked={copyExample}
            onChange={(e) => setCopyExample(e.target.checked)}
            className="mt-0.5"
          />
          <label htmlFor="copy-example" className="text-sm cursor-pointer flex-1">
            <span className="font-medium">Copy sample project</span>
            <span className="block text-xs text-text-muted mt-0.5">
              Adds <code className="font-mono bg-surface px-1 rounded">example-alpha-launch</code> with
              tasks, decisions, RAID, and meetings so you can explore before you start.
            </span>
          </label>
        </div>

        {error && (
          <div className="flex items-start gap-2 p-3 rounded-lg bg-danger/10 text-danger text-sm">
            <AlertCircle size={14} className="mt-0.5 shrink-0" /> {error}
          </div>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <button
            onClick={submit}
            disabled={submitting || !dataDir}
            className="px-5 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 disabled:opacity-50 cursor-pointer flex items-center gap-2"
          >
            {submitting ? "Setting up..." : (
              <><CheckCircle2 size={14} /> Get started</>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
