"""Onboard an existing folder of project materials into a Keel project.

Binary documents (PDF, Word, Excel, PowerPoint) are converted to companion
.md files during onboarding so Keel never needs to re-read the originals.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from core.agent_loop import StepOutcome
from core.memory import PROJECTS, create_project, append_episode
from tools.doc_reader import READERS as DOC_READERS, extract_text

TEXT_EXTS = {
    ".md", ".txt", ".csv", ".json", ".yaml", ".yml", ".xml",
    ".html", ".htm", ".log", ".rst", ".adoc", ".org",
}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".bmp"}
ARCHIVE_EXTS = {".zip", ".tar", ".gz"}
MAX_TEXT_CHARS = 3000


def _classify(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in TEXT_EXTS:
        return "text"
    if ext in DOC_READERS:
        return "document"
    if ext in IMAGE_EXTS:
        return "image"
    if ext in ARCHIVE_EXTS:
        return "archive"
    return "unknown"


def _safe_read(path: Path, limit: int = MAX_TEXT_CHARS) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        return text[:limit] + ("\n...(truncated)" if len(text) > limit else "")
    except Exception as e:
        return f"(read error: {e})"


def _convert_document(src_file: Path, dest_md: Path) -> str | None:
    """Convert a binary document to a companion .md file. Returns the markdown or None."""
    md_text = extract_text(src_file)
    if md_text and not md_text.startswith("*(extraction failed"):
        header = f"<!-- Auto-converted from {src_file.name} during onboarding -->\n\n"
        dest_md.parent.mkdir(parents=True, exist_ok=True)
        dest_md.write_text(header + md_text, encoding="utf-8")
        return md_text
    return None


def scan_and_copy(source_dir: str, slug: str, title: str = "", one_liner: str = "") -> dict:
    """Scan source_dir, create project, copy files to notes/, convert documents to .md."""
    src = Path(source_dir).expanduser().resolve()
    if not src.is_dir():
        return {"error": f"Folder not found: {source_dir}"}

    proj = PROJECTS / slug
    if not proj.exists():
        create_project(slug, title or slug, one_liner)
    notes = proj / "notes"
    notes.mkdir(parents=True, exist_ok=True)

    files = []
    for root, _dirs, filenames in os.walk(src):
        _dirs[:] = [d for d in _dirs if not d.startswith(".")]
        for fname in filenames:
            if fname.startswith("."):
                continue
            full = Path(root) / fname
            rel = full.relative_to(src)
            kind = _classify(full)
            files.append({"rel": str(rel), "full": full, "kind": kind, "size": full.stat().st_size})

    if not files:
        return {"error": "No files found in source folder."}

    # Copy all files and convert documents to companion .md
    previews = []
    converted = []
    unconverted = []
    text_count = 0

    for f in files:
        dest = notes / f["rel"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f["full"], dest)

        if f["kind"] == "text":
            text_count += 1
            if len(previews) < 40:
                previews.append({"file": f["rel"], "content": _safe_read(f["full"])})

        elif f["kind"] == "document":
            # Convert to companion .md alongside the original
            md_path = dest.with_suffix(dest.suffix + ".md")
            md_text = _convert_document(f["full"], md_path)
            if md_text:
                converted.append(f["rel"])
                if len(previews) < 40:
                    preview = md_text[:MAX_TEXT_CHARS]
                    if len(md_text) > MAX_TEXT_CHARS:
                        preview += "\n...(truncated)"
                    previews.append({"file": f"{f['rel']} → .md", "content": preview})
            else:
                unconverted.append(f["rel"])

    skipped = [f["rel"] for f in files if f["kind"] in ("image", "archive", "unknown")]

    manifest = {
        "project": slug,
        "source": str(src),
        "total_files": len(files),
        "text_files": text_count,
        "documents_converted": len(converted),
        "documents_failed": len(unconverted),
        "skipped_files": len(skipped),
        "copied_to": str(notes),
        "converted_list": converted,
        "unconverted_list": unconverted,
        "skipped_list": skipped,
        "previews": previews,
    }

    append_episode(
        f"Onboarded {len(files)} files ({len(converted)} documents converted) from {src} into {slug}",
        kind="onboard", project=slug,
    )
    return manifest


EXTRACTION_PROMPT = """I just onboarded {total_files} files from an existing project folder into the Keel project "{project}".

- {text_count} text files (readable directly)
- {converted_count} documents converted to markdown (PDF, Word, Excel, PowerPoint → .md companion files)
- {unconverted_count} documents that couldn't be converted (user may need to paste content manually)
- {skipped_count} other files (images, archives — copied but not readable)

All converted documents now have a companion `.md` file next to the original in `notes/`. Keel should read the `.md` versions going forward and never re-read the originals.

Here are the file previews:

{previews}

---

{unconverted_section}

---

**Your job:** Read through the previews above and extract everything you can into the project's structured files:

1. **brief.md** — Write a project overview from whatever context you find (project name, goals, timeline, team, scope).
2. **tasks.md** — Extract any tasks, action items, or to-dos into the task table.
3. **decisions.md** — Extract any decisions that were made.
4. **raid.md** — Extract risks, assumptions, issues, and dependencies.
5. **stakeholders.md** — Extract any people mentioned with their roles.
6. **plan.md** — Extract any milestones, phases, or timeline information.

Use the appropriate Keel tools (update_tasks, log_decision, raid_review, etc.) or write directly to the files.

Skip files that don't contain useful project information (code, config, etc.).
Leave fields blank rather than guessing.

After extraction, give the user a summary of what you found and what they should review.
"""


def build_extraction_prompt(manifest: dict) -> str:
    preview_text = ""
    for p in manifest.get("previews", []):
        preview_text += f"\n### {p['file']}\n```\n{p['content']}\n```\n"

    unconverted = manifest.get("unconverted_list", [])
    if unconverted:
        unconverted_section = "Documents that couldn't be converted (paste key content manually):\n" + \
            "\n".join(f"- {f}" for f in unconverted)
    else:
        unconverted_section = "All documents were successfully converted to markdown."

    return EXTRACTION_PROMPT.format(
        total_files=manifest["total_files"],
        project=manifest["project"],
        text_count=manifest["text_files"],
        converted_count=manifest["documents_converted"],
        unconverted_count=manifest["documents_failed"],
        skipped_count=manifest["skipped_files"],
        previews=preview_text or "(no readable files found)",
        unconverted_section=unconverted_section,
    )


def onboard_project(args: dict, anchor: str = "") -> StepOutcome:
    source = args.get("source_dir", "")
    slug = args.get("slug", "")
    title = args.get("title", slug)
    one_liner = args.get("one_liner", "")

    if not source or not slug:
        return StepOutcome({"error": "source_dir and slug are required"}, next_prompt=anchor)

    manifest = scan_and_copy(source, slug, title, one_liner)
    if "error" in manifest:
        return StepOutcome(manifest, next_prompt=anchor)

    prompt = build_extraction_prompt(manifest)
    return StepOutcome(manifest, next_prompt=prompt + "\n" + anchor)
