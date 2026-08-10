#!/usr/bin/env python3
"""Sweep memory for stale entries and optionally archive superseded files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

import sys
sys.path.insert(0, str(ROOT))

from core.freshness import archive_ready_hits, scan_memory
from core.memory import MEM


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON")
    parser.add_argument("--archive", action="store_true", help="Move READY_TO_ARCHIVE files into memory/_archived/")
    args = parser.parse_args()

    hits = scan_memory(mem_root=MEM)
    archived = archive_ready_hits(hits, mem_root=MEM) if args.archive else []

    if args.as_json:
        payload = {
            "hits": [hit.to_dict() for hit in hits],
            "archived": [str(path) for path in archived],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if not hits:
        print("No stale memory hits found.")
    else:
        for hit in hits:
            print(f"{hit.kind:16} {hit.path}")
            print(f"  - {hit.detail}")
            print(f"  - {hit.recommended_action}")
    if archived:
        print("\nArchived:")
        for path in archived:
            print(f"- {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
