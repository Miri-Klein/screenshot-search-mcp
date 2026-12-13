"""Use case: find screenshots and read what is in them."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from ..domain import IndexStats, SearchHit
from ..storage import ScreenshotRepository

MAX_LIMIT = 50


class ScreenshotNotIndexed(LookupError):
    """Raised for a path that is not in the index (or was deleted from disk)."""


class SearchService:
    def __init__(self, repository: ScreenshotRepository):
        self.repository = repository

    def search(self, query: str, limit: int = 10, days_back: int | None = None) -> list[SearchHit]:
        since = datetime.now() - timedelta(days=days_back) if days_back else None
        return self.repository.search(query, _clamp(limit), since)

    def recent(self, limit: int = 10) -> list[SearchHit]:
        return self.repository.recent(_clamp(limit))

    def full_text(self, path: str) -> str:
        text = self.repository.get_text(Path(path))
        if text is None:
            raise ScreenshotNotIndexed(path)
        return text

    def image_path(self, path: str) -> Path:
        """Only indexed screenshots may be opened, never an arbitrary file on disk."""
        p = Path(path)
        if not self.repository.contains(p) or not p.is_file():
            raise ScreenshotNotIndexed(path)
        return p

    def stats(self) -> IndexStats:
        return self.repository.stats()


def _clamp(limit: int) -> int:
    return max(1, min(limit, MAX_LIMIT))
