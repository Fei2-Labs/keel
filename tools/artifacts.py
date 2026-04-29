"""Artifact generation: PPT, Excel, Gantt (HTML+Excel), Risk matrix."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from core.agent_loop import StepOutcome
from core.memory import PROJECTS


def _project_dir(slug: str) -> Path:
    p = PROJECTS / slug
    if not p.exists():
        raise FileNotFoundError(f"Project not found: {slug}")
    return p


def _deliverables(slug: str) -> Path:
    d = _project_dir(slug) / "deliverables"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d")


TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


def _find_template(kind: str, name: str | None) -> Path | None:
    d = TEMPLATES / kind
    if not d.exists():
        return None
    if name:
        t = d / name
        return t if t.exists() else None
    files = sorted(d.glob(f"*.{kind.replace('ppt','pptx').replace('xlsx','xlsx')}"))
    return files[0] if files else None


# ---- PPT ----

def generate_ppt(args: dict, anchor: str) -> StepOutcome:
    slug = args.get("project", "")
    if not slug:
        return StepOutcome({"status": "error", "msg": "project required"}, next_prompt=anchor)
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
    except ImportError:
        return StepOutcome({"status": "error", "msg": "python-pptx not installed"}, next_prompt=anchor)

    template = _find_template("ppt", args.get("template"))
    prs = Presentation(str(template)) if template else Presentation()

    title = args.get("title", f"Project {slug} — Status")
    slides_data = args.get("slides") or []
    if isinstance(slides_data, str):
        try:
            slides_data = json.loads(slides_data)
        except json.JSONDecodeError:
            slides_data = [{"title": "Content", "body": slides_data}]

    if not slides_data:
        pdir = _project_dir(slug)
        slides_data = [{"title": title, "body": "Auto-generated status presentation"}]
        if (pdir / "tasks.md").exists():
            slides_data.append({"title": "Tasks", "body": (pdir / "tasks.md").read_text(encoding="utf-8")[:2000]})
        if (pdir / "raid.md").exists():
            slides_data.append({"title": "RAID", "body": (pdir / "raid.md").read_text(encoding="utf-8")[:2000]})

    for sd in slides_data:
        layout = prs.slide_layouts[1] if len(prs.slide_layouts) > 1 else prs.slide_layouts[0]
        slide = prs.slides.add_slide(layout)
        if slide.placeholders:
            slide.placeholders[0].text = sd.get("title", "")
            if len(slide.placeholders) > 1:
                slide.placeholders[1].text = sd.get("body", "")[:3000]

    out = _deliverables(slug) / f"presentation_{_stamp()}.pptx"
    prs.save(str(out))
    return StepOutcome({"status": "success", "path": str(out)}, next_prompt=anchor)


# ---- Excel ----

def generate_excel(args: dict, anchor: str) -> StepOutcome:
    slug = args.get("project", "")
    if not slug:
        return StepOutcome({"status": "error", "msg": "project required"}, next_prompt=anchor)
    try:
        from openpyxl import load_workbook, Workbook
        from openpyxl.styles import Font, PatternFill
    except ImportError:
        return StepOutcome({"status": "error", "msg": "openpyxl not installed"}, next_prompt=anchor)

    template = _find_template("xlsx", args.get("template"))
    wb = load_workbook(str(template)) if template else Workbook()

    title = args.get("title", f"{slug} Report")
    rows = args.get("rows") or []
    if isinstance(rows, str):
        try:
            rows = json.loads(rows)
        except json.JSONDecodeError:
            rows = []

    if not rows:
        pdir = _project_dir(slug)
        if (pdir / "tasks.md").exists():
            for line in (pdir / "tasks.md").read_text(encoding="utf-8").splitlines():
                if line.startswith("|") and "ID" not in line and not line.startswith("|--"):
                    parts = [x.strip() for x in line.strip("|").split("|")]
                    if len(parts) >= 5:
                        rows.append(parts)

    ws = wb.active or wb.create_sheet()
    ws.title = title[:31]
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    headers = args.get("headers") or ["ID", "Status", "Owner", "Due", "Title"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.fill = header_fill
        cell.font = header_font
    for r_idx, row in enumerate(rows, 2):
        if isinstance(row, dict):
            row = [row.get(h, "") for h in headers]
        for c_idx, val in enumerate(row, 1):
            ws.cell(row=r_idx, column=c_idx, value=val)

    out = _deliverables(slug) / f"report_{_stamp()}.xlsx"
    wb.save(str(out))
    return StepOutcome({"status": "success", "path": str(out)}, next_prompt=anchor)


# ---- Gantt ----

def generate_gantt(args: dict, anchor: str) -> StepOutcome:
    slug = args.get("project", "")
    if not slug:
        return StepOutcome({"status": "error", "msg": "project required"}, next_prompt=anchor)

    tasks = args.get("tasks") or []
    if isinstance(tasks, str):
        try:
            tasks = json.loads(tasks)
        except json.JSONDecodeError:
            tasks = []

    if not tasks:
        return StepOutcome({"status": "error", "msg": "tasks list required (each: {name, start, end})"}, next_prompt=anchor)

    out_dir = _deliverables(slug)
    html_path = out_dir / f"gantt_{_stamp()}.html"

    try:
        import plotly.figure_factory as ff
        df = [dict(Task=t["name"], Start=t["start"], Finish=t["end"], Resource=t.get("owner", "")) for t in tasks]
        fig = ff.create_gantt(df, index_col="Resource", show_colorbar=True, group_tasks=True, title=f"{slug} — Delivery Plan")
        fig.write_html(str(html_path))
    except Exception as e:
        return StepOutcome({"status": "error", "msg": str(e)}, next_prompt=anchor)

    xlsx_path = out_dir / f"gantt_{_stamp()}.xlsx"
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font
        wb = Workbook()
        ws = wb.active
        ws.title = "Gantt"
        headers = ["Task", "Owner", "Start", "End"]
        hfill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        hfont = Font(color="FFFFFF", bold=True)
        for c, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=c, value=h)
            cell.fill = hfill
            cell.font = hfont
        for r, t in enumerate(tasks, 2):
            ws.cell(row=r, column=1, value=t["name"])
            ws.cell(row=r, column=2, value=t.get("owner", ""))
            ws.cell(row=r, column=3, value=t["start"])
            ws.cell(row=r, column=4, value=t["end"])
        wb.save(str(xlsx_path))
    except Exception:
        xlsx_path = None

    result = {"status": "success", "html": str(html_path)}
    if xlsx_path:
        result["xlsx"] = str(xlsx_path)
    return StepOutcome(result, next_prompt=anchor)


# ---- Risk Matrix ----

def generate_risk_matrix(args: dict, anchor: str) -> StepOutcome:
    slug = args.get("project", "")
    if not slug:
        return StepOutcome({"status": "error", "msg": "project required"}, next_prompt=anchor)

    pdir = _project_dir(slug)
    raid_path = pdir / "raid.md"
    risks = []
    if raid_path.exists():
        for line in raid_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("| Risk"):
                parts = [x.strip() for x in line.strip("|").split("|")]
                if len(parts) >= 7:
                    risks.append({"id": parts[1], "desc": parts[2], "severity": parts[3], "owner": parts[4], "mitigation": parts[5], "status": parts[6]})

    override = args.get("risks")
    if override:
        if isinstance(override, str):
            try:
                risks = json.loads(override)
            except json.JSONDecodeError:
                pass
        else:
            risks = override

    out_dir = _deliverables(slug)

    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font
        wb = Workbook()
        ws = wb.active
        ws.title = "Risk Matrix"
        headers = ["ID", "Description", "Severity", "Owner", "Mitigation", "Status"]
        hfill = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
        hfont = Font(color="FFFFFF", bold=True)
        sev_colors = {"H": "FFC7CE", "M": "FFEB9C", "L": "C6EFCE"}
        for c, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=c, value=h)
            cell.fill = hfill
            cell.font = hfont
        for r, risk in enumerate(risks, 2):
            ws.cell(row=r, column=1, value=risk.get("id", ""))
            ws.cell(row=r, column=2, value=risk.get("desc", risk.get("description", "")))
            sev = risk.get("severity", "M")
            cell = ws.cell(row=r, column=3, value=sev)
            cell.fill = PatternFill(start_color=sev_colors.get(sev, "FFFFFF"), end_color=sev_colors.get(sev, "FFFFFF"), fill_type="solid")
            ws.cell(row=r, column=4, value=risk.get("owner", ""))
            ws.cell(row=r, column=5, value=risk.get("mitigation", ""))
            ws.cell(row=r, column=6, value=risk.get("status", ""))
        xlsx_path = out_dir / f"risk_matrix_{_stamp()}.xlsx"
        wb.save(str(xlsx_path))
    except ImportError:
        return StepOutcome({"status": "error", "msg": "openpyxl not installed"}, next_prompt=anchor)

    return StepOutcome({"status": "success", "path": str(xlsx_path), "risks": len(risks)}, next_prompt=anchor)
