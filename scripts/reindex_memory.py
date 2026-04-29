"""Reindex helper for layered memory."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    wiki = ROOT / "memory" / "wiki"
    print(f"Wiki root: {wiki}")
    print("Reindex placeholder complete.")


if __name__ == "__main__":
    main()
