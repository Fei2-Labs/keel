#!/usr/bin/env python3
"""Keel CLI - full agent gateway.

Usage:
    keel                               Interactive agent REPL (full tool use)
    keel init                          First-run setup
    keel chat [PROJECT]                Interactive agent with project context
    keel ingest PROJECT SOURCE         Import a note or file
    keel report PROJECT                Status briefing
    keel artifact PROJECT TYPE         Generate deliverable (ppt|excel|gantt|risk)
    keel serve                         Start API server
    keel projects                      List projects
    keel search QUERY                  Search memory
"""
from __future__ import annotations

import argparse
import re
import sys
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def _run_onboarding():
    """Interactive onboarding — runs on first launch or via 'keel onboarding'."""
    from core import config
    from core.llm_client import _find_kiro_cli

    print()
    print("┌─────────────────────────────────────┐")
    print("│  Welcome to Keel — PM Assistant      │")
    print("└─────────────────────────────────────┘")
    print()

    # 1. Data directory
    current = config.load_config().get("data_dir", "")
    if current:
        print(f"  Data directory: {current}")
        answer = input("  Change it? [y/N]: ").strip().lower()
        if answer not in ("y", "yes"):
            data_dir = Path(current)
        else:
            print(f"  Where to store projects? [default: {config.DEFAULT_DATA_DIR}]")
            raw = input("  > ").strip()
            data_dir = Path(raw).expanduser().resolve() if raw else config.DEFAULT_DATA_DIR
    else:
        print(f"  Where to store projects? [default: {config.DEFAULT_DATA_DIR}]")
        raw = input("  > ").strip()
        data_dir = Path(raw).expanduser().resolve() if raw else config.DEFAULT_DATA_DIR

    config.initialize(data_dir, copy_example=True)
    print(f"  ✓ Projects in {data_dir / 'projects'}")
    print()

    # 2. Check Kiro CLI
    kiro = _find_kiro_cli()
    if kiro:
        print(f"  ✓ Kiro CLI found: {kiro}")
    else:
        print("  ⚠ Kiro CLI not found — install from https://kiro.dev")
        print("    (Required for LLM inference)")
    print()

    # 3. Tokens
    env_path = Path.home() / ".config" / "keel" / ".env"
    if env_path.exists():
        lines = [l for l in env_path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
        keys = [l.split("=", 1)[0] for l in lines if "=" in l]
        print(f"  ✓ Tokens configured: {', '.join(keys)}")
    else:
        print(f"  ℹ No tokens file yet. Create {env_path} with API tokens for MCP servers.")
    print()

    print("  ✓ Setup complete! Run 'keel' to start chatting.")
    print()


def cmd_onboarding(args):
    """Rerun the onboarding/setup wizard."""
    _run_onboarding()


def cmd_doctor(args):
    """Check for potential errors in the Keel setup."""
    from core import config
    from core.llm_client import _find_kiro_cli

    issues = []
    print()
    print("Keel Doctor")
    print("─" * 40)

    # Config
    if config.is_initialized():
        data_dir = config.get_data_dir()
        print(f"  ✓ Initialized: {data_dir}")
        if not data_dir.exists():
            issues.append(f"Data directory missing: {data_dir}")
            print(f"  ✗ Data directory does not exist!")
        projects_dir = data_dir / "projects"
        if projects_dir.exists():
            count = len([p for p in projects_dir.iterdir() if p.is_dir() and not p.name.startswith("_")])
            print(f"  ✓ Projects: {count}")
        else:
            issues.append("Projects directory missing")
            print(f"  ✗ Projects directory missing")
    else:
        issues.append("Not initialized — run 'keel onboarding'")
        print("  ✗ Not initialized")

    # Kiro CLI
    kiro = _find_kiro_cli()
    if kiro:
        print(f"  ✓ Kiro CLI: {kiro}")
    else:
        issues.append("Kiro CLI not found — needed for LLM inference")
        print("  ✗ Kiro CLI not found")

    # Tokens
    env_path = Path.home() / ".config" / "keel" / ".env"
    if env_path.exists():
        content = env_path.read_text(encoding="utf-8")
        keys = [l.split("=", 1)[0] for l in content.splitlines() if "=" in l and not l.startswith("#")]
        empty = [k for k, l in zip(keys, content.splitlines()) if "=" in l and not l.split("=", 1)[1].strip()]
        if empty:
            issues.append(f"Empty tokens: {', '.join(empty)}")
            print(f"  ⚠ Empty tokens: {', '.join(empty)}")
        else:
            print(f"  ✓ Tokens: {', '.join(keys)}")
    else:
        print(f"  ⚠ No .env file ({env_path})")

    # MCP servers config
    cfg = config.load_config()
    mcp_servers = cfg.get("mcp_servers", [])
    if mcp_servers:
        print(f"  ✓ MCP servers configured: {len(mcp_servers)}")
    else:
        print("  ⚠ No MCP servers configured in config.json")

    # Python deps
    missing_deps = []
    for mod in ("rich", "prompt_toolkit", "fastapi", "pptx", "openpyxl", "pdfplumber"):
        try:
            __import__(mod)
        except ImportError:
            missing_deps.append(mod)
    if missing_deps:
        issues.append(f"Missing Python packages: {', '.join(missing_deps)}")
        print(f"  ✗ Missing packages: {', '.join(missing_deps)}")
    else:
        print("  ✓ Python dependencies OK")

    print("─" * 40)
    if issues:
        print(f"  {len(issues)} issue(s) found:")
        for i in issues:
            print(f"    • {i}")
    else:
        print("  ✓ All checks passed!")
    print()


def cmd_default(args):
    """Full interactive agent REPL with rich TUI."""
    from core import config
    from core.runtime import Runtime
    from tui.app import run_tui

    # Auto-run onboarding on first launch
    if not config.is_initialized():
        _run_onboarding()

    runtime = Runtime()
    runtime.verbose = False
    runtime.inc_out = True
    threading.Thread(target=runtime.run_forever, daemon=True).start()
    run_tui(runtime)


def cmd_init(args):
    from core import config

    if config.is_initialized() and not args.yes:
        print(f"Already initialized: {config.load_config().get('data_dir')}")
        answer = input("Re-run? [y/N]: ").strip().lower()
        if answer not in ("y", "yes"):
            return

    if args.data_dir:
        data_dir = Path(args.data_dir).expanduser().resolve()
    elif args.yes:
        data_dir = config.DEFAULT_DATA_DIR
    else:
        print(f"Where to store projects? [default: {config.DEFAULT_DATA_DIR}]")
        raw = input("> ").strip()
        data_dir = Path(raw).expanduser().resolve() if raw else config.DEFAULT_DATA_DIR

    config.initialize(data_dir, copy_example=not args.no_example)
    print(f"Done. Projects in {data_dir / 'projects'}")


def cmd_chat(args):
    """Full agent REPL with project context pre-loaded."""
    from core.runtime import Runtime
    from tui.app import run_tui

    runtime = Runtime()
    runtime.verbose = False
    runtime.inc_out = True
    threading.Thread(target=runtime.run_forever, daemon=True).start()
    run_tui(runtime, project=args.project)


def cmd_ingest(args):
    from core.memory import PROJECTS, append_episode

    p = PROJECTS / args.project
    if not p.exists():
        sys.exit(f"Project '{args.project}' not found.")

    dest = p / "notes"
    dest.mkdir(exist_ok=True)
    source_path = Path(args.source)

    if source_path.exists():
        (dest / source_path.name).write_bytes(source_path.read_bytes())
        title = args.title or source_path.stem
        fname = source_path.name
    else:
        title = args.title or "note"
        fname = f"{datetime.now():%Y-%m-%d}_{re.sub(r'[^a-z0-9-]+', '-', title.lower()).strip('-')}.md"
        (dest / fname).write_text(args.source, encoding="utf-8")

    append_episode(f"Ingested: {title}", kind="ingest", project=args.project)
    print(f"Done: {dest / fname}")


def cmd_report(args):
    from tools.pm_tools import status_report
    result = status_report({"project": args.project}, anchor="")
    data = result.data
    if isinstance(data, dict) and data.get("status") == "error":
        sys.exit(f"Error: {data.get('msg')}")
    print(f"Done: {data.get('path', data)}")


def cmd_artifact(args):
    from tools import artifacts
    from core.memory import PROJECTS

    funcs = {
        "ppt": artifacts.generate_ppt,
        "excel": artifacts.generate_excel,
        "gantt": artifacts.generate_gantt,
        "risk": artifacts.generate_risk_matrix,
    }
    params = {"project": args.project}
    if args.template:
        params["template"] = args.template
    if args.type == "gantt":
        tasks_md = PROJECTS / args.project / "tasks.md"
        gantt_tasks = []
        if tasks_md.exists():
            for line in tasks_md.read_text(encoding="utf-8").splitlines():
                m = re.match(r"\|\s*T\d+\s*\|\s*\w+\s*\|\s*\w+\s*\|\s*([\d-]+)\s*\|\s*(.+?)\s*\|", line)
                if m:
                    gantt_tasks.append({"name": m.group(2).strip(), "start": "2026-01-01", "end": m.group(1)})
        params["tasks"] = gantt_tasks or [{"name": "Sample", "start": "2026-01-01", "end": "2026-02-01"}]

    result = funcs[args.type](params, anchor="")
    data = result.data
    if isinstance(data, dict) and data.get("status") == "error":
        sys.exit(f"Error: {data.get('msg')}")
    print(f"Done: {data.get('path', data.get('html', data))}")


def cmd_serve(args):
    from api.server import start
    print(f"Keel API → http://127.0.0.1:{args.port}")
    start(port=args.port)


def cmd_projects(args):
    from core.memory import list_projects
    projects = list_projects()
    if not projects:
        print("No projects. Run: keel init")
        return
    for p in projects:
        print(f"  {p}")


def cmd_search(args):
    from core.memory import search_memory
    hits = search_memory(args.query, max_hits=args.limit)
    if not hits:
        print("No results.")
        return
    for h in hits:
        print(f"  {h['path']} ({h['hits']} hits)")
        print(f"    {h['snippet'][:100]}")


def main():
    parser = argparse.ArgumentParser(prog="keel", description="Keel - PM assistant CLI")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show full LLM output")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("init", help="Initialize data directory")
    p.add_argument("--data-dir", help="Custom data directory")
    p.add_argument("--yes", action="store_true", help="Accept defaults")
    p.add_argument("--no-example", action="store_true", help="Skip example project")

    p = sub.add_parser("chat", help="Interactive agent with project context")
    p.add_argument("project", nargs="?", help="Project slug")
    p.add_argument("--verbose", "-v", action="store_true")

    p = sub.add_parser("ingest", help="Ingest a note or file")
    p.add_argument("project", help="Project slug")
    p.add_argument("source", help="File path or text")
    p.add_argument("--title", default="", help="Note title")

    p = sub.add_parser("report", help="Generate status briefing")
    p.add_argument("project", help="Project slug")

    p = sub.add_parser("artifact", help="Generate artifact")
    p.add_argument("project", help="Project slug")
    p.add_argument("type", choices=["ppt", "excel", "gantt", "risk"])
    p.add_argument("--template", default="", help="Template name")

    p = sub.add_parser("serve", help="Start API server")
    p.add_argument("--port", type=int, default=8457)

    sub.add_parser("projects", help="List projects")

    p = sub.add_parser("search", help="Search memory")
    p.add_argument("query", help="Search query")
    p.add_argument("--limit", type=int, default=10)

    sub.add_parser("onboarding", help="Rerun setup wizard")
    sub.add_parser("doctor", help="Check for potential errors")

    args = parser.parse_args()

    # No subcommand = full interactive agent REPL
    if not args.command:
        cmd_default(args)
        return

    cmds = {
        "init": cmd_init, "chat": cmd_chat, "ingest": cmd_ingest,
        "report": cmd_report, "artifact": cmd_artifact, "serve": cmd_serve,
        "projects": cmd_projects, "search": cmd_search,
        "onboarding": cmd_onboarding, "doctor": cmd_doctor,
    }
    cmds[args.command](args)


if __name__ == "__main__":
    main()
