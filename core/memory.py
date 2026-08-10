"""Layered memory and project storage."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Iterable

from core.config import get_data_dir

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_ROOT = ROOT / "projects"
DATA_ROOT = get_data_dir()
PROJECTS = DATA_ROOT / "projects" if DATA_ROOT != ROOT else ROOT / "projects"

# User-specific data lives under the data dir, not the repo
_USER_MEM = DATA_ROOT / "memory"
EPISODES = _USER_MEM / "episodes" / "sessions.jsonl"
ACCESS_STATS = _USER_MEM / "file_access_stats.json"

# Repo-bundled reference memory (read-only)
_REPO_MEM = ROOT / "memory"
# NOTE: backward-compat alias used by tools/working_memory_tools.py
MEM = _REPO_MEM


def get_global_memory() -> str:
    parts = [f"\n[Memory Root] {_USER_MEM}\n"]
    # Read from repo reference memory if it exists
    for mem_root in (_REPO_MEM, _USER_MEM):
        fixed = mem_root / "L1_insight" / "fixed_structure.md"
        insight = mem_root / "L1_insight" / "insight_index.md"
        if fixed.exists():
            parts.append(fixed.read_text(encoding="utf-8"))
        if insight.exists():
            parts.append("\n--- L1 Insight (auto-injected) ---\n" + insight.read_text(encoding="utf-8"))
    parts.append("\n[Active Projects]\n" + _list_projects())
    return "\n".join(parts)


def _list_projects() -> str:
    if not PROJECTS.exists():
        return "(none)"
    rows = []
    for project in sorted(PROJECTS.iterdir()):
        if not project.is_dir() or project.name.startswith((".", "_")):
            continue
        brief = project / "brief.md"
        first_line = ""
        if brief.exists():
            with brief.open(encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        first_line = line[:80]
                        break
        rows.append(f"  - {project.name}: {first_line}" if first_line else f"  - {project.name}")
    return "\n".join(rows) if rows else "(none — use new_project to create one)"


def append_episode(
    summary: str,
    kind: str = "session",
    project: str | None = None,
    tags: Iterable[str] = (),
    *,
    outcome: str = "",
    turns: int = 0,
    tools_used: Iterable[str] = (),
    errors: Iterable[str] = (),
    reflection: str = "",
    importance: int = 0,
) -> None:
    EPISODES.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "kind": kind,
        "project": project,
        "tags": list(tags),
        "summary": summary,
    }
    # Rich fields — only written when non-empty to keep old episodes compact
    if outcome:
        record["outcome"] = outcome
    if turns:
        record["turns"] = turns
    if tools_used:
        record["tools_used"] = list(tools_used)
    if errors:
        record["errors"] = list(errors)
    if reflection:
        record["reflection"] = reflection
    if importance:
        record["importance"] = importance
    with EPISODES.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_episodes(limit: int = 50, project: str | None = None) -> list[dict]:
    if not EPISODES.exists():
        return []
    out = []
    with EPISODES.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except Exception:
                continue
            if project and record.get("project") != project:
                continue
            out.append(record)
    return out[-limit:]


def log_access(path: str | os.PathLike) -> None:
    path = str(path)
    if "memory" not in path and "projects" not in path:
        return
    ACCESS_STATS.parent.mkdir(parents=True, exist_ok=True)
    try:
        stats = json.loads(ACCESS_STATS.read_text(encoding="utf-8")) if ACCESS_STATS.exists() else {}
    except Exception:
        stats = {}
    name = os.path.basename(path)
    record = stats.get(name, {"count": 0})
    record["count"] = record.get("count", 0) + 1
    record["last"] = datetime.now().strftime("%Y-%m-%d")
    stats[name] = record
    ACCESS_STATS.write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")


def search_memory(query: str, layers: tuple[str, ...] = ("L1_insight", "L2_facts", "L3_sops", "L4_episodes"), include_projects: bool = True, max_hits: int = 20) -> list[dict]:
    query = query.lower()
    if not query:
        return []
    # Search both repo reference memory and user memory
    roots = []
    for mem_root in (_REPO_MEM, _USER_MEM):
        roots.extend(mem_root / layer for layer in layers)
    if include_projects:
        roots.append(PROJECTS)
    hits: list[dict] = []
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in (".md", ".txt", ".json", ".jsonl"):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace").lower()
            except Exception:
                continue
            count = text.count(query)
            if count:
                index = text.find(query)
                start = max(0, index - 60)
                end = min(len(text), index + 120)
                hits.append({
                    "path": str(path.relative_to(ROOT)) if str(path).startswith(str(ROOT)) else str(path),
                    "hits": count,
                    "snippet": text[start:end].replace("\n", " "),
                })
    hits.sort(key=lambda item: -item["hits"])
    return hits[:max_hits]


TEMPLATE_FILES = ("brief.md", "plan.md", "tasks.md", "decisions.md", "raid.md", "stakeholders.md", "retro.md")


def create_project(slug: str, title: str, one_liner: str = "", source_path: str = "", folder_template: str = "") -> Path:
    slug = re.sub(r"[^a-z0-9_-]+", "-", slug.lower()).strip("-")
    if not slug:
        raise ValueError("Empty project slug after normalization.")
    PROJECTS.mkdir(parents=True, exist_ok=True)
    destination = PROJECTS / slug
    if destination.exists():
        raise FileExistsError(f"Project already exists: {destination}")
    if source_path:
        src = Path(source_path)
        if not src.is_dir():
            raise FileNotFoundError(f"Source folder not found: {source_path}")
        import shutil
        shutil.copytree(src, destination)
    else:
        template = PROJECTS / "_template"
        if not template.exists():
            template = TEMPLATES_ROOT / "_template"
        if not template.exists():
            raise FileNotFoundError(f"Missing template: {template}")
        import shutil
        shutil.copytree(template, destination)
    brief = destination / "brief.md"
    if brief.exists():
        body = brief.read_text(encoding="utf-8")
        body = body.replace("{{TITLE}}", title).replace("{{ONE_LINER}}", one_liner)
        body = body.replace("{{CREATED}}", datetime.now().strftime("%Y-%m-%d"))
        brief.write_text(body, encoding="utf-8")
    # Scaffold user folder structure from template preset
    if folder_template:
        from core.project_templates import scaffold_folders
        scaffold_folders(destination, folder_template)
    return destination


def delete_project(slug: str, remove_local: bool = False) -> None:
    p = PROJECTS / slug
    if not p.exists():
        raise FileNotFoundError(f"Project not found: {slug}")
    import shutil
    if remove_local:
        shutil.rmtree(p)
    else:
        dest = PROJECTS / f"_archived_{slug}"
        if dest.exists():
            shutil.rmtree(dest)
        p.rename(dest)


def list_projects() -> list[str]:
    if not PROJECTS.exists():
        return []
    return [project.name for project in sorted(PROJECTS.iterdir()) if project.is_dir() and not project.name.startswith((".", "_"))]
