"""Project-management primitives for the PM second-brain harness."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from core.agent_loop import StepOutcome
from core.memory import PROJECTS, create_project, list_projects


def _project_dir(slug: str) -> Path:
    p = PROJECTS / slug
    if not p.exists():
        raise FileNotFoundError(f"Project not found: {slug}. Available: {list_projects()}")
    return p


def _stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


_DECISION_TEMPLATE = """\n## {date} — {title}\n
**Status**: {status}
**Context**: {context}
**Decision**: {decision}
**Consequences**: {consequences}
**Owner**: {owner}
"""


def log_decision(args, anchor):
    slug = args["project"]
    p = _project_dir(slug) / "decisions.md"
    block = _DECISION_TEMPLATE.format(
        date=_stamp(),
        title=args.get("title", "Untitled decision"),
        status=args.get("status", "Accepted"),
        context=args.get("context", "(no context provided)"),
        decision=args.get("decision", "(no decision recorded)"),
        consequences=args.get("consequences", "(no consequences listed)"),
        owner=args.get("owner", "(unassigned)"),
    )
    if p.exists():
        with p.open("a", encoding="utf-8") as f:
            f.write(block)
    else:
        p.write_text("# Decision Log\n" + block, encoding="utf-8")
    return StepOutcome({"status": "success", "appended_to": str(p)}, next_prompt=anchor)


_MEETING_TEMPLATE = """# {title}
- Date: {date}
- Attendees: {attendees}
- Project: {project}

## Notes
{notes}

## Decisions
{decisions}

## Action Items
{actions}

## Open Questions
{questions}
"""


def log_meeting(args, anchor):
    slug = args.get("project")
    if slug:
        meet_dir = _project_dir(slug) / "meetings"
    else:
        meet_dir = PROJECTS / "_general" / "meetings"
    meet_dir.mkdir(parents=True, exist_ok=True)
    title = args.get("title", "untitled-meeting")
    fname = f"{datetime.now():%Y-%m-%d}_{re.sub(r'[^a-z0-9-]+', '-', title.lower()).strip('-')}.md"
    body = _MEETING_TEMPLATE.format(
        title=args.get("title", "Untitled Meeting"),
        date=args.get("date", _stamp()),
        attendees=", ".join(args.get("attendees", []) or []) or "(unspecified)",
        project=slug or "(general)",
        notes=args.get("notes", "(no notes)"),
        decisions=args.get("decisions", "(none)"),
        actions=args.get("actions", "(none)"),
        questions=args.get("questions", "(none)"),
    )
    (meet_dir / fname).write_text(body, encoding="utf-8")
    return StepOutcome({"status": "success", "path": str(meet_dir / fname)}, next_prompt=anchor)


TASK_TABLE_HEADER = "| ID | Status | Owner | Due | Title |"
TASK_TABLE_DIVIDER = "|----|--------|-------|-----|-------|"


def _read_tasks(p: Path) -> list[dict]:
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("|") and not line.startswith("|--") and "ID" not in line:
            parts = [x.strip() for x in line.strip("|").split("|")]
            if len(parts) >= 5:
                rows.append({"id": parts[0], "status": parts[1], "owner": parts[2],
                              "due": parts[3], "title": parts[4]})
    return rows


def _write_tasks(p: Path, rows: list[dict]):
    lines = ["# Tasks", "", TASK_TABLE_HEADER, TASK_TABLE_DIVIDER]
    for r in rows:
        lines.append(f"| {r.get('id','')} | {r.get('status','')} | {r.get('owner','')} | "
                     f"{r.get('due','')} | {r.get('title','')} |")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_tasks(args, anchor):
    slug = args["project"]
    p = _project_dir(slug) / "tasks.md"
    rows = _read_tasks(p)
    op = args.get("op", "add")
    if op == "add":
        new_id = args.get("id") or f"T{len(rows)+1:03d}"
        rows.append({"id": new_id, "status": args.get("status", "OPEN"),
                     "owner": args.get("owner", ""), "due": args.get("due", ""),
                     "title": args.get("title", "")})
    elif op in ("update", "close", "delete"):
        tid = args.get("id")
        if not tid:
            return StepOutcome({"status": "error", "msg": "id required"}, next_prompt=anchor)
        idx = next((i for i, r in enumerate(rows) if r["id"] == tid), -1)
        if idx < 0:
            return StepOutcome({"status": "error", "msg": f"Task {tid} not found"}, next_prompt=anchor)
        if op == "delete":
            rows.pop(idx)
        elif op == "close":
            rows[idx]["status"] = "DONE"
        else:
            for k in ("status", "owner", "due", "title"):
                if k in args:
                    rows[idx][k] = args[k]
    _write_tasks(p, rows)
    return StepOutcome({"status": "success", "count": len(rows)}, next_prompt=anchor)


def status_report(args, anchor):
    slug = args["project"]
    pdir = _project_dir(slug)
    tasks = _read_tasks(pdir / "tasks.md")
    open_t = [t for t in tasks if t["status"].upper() != "DONE"]
    done_t = [t for t in tasks if t["status"].upper() == "DONE"]
    decisions = ""
    if (pdir / "decisions.md").exists():
        text = (pdir / "decisions.md").read_text(encoding="utf-8")
        decisions = "\n".join(text.split("## ")[-5:])
    meet_dir = pdir / "meetings"
    meetings = []
    if meet_dir.exists():
        meetings = sorted([m.name for m in meet_dir.glob("*.md")], reverse=True)[:3]
    out_path = pdir / "deliverables" / f"status_{datetime.now():%Y%m%d}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join([
        f"# Status — {slug} ({_stamp()})", "",
        f"- Open: {len(open_t)} | Done: {len(done_t)}", "",
        "## Open tasks",
        *[f"- [{t['id']}] {t['title']} ({t['status']}, owner: {t['owner']})" for t in open_t[:20]],
        "", "## Recent decisions", decisions or "(none)",
        "", "## Recent meetings",
        *([f"- {m}" for m in meetings] or ["(none)"]),
    ]), encoding="utf-8")
    return StepOutcome({"status": "success", "path": str(out_path),
                         "open": len(open_t), "done": len(done_t)}, next_prompt=anchor)


RAID_HEADER = """# RAID Log
Risks · Assumptions · Issues · Dependencies.

| Type | ID | Description | Severity | Owner | Mitigation | Status |
|------|----|-------------|----------|-------|-----------|--------|
"""


def raid_review(args, anchor):
    slug = args["project"]
    p = _project_dir(slug) / "raid.md"
    if not p.exists():
        p.write_text(RAID_HEADER, encoding="utf-8")
    op = args.get("op", "show")
    if op == "show":
        return StepOutcome(p.read_text(encoding="utf-8"), next_prompt=anchor)
    if op == "add":
        kind = args.get("type", "Risk")
        rid = args.get("id", f"{kind[:1]}{datetime.now():%H%M%S}")
        line = (f"| {kind} | {rid} | {args.get('description','')} | "
                f"{args.get('severity','M')} | {args.get('owner','')} | "
                f"{args.get('mitigation','')} | {args.get('status','OPEN')} |\n")
        with p.open("a", encoding="utf-8") as f:
            f.write(line)
        return StepOutcome({"status": "success", "id": rid}, next_prompt=anchor)
    return StepOutcome({"status": "error", "msg": f"unknown op: {op}"}, next_prompt=anchor)
