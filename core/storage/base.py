"""Abstract base class for storage backends."""
from __future__ import annotations

from abc import ABC, abstractmethod


class StorageBackend(ABC):
    """Unified file storage interface for Keel data."""

    @abstractmethod
    def read(self, path: str) -> str:
        """Read text content at the given relative path."""

    @abstractmethod
    def read_bytes(self, path: str) -> bytes:
        """Read binary content at the given relative path."""

    @abstractmethod
    def write(self, path: str, content: str) -> None:
        """Write text content to the given relative path."""

    @abstractmethod
    def write_bytes(self, path: str, data: bytes) -> None:
        """Write binary content to the given relative path."""

    @abstractmethod
    def exists(self, path: str) -> bool:
        """Check if a file or directory exists."""

    @abstractmethod
    def list_dir(self, path: str = "") -> list[str]:
        """List immediate children (files and dirs) at path."""

    @abstractmethod
    def delete(self, path: str) -> None:
        """Delete a file at the given path."""

    @abstractmethod
    def mkdir(self, path: str) -> None:
        """Ensure directory exists at the given path."""

    def append(self, path: str, content: str) -> None:
        """Append text to an existing file."""
        existing = self.read(path) if self.exists(path) else ""
        self.write(path, existing + content)

    @abstractmethod
    def flush(self) -> None:
        """Push any buffered changes to persistent storage."""

    @abstractmethod
    def sync(self) -> None:
        """Pull latest state from remote (no-op for local)."""
