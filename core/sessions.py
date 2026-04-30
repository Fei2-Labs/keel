"""Session persistence and compaction helpers.

Keel's "session state" lives as text summaries in `runtime.history` plus a
`handler.working` slot dict. This module gives users explicit controls over
that state — save/load to disk, compact via the current LLM client, and
rewind by dropping recent entries — mirroring Claude Code's /clear,
/compact, /rewind primitives without requiring full message-level threading.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from core.memory import DATA_ROOT, ROOT

SESSIONS_DIR = (DATA_ROOT if DATA_ROOT != ROOT else ROOT) / "memory" / "sessions"
SESSION_FILE_VERSION = 1
_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _normalize_name(name: str) -> str:
    cleaned = _SLUG_RE.sub("-", name.strip()).strip("-")
    if not cleaned:
        raise ValueError("Empty session name after normalization.")
    return cleaned


def _path_for(name: str) -> Path:
    return SESSIONS_DIR / f"{_normalize_name(name)}.json"


def save_session(name: str, history: list[str], working: dict[str, Any]) -> Path:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    path = _path_for(name)
    # Drop internal/transient keys (e.g. `_compact_advised`) — they should be
    # recomputed per-handler, not persisted across runs.
    cleaned_working = {k: v for k, v in working.items() if not k.startswith("_")}
    payload = {
        "version": SESSION_FILE_VERSION,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "history": list(history),
        "working": cleaned_working,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_session(name: str) -> dict[str, Any]:
    path = _path_for(name)
    if not path.exists():
        raise FileNotFoundError(f"Session not found: {path.name}")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        "history": list(data.get("history") or []),
        "working": dict(data.get("working") or {}),
        "saved_at": data.get("saved_at", ""),
    }


def list_sessions() -> list[dict[str, Any]]:
    if not SESSIONS_DIR.exists():
        return []
    out = []
    for path in sorted(SESSIONS_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({
            "name": path.stem,
            "saved_at": data.get("saved_at", ""),
            "history_lines": len(data.get("history") or []),
            "working_keys": list((data.get("working") or {}).keys()),
        })
    return out


_COMPACT_PROMPT = """You are summarizing a developer's working session for context handoff.
The history below is a chronological list of short turn-summaries.
Produce a 4-8 sentence digest covering: what task was underway, key files/projects touched,
decisions made, and unresolved threads. Be specific. Drop debugging noise.
{hint_block}
History:
{history_text}

Output the digest only — no preamble."""


def compact_history(client, history: list[str], hint: str = "") -> str:
    """Call the current LLM client to compress history into one summary line.

    Returns the compacted summary text. Caller is responsible for replacing
    the live history with `["[Compacted] " + summary]`.
    """
    if not history:
        return ""
    hint_block = f"\nFocus hint from user: {hint}\n" if hint.strip() else ""
    prompt = _COMPACT_PROMPT.format(
        hint_block=hint_block,
        history_text="\n".join(history),
    )
    messages = [
        {"role": "system", "content": "You compress conversation history into precise digests."},
        {"role": "user", "content": prompt},
    ]
    chunks: list[str] = []
    response = None
    gen = client.chat(messages=messages, tools=None)
    try:
        while True:
            chunk = next(gen)
            if isinstance(chunk, str):
                chunks.append(chunk)
    except StopIteration as exc:
        response = exc.value
    text = (getattr(response, "content", "") or "").strip() or "".join(chunks).strip()
    return text or "(empty digest)"


def rewind(history: list[str], n: int = 1) -> list[str]:
    """Drop the last N entries; returns a new list."""
    if n <= 0:
        return list(history)
    if n >= len(history):
        return []
    return list(history[:-n])
