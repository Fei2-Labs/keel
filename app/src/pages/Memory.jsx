import { useState } from "react";
import { api } from "../api";
import { Search, Loader2 } from "lucide-react";

export default function Memory() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);

  async function search() {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const res = await api.search(query);
      setResults(res.results || []);
    } catch (e) {
      setResults([{ path: "error", snippet: e.message }]);
    }
    setLoading(false);
  }

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <h1 className="text-xl font-semibold">Memory Search</h1>
      <div className="flex gap-2">
        <input value={query} onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && search()}
          placeholder="Search wiki, facts, episodes..." className="flex-1 border border-border rounded-xl px-4 py-2.5 text-sm bg-surface focus:outline-none focus:ring-2 focus:ring-primary/30" />
        <button onClick={search} disabled={loading}
          className="bg-primary text-white rounded-xl px-4 py-2.5 hover:bg-primary-light disabled:opacity-40 cursor-pointer">
          {loading ? <Loader2 size={16} className="animate-spin" /> : <Search size={16} />}
        </button>
      </div>
      {results.length > 0 && (
        <div className="space-y-3">
          {results.map((r, i) => (
            <div key={i} className="bg-surface border border-border rounded-xl p-4">
              <p className="text-xs font-mono text-primary mb-1">{r.path || r.layer || ""}</p>
              <p className="text-sm whitespace-pre-wrap">{r.snippet || r.content || JSON.stringify(r)}</p>
            </div>
          ))}
        </div>
      )}
      {results.length === 0 && !loading && query && (
        <p className="text-sm text-text-muted text-center mt-8">No results found.</p>
      )}
    </div>
  );
}
