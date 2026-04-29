"""Tools schema loader."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "steering" / "tools_schema.json"


def load_tools_schema(path: Path | None = None) -> list[dict]:
    target = path or SCHEMA_PATH
    if not target.exists():
        raise FileNotFoundError(f"Tools schema missing at {target}")
    return json.loads(target.read_text(encoding="utf-8"))


def summarize_tools(schema: list[dict]) -> str:
    lines = []
    for tool in schema:
        function = tool.get("function", {})
        lines.append(f"- {function.get('name', ''):<26} {function.get('description', '')[:80]}")
    return "\n".join(lines)
