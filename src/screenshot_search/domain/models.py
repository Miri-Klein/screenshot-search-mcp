"""Plain data objects. They know nothing about SQLite, Tesseract or MCP."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class ImageFile:
    """An image on disk plus the fingerprint used to tell if it changed."""

    path: Path
    modified: float  # mtime, seconds since epoch
    size: int  # bytes

    @property
    def taken_at(self) -> datetime:
        return datetime.fromtimestamp(self.modified)


@dataclass(frozen=True)
class SearchHit:
    path: Path
    taken_at: datetime
    snippet: str


@dataclass
class ScanReport:
    scanned: int = 0
    indexed: int = 0
    skipped: int = 0
    removed: int = 0
    postponed: int = 0  # new images left for the next scan (per-call limit reached)
    errors: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class NameSuggestion:
    path: Path
    taken_at: datetime
    excerpt: str  # the start of the OCR text, so Claude can propose a better name
    suggested: str  # automatic suggestion, file name with extension


@dataclass(frozen=True)
class RenameResult:
    old_path: Path
    new_path: Path | None  # None when the rename failed
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass(frozen=True)
class IndexStats:
    total: int
    newest: datetime | None
    oldest: datetime | None
