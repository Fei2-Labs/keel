"""Auto-refactor oversized docs by splitting at ## headings.

Runs post-crystallize. Scans target directories for markdown files
exceeding a line threshold, splits them into a same-name subdirectory,
and rewrites the original as a router file.
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

LINE_THRESHOLD = 150
TARGET_DIRS = ["projects/*/docs", "memory/L3_sops"]
NOTIFICATIONS_PATH = Path("memory/notifications.md")


def _find_target_files(base: Path) -> list[Path]:
    """Glob target directories for .md files."""
    files: list[Path] = []
    for pattern in TARGET_DIRS:
        files.extend(base.glob(f"{pattern}/**/*.md"))
        files.extend(base.glob(f"{pattern}/*.md"))
    # Deduplicate
    return list(set(files))


def _parse_sections(content: str) -> list[tuple[str, str]]:
    """Split content by ## headings. Returns [(heading, body), ...]."""
    parts = re.split(r"^(## .+)$", content, flags=re.MULTILINE)
    sections: list[tuple[str, str]] = []
    # parts[0] is content before first ##
    preamble = parts[0].strip()
    if preamble:
        sections.append(("_preamble", preamble))
    # Remaining parts alternate: heading, body, heading, body...
    for i in range(1, len(parts), 2):
        heading = parts[i].strip()
        body = parts[i + 1].strip() if i + 1 < len(parts) else ""
        sections.append((heading, body))
    return sections


def _slugify(heading: str) -> str:
    """Convert a ## heading to a filename slug."""
    text = heading.lstrip("#").strip()
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60] or "section"


def _build_router(original_name: str, sections: list[tuple[str, str, str]]) -> str:
    """Build a router file linking to split sub-files."""
    lines = [f"# {original_name}", "", "This document has been split into focused sub-files:", ""]
    for heading, _body, filename in sections:
        label = heading.lstrip("#").strip() if heading != "_preamble" else "Overview"
        lines.append(f"- [{label}]({original_name}/{filename})")
    lines.append("")
    return "\n".join(lines)


def _append_notification(base: Path, message: str) -> None:
    """Append a notification entry."""
    path = base / NOTIFICATIONS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = f"- [{timestamp}] {message}\n"
    if path.exists():
        path.write_text(path.read_text() + entry)
    else:
        path.write_text(f"# Pending Notifications\n\n{entry}")


def refactor_file(file_path: Path) -> str | None:
    """Split a single file if it exceeds threshold. Returns action description or None."""
    content = file_path.read_text(encoding="utf-8")
    lines = content.splitlines()
    if len(lines) <= LINE_THRESHOLD:
        return None
    sections = _parse_sections(content)
    # Need at least 2 splittable sections (excluding preamble)
    real_sections = [s for s in sections if s[0] != "_preamble"]
    if len(real_sections) < 2:
        return None
    # Create subdirectory
    stem = file_path.stem
    sub_dir = file_path.parent / stem
    sub_dir.mkdir(parents=True, exist_ok=True)
    # Write each section
    written: list[tuple[str, str, str]] = []
    for heading, body in sections:
        if heading == "_preamble":
            filename = "overview.md"
        else:
            filename = _slugify(heading) + ".md"
        sub_path = sub_dir / filename
        section_content = f"{heading}\n\n{body}\n" if heading != "_preamble" else f"# Overview\n\n{body}\n"
        sub_path.write_text(section_content, encoding="utf-8")
        written.append((heading, body, filename))
    # Rewrite original as router
    router = _build_router(stem, written)
    file_path.write_text(router, encoding="utf-8")
    return f"Split `{file_path.name}` ({len(lines)} lines) → {len(written)} files in `{stem}/`"


def scan_and_refactor(base: Path) -> list[str]:
    """Scan target dirs and refactor oversized docs. Returns list of actions."""
    actions: list[str] = []
    files = _find_target_files(base)
    for f in sorted(files):
        # Skip files inside already-split directories (routers)
        if any(p.suffix == ".md" and p.stem == f.parent.name for p in [f.parent.parent / f"{f.parent.name}.md"]):
            continue
        result = refactor_file(f)
        if result:
            actions.append(result)
    if actions:
        for action in actions:
            _append_notification(base, action)
    return actions


def read_and_clear_notifications(base: Path) -> str:
    """Read pending notifications and clear the file. Returns content or empty string."""
    path = base / NOTIFICATIONS_PATH
    if not path.exists():
        return ""
    content = path.read_text(encoding="utf-8").strip()
    if not content or content == "# Pending Notifications":
        return ""
    # Clear the file
    path.write_text("# Pending Notifications\n")
    return content
