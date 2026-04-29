#!/usr/bin/env python3
"""Generate a status briefing for a project."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tools.pm_tools import status_report


def main():
    if len(sys.argv) < 2:
        print("Usage: run_briefing.py <project-slug>")
        sys.exit(1)

    slug = sys.argv[1]
    result = status_report({"project": slug}, anchor="")
    data = result.data
    if isinstance(data, dict) and data.get("status") == "error":
        print(f"Error: {data.get('msg', 'unknown')}")
        sys.exit(1)
    print(f"Briefing generated: {data.get('path', data)}")
    print(f"Open: {data.get('open', '?')} | Done: {data.get('done', '?')}")


if __name__ == "__main__":
    main()
