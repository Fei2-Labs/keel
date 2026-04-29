"""Basic structure validation for the harness repo."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = [
    ROOT / "agents",
    ROOT / "core",
    ROOT / "steering",
    ROOT / "tools",
    ROOT / "memory" / "wiki" / "index.md",
    ROOT / "memory" / "wiki" / "log.md",
    ROOT / "projects" / "_template" / "brief.md",
    ROOT / "evals" / "smoke",
]


def main():
    missing = [str(path.relative_to(ROOT)) for path in REQUIRED if not path.exists()]
    if missing:
        print("Missing required paths:")
        for path in missing:
            print(f"- {path}")
        raise SystemExit(1)
    print("Structure validation passed.")


if __name__ == "__main__":
    main()
