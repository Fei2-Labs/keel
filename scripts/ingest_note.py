#!/usr/bin/env python3
"""Ingest a note or file into a project's memory."""
from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.memory import PROJECTS, append_episode


def main():
    if len(sys.argv) < 3:
        print("Usage: ingest_note.py <project-slug> <file-or-text> [--title TITLE]")
        sys.exit(1)

    slug = sys.argv[1]
    source = sys.argv[2]
    title = ""
    if "--title" in sys.argv:
        idx = sys.argv.index("--title")
        title = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else ""

    p = PROJECTS / slug
    if not p.exists():
        print(f"Project {slug} not found. Create it first.")
        sys.exit(1)

    dest = p / "notes"
    dest.mkdir(exist_ok=True)

    source_path = Path(source)
    if source_path.exists():
        content = source_path.read_bytes()
        fname = source_path.name
        (dest / fname).write_bytes(content)
        title = title or source_path.stem
    else:
        title = title or "note"
        fname = f"{datetime.now():%Y-%m-%d}_{re.sub(r'[^a-z0-9-]+', '-', title.lower()).strip('-')}.md"
        (dest / fname).write_text(source, encoding="utf-8")

    append_episode(f"Ingested: {title}", kind="ingest", project=slug)
    print(f"Ingested → {dest / fname}")


if __name__ == "__main__":
    main()
