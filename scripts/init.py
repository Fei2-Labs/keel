#!/usr/bin/env python3
"""First-run setup wizard for PM Second-Brain.

Usage:
    python3 scripts/init.py                 # interactive
    python3 scripts/init.py --yes           # accept all defaults
    python3 scripts/init.py --data-dir ~/MyBrain  --no-example
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import config


def prompt(question: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    answer = input(f"{question}{suffix}: ").strip()
    return answer or default


def confirm(question: str, default: bool = True) -> bool:
    suffix = " [Y/n]" if default else " [y/N]"
    answer = input(f"{question}{suffix}: ").strip().lower()
    if not answer:
        return default
    return answer in ("y", "yes")


def main() -> int:
    ap = argparse.ArgumentParser(description="Initialize PM Second-Brain.")
    ap.add_argument("--data-dir", help="Where to store user projects.")
    ap.add_argument("--yes", action="store_true", help="Accept all defaults non-interactively.")
    ap.add_argument("--no-example", action="store_true", help="Skip copying the example project.")
    args = ap.parse_args()

    if config.is_initialized():
        cfg = config.load_config()
        print(f"Already initialized. Data dir: {cfg.get('data_dir')}")
        if not args.yes and not confirm("Re-run setup?", default=False):
            return 0

    if args.data_dir:
        data_dir = Path(args.data_dir).expanduser().resolve()
    elif args.yes:
        data_dir = config.DEFAULT_DATA_DIR
    else:
        print("\nWhere should PM Second-Brain store your projects and notes?")
        print(f"Default: {config.DEFAULT_DATA_DIR}")
        raw = prompt("Data folder", str(config.DEFAULT_DATA_DIR))
        data_dir = Path(raw).expanduser().resolve()

    copy_example = not args.no_example
    if not args.yes and not args.no_example:
        copy_example = confirm("Copy the example-alpha-launch sample project?", default=True)

    print(f"\nInitializing → {data_dir}")
    cfg = config.initialize(data_dir, copy_example=copy_example)
    print(f"  ✓ created {data_dir / 'projects'}")
    print(f"  ✓ wrote config {config.CONFIG_PATH}")
    if copy_example:
        print(f"  ✓ copied example-alpha-launch")
    print("\nDone. Restart any running API/desktop processes to pick up the new path.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
