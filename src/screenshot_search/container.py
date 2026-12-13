"""Composition root: the one place where concrete classes are wired together.

Everything else receives its dependencies through the constructor, which is
what lets the tests swap in a fake OCR engine or an in-memory database.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import IMAGE_EXTENSIONS, Settings
from .ocr import TesseractExtractor, TextExtractor
from .services import FileScanner, IndexingService, RenameService, SearchService
from .storage import ScreenshotRepository


@dataclass
class Container:
    settings: Settings
    extractor: TextExtractor
    repository: ScreenshotRepository
    indexing: IndexingService
    search: SearchService
    renaming: RenameService

    @classmethod
    def build(cls, settings: Settings, extractor: TextExtractor | None = None) -> "Container":
        extractor = extractor or TesseractExtractor(settings.ocr_languages, settings.tesseract_cmd)
        repository = ScreenshotRepository(settings.db_path)
        return cls(
            settings=settings,
            extractor=extractor,
            repository=repository,
            indexing=IndexingService(
                repository,
                extractor,
                FileScanner(IMAGE_EXTENSIONS),
                max_new_per_scan=settings.max_new_per_scan,
                time_budget_seconds=settings.scan_seconds,
                workers=settings.ocr_workers,
            ),
            search=SearchService(repository),
            renaming=RenameService(repository),
        )
