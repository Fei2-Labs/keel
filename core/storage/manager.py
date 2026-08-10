"""Global storage backend manager.

Provides a singleton accessor so all modules can get the active backend
without passing it through every function signature.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .base import StorageBackend

_backend: "StorageBackend | None" = None


def init_storage(mode: str = "local", root: str | Path = "", **kwargs) -> "StorageBackend":
    """Initialize the global storage backend.

    Args:
        mode: "local" (only local is supported in personal edition)
        root: The data directory path.
    """
    global _backend
    from .local import LocalBackend
    if not root:
        from core.config import get_data_dir
        root = get_data_dir()
    _backend = LocalBackend(root)
    return _backend


def get_storage() -> "StorageBackend":
    """Get the active storage backend. Falls back to local if not initialized."""
    global _backend
    if _backend is None:
        init_storage(mode="local")
    return _backend


def flush_storage() -> None:
    """Flush any pending writes."""
    if _backend:
        _backend.flush()


def sync_storage() -> None:
    """Pull latest (no-op for local)."""
    if _backend:
        _backend.sync()
