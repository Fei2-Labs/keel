"""Bootstrap helper for first-time repo setup."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    print(f"Bootstrap scaffold already present at {ROOT}")


if __name__ == "__main__":
    main()
