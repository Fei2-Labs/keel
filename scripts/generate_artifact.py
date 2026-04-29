#!/usr/bin/env python3
"""Generate an artifact (ppt/excel/gantt/risk) from project data."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tools import artifacts


TYPES = {"ppt": artifacts.generate_ppt, "excel": artifacts.generate_excel, "gantt": artifacts.generate_gantt, "risk": artifacts.generate_risk_matrix}


def main():
    if len(sys.argv) < 3:
        print(f"Usage: generate_artifact.py <project-slug> <{'|'.join(TYPES)}> [--template NAME]")
        sys.exit(1)

    slug = sys.argv[1]
    kind = sys.argv[2]
    if kind not in TYPES:
        print(f"Unknown type: {kind}. Choose from: {', '.join(TYPES)}")
        sys.exit(1)

    template = ""
    if "--template" in sys.argv:
        idx = sys.argv.index("--template")
        template = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else ""

    args = {"project": slug}
    if template:
        args["template"] = template
    if kind == "gantt":
        args["tasks"] = []

    result = TYPES[kind](args, anchor="")
    data = result.data
    if isinstance(data, dict) and data.get("status") == "error":
        print(f"Error: {data.get('msg', 'unknown')}")
        sys.exit(1)
    print(f"Generated: {data.get('path', data.get('html', data))}")


if __name__ == "__main__":
    main()
