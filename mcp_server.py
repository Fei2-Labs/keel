"""Keel MCP server — exposes PM tools to Kiro CLI via stdio."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from core.memory import (
    PROJECTS, create_project, delete_project, list_projects,
    search_memory, append_episode, read_episodes,
)
from core.project_templates import list_templates as _list_project_templates
from core.skills import list_skills as _list_skills, load_skill, create_skill
from tools import pm_tools, artifacts
from tools.onboard import scan_and_copy, build_extraction_prompt

mcp = FastMCP("keel", instructions=(
    "You are Keel, an LLM-powered assistant for project managers and business analysts. "
    "Help users manage projects, log decisions, track tasks, generate deliverables, "
    "and search project memory. Be concise and action-oriented."
))


# ---- Projects ----

@mcp.tool()
def keel_list_projects() -> str:
    """List all Keel projects."""
    projects = list_projects()
    if not projects:
        return "No projects yet. Use keel_create_project to create one."
    return "\n".join(f"- {p}" for p in projects)


@mcp.tool()
def keel_list_project_templates() -> str:
    """List available project folder structure templates."""
    templates = _list_project_templates()
    return "\n".join(f"- {t['key']}: {t['name']} — {t['description']}" for t in templates)


@mcp.tool()
def keel_create_project(slug: str, title: str, one_liner: str = "", folder_template: str = "") -> str:
    """Create a new project. Slug must be lowercase-hyphenated."""
    try:
        p = create_project(slug, title, one_liner, folder_template=folder_template)
        return f"Created project '{slug}' at {p}"
    except (FileExistsError, ValueError) as e:
        return f"Error: {e}"


@mcp.tool()
def keel_get_project(slug: str) -> str:
    """Get project details including brief, tasks, decisions, and RAID."""
    p = PROJECTS / slug
    if not p.exists():
        return f"Project '{slug}' not found."
    parts = [f"# {slug}\n"]
    for f in ("brief.md", "tasks.md", "decisions.md", "raid.md", "stakeholders.md"):
        fp = p / f
        if fp.exists():
            content = fp.read_text(encoding="utf-8")[:2000]
            parts.append(f"## {f}\n{content}\n")
    return "\n".join(parts)


@mcp.tool()
def keel_delete_project(slug: str, remove_local: bool = False) -> str:
    """Delete or archive a project. Set remove_local=true to permanently delete."""
    try:
        delete_project(slug, remove_local=remove_local)
        action = "deleted" if remove_local else "archived"
        return f"Project '{slug}' {action}."
    except FileNotFoundError as e:
        return f"Error: {e}"


# ---- PM Tools ----

@mcp.tool()
def keel_log_decision(project: str, title: str, decision: str, context: str = "", owner: str = "") -> str:
    """Log a project decision to the decisions log."""
    r = pm_tools.log_decision({"project": project, "title": title, "decision": decision, "context": context, "owner": owner, "status": "Accepted"}, anchor="")
    return json.dumps(r.data, default=str)


@mcp.tool()
def keel_log_meeting(project: str, title: str, notes: str, date: str = "", attendees: str = "", decisions: str = "", actions: str = "") -> str:
    """Log meeting notes with attendees, decisions, and action items."""
    r = pm_tools.log_meeting({"project": project, "title": title, "notes": notes, "date": date, "attendees": [a.strip() for a in attendees.split(",") if a.strip()], "decisions": decisions, "actions": actions}, anchor="")
    return json.dumps(r.data, default=str)


@mcp.tool()
def keel_update_tasks(project: str, op: str = "add", title: str = "", status: str = "", owner: str = "", due: str = "", task_id: str = "") -> str:
    """Add or update a task. op: add|update|complete."""
    r = pm_tools.update_tasks({"project": project, "op": op, "title": title, "status": status, "owner": owner, "due": due, "id": task_id}, anchor="")
    return json.dumps(r.data, default=str)


@mcp.tool()
def keel_status_report(project: str) -> str:
    """Generate a status report for a project."""
    r = pm_tools.status_report({"project": project}, anchor="")
    return json.dumps(r.data, default=str)


@mcp.tool()
def keel_raid_review(project: str, op: str = "show", category: str = "", item: str = "", owner: str = "", status: str = "Open") -> str:
    """Review or add RAID items (Risks, Assumptions, Issues, Dependencies)."""
    r = pm_tools.raid_review({"project": project, "op": op, "category": category, "item": item, "owner": owner, "status": status}, anchor="")
    data = r.data if isinstance(r.data, dict) else {"content": r.data}
    return json.dumps(data, default=str)


# ---- Artifacts ----

@mcp.tool()
def keel_generate_ppt(project: str, title: str = "", slides: str = "[]") -> str:
    """Generate a PowerPoint presentation from project data."""
    r = artifacts.generate_ppt({"project": project, "title": title, "slides": json.loads(slides)}, anchor="")
    return json.dumps(r.data, default=str)


@mcp.tool()
def keel_generate_excel(project: str, title: str = "") -> str:
    """Generate an Excel report from project data."""
    r = artifacts.generate_excel({"project": project, "title": title}, anchor="")
    return json.dumps(r.data, default=str)


@mcp.tool()
def keel_generate_gantt(project: str) -> str:
    """Generate a Gantt chart from project tasks."""
    r = artifacts.generate_gantt({"project": project, "tasks": []}, anchor="")
    return json.dumps(r.data, default=str)


@mcp.tool()
def keel_generate_risk_matrix(project: str) -> str:
    """Generate a risk matrix from the RAID log."""
    r = artifacts.generate_risk_matrix({"project": project}, anchor="")
    return json.dumps(r.data, default=str)


# ---- Memory ----

@mcp.tool()
def keel_search_memory(query: str, max_hits: int = 20) -> str:
    """Search across project memory, wiki, facts, and episodes."""
    hits = search_memory(query, max_hits=max_hits)
    if not hits:
        return "No results found."
    return "\n\n".join(f"**{h['path']}** ({h['hits']} hits)\n{h['snippet']}" for h in hits)


@mcp.tool()
def keel_ingest(project: str, content: str, title: str = "", kind: str = "note") -> str:
    """Ingest a note or content into a project."""
    import re
    from datetime import datetime
    p = PROJECTS / project
    if not p.exists():
        return f"Project '{project}' not found."
    t = title or "untitled"
    fname = f"{datetime.now():%Y-%m-%d}_{re.sub(r'[^a-z0-9-]+', '-', t.lower()).strip('-')}.md"
    dest = p / "notes"
    dest.mkdir(exist_ok=True)
    (dest / fname).write_text(content, encoding="utf-8")
    append_episode(f"Ingested {kind}: {t}", kind="ingest", project=project)
    return f"Ingested '{t}' → {dest / fname}"


@mcp.tool()
def keel_recent_activity(limit: int = 10) -> str:
    """Show recent activity across all projects."""
    episodes = read_episodes(limit=limit)
    if not episodes:
        return "No recent activity."
    return "\n".join(f"- [{e.get('ts', '')[:16]}] {e.get('summary', '')}" for e in episodes)


# ---- Onboarding ----

@mcp.tool()
def keel_onboard_project(source_dir: str, slug: str, title: str = "", one_liner: str = "") -> str:
    """Onboard an existing project folder into Keel. Scans the folder, copies all files to the project's notes/ directory, and returns a summary with text previews so you can extract tasks, decisions, risks, and other structure.

    Args:
        source_dir: Path to the existing folder of project materials.
        slug: Project name (lowercase-hyphenated, e.g. 'platform-migration').
        title: Human-readable project title.
        one_liner: Short project description.
    """
    manifest = scan_and_copy(source_dir, slug, title, one_liner)
    if "error" in manifest:
        return f"Error: {manifest['error']}"
    prompt = build_extraction_prompt(manifest)
    summary = (
        f"Onboarded {manifest['total_files']} files into project '{slug}'.\n"
        f"- {manifest['text_files']} text files (readable)\n"
        f"- {manifest['documents_converted']} documents converted to markdown (PDF/Word/Excel/PPT → .md)\n"
        f"- {manifest['documents_failed']} documents couldn't be converted\n"
        f"- {manifest['skipped_files']} other files (images, archives)\n"
        f"- All files copied to: {manifest['copied_to']}\n\n"
    )
    return summary + prompt


# ---- Skills ----

@mcp.tool()
def keel_list_skills() -> str:
    """List available Keel skills."""
    skills = _list_skills()
    if not skills:
        return "No skills available."
    return "\n".join(f"- **{s['name']}** ({s['source']}): {s['description']}" for s in skills)


@mcp.tool()
def keel_activate_skill(name: str) -> str:
    """Load a skill's instructions into context."""
    skill = load_skill(name)
    if not skill:
        return f"Skill '{name}' not found."
    return f"# Skill: {name}\n\n{skill['content']}"


@mcp.tool()
def keel_create_skill(name: str, content: str) -> str:
    """Create a new user skill with SKILL.md content."""
    path = create_skill(name, content)
    return f"Created skill '{name}' at {path}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
