"""Finds image files in folders. Knows nothing about OCR or the database."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..domain import ImageFile

log = logging.getLogger(__name__)


class FileScanner:
    def __init__(self, extensions: Iterable[str], recursive: bool = True):
        self.extensions = frozenset(e.lower() for e in extensions)
        self.recursive = recursive

    def find_images(self, folders: Iterable[Path]) -> Iterator[ImageFile]:
        seen: set[Path] = set()
        for folder in folders:
            if not folder.is_dir():
                log.warning("Not a folder, skipping: %s", folder)
                continue
            pattern = folder.rglob("*") if self.recursive else folder.glob("*")
            for path in pattern:
                if path.suffix.lower() not in self.extensions or path in seen:
                    continue
                try:
                    if not path.is_file():
                        continue
                    stat = path.stat()
                except OSError:  # file vanished, or no permission
                    continue
                seen.add(path)
                yield ImageFile(path=path, modified=stat.st_mtime, size=stat.st_size)
