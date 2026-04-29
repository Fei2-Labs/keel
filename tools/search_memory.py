"""Memory search tool."""
from __future__ import annotations

from core.memory import search_memory as _search_memory


def search_memory_tool(query: str, max_hits: int = 20) -> list[dict]:
    return _search_memory(query, max_hits=max_hits)
