"""Local filesystem storage backend."""
from __future__ import annotations

from pathlib import Path

from .base import StorageBackend


class LocalBackend(StorageBackend):
    """Reads/writes directly to local filesystem."""

    def __init__(self, root: str | Path):
        self._root = Path(root).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, path: str) -> Path:
        return self._root / path

    def read(self, path: str) -> str:
        return self._resolve(path).read_text(encoding="utf-8")

    def read_bytes(self, path: str) -> bytes:
        return self._resolve(path).read_bytes()

    def write(self, path: str, content: str) -> None:
        target = self._resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def write_bytes(self, path: str, data: bytes) -> None:
        target = self._resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def exists(self, path: str) -> bool:
        return self._resolve(path).exists()

    def list_dir(self, path: str = "") -> list[str]:
        target = self._resolve(path)
        if not target.is_dir():
            return []
        return [p.name for p in target.iterdir()]

    def delete(self, path: str) -> None:
        target = self._resolve(path)
        if target.is_file():
            target.unlink()

    def mkdir(self, path: str) -> None:
        self._resolve(path).mkdir(parents=True, exist_ok=True)

    def flush(self) -> None:
        pass  # No-op for local — already on disk

    def sync(self) -> None:
        pass  # No-op for local
