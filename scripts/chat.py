#!/usr/bin/env python3
"""Interactive chat REPL — CLI fallback for the desktop app."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.llm_client import load_clients_from_env
from core.memory import PROJECTS, search_memory, append_episode


def _project_context(slug: str) -> str:
    p = PROJECTS / slug
    if not p.exists():
        return f"[Project {slug} not found]\n"
    parts = [f"Active project: {slug}\n"]
    for name in ("brief.md", "tasks.md", "raid.md"):
        fp = p / name
        if fp.exists():
            parts.append(f"--- {name} ---\n{fp.read_text(encoding='utf-8')[:2000]}\n")
    return "\n".join(parts)


def main():
    slug = sys.argv[1] if len(sys.argv) > 1 else None
    clients = load_clients_from_env()
    if not clients:
        print("No LLM providers available. Set ANTHROPIC_API_KEY, OPENAI_API_KEY, or install kiro-cli.")
        return
    client = clients[0]
    print(f"PM Second Brain — Chat (provider: {client.backend.__class__.__name__})")
    if slug:
        print(f"Project context: {slug}")
    print("Type 'quit' to exit.\n")

    history: list[dict] = [
        {"role": "system", "content": "You are a PM second-brain assistant. Answer based on project data and memory."},
    ]
    if slug:
        history.append({"role": "system", "content": _project_context(slug)})

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input or user_input.lower() in ("quit", "exit", "q"):
            break
        history.append({"role": "user", "content": user_input})
        response = client.backend.create_response(history)
        print(f"\nAssistant: {response.content}\n")
        history.append({"role": "assistant", "content": response.content})
        append_episode(f"Chat: {user_input[:80]}", kind="chat", project=slug)


if __name__ == "__main__":
    main()
