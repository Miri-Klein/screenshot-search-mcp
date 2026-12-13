"""Use case: keep the index in sync with the screenshot folders."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..domain import ImageFile, OcrError, ScanReport
from ..ocr import TextExtractor
from ..storage import ScreenshotRepository
from .file_scanner import FileScanner

log = logging.getLogger(__name__)


def default_workers() -> int:
    # Tesseract runs as a separate process per image, so threads really do run in parallel.
    return max(1, min(4, (os.cpu_count() or 2) - 1))


class IndexingService:
    def __init__(
        self,
        repository: ScreenshotRepository,
        extractor: TextExtractor,
        scanner: FileScanner,
        max_new_per_scan: int = 300,
        time_budget_seconds: float = 40.0,
        workers: int | None = None,
    ):
        self.repository = repository
        self.extractor = extractor
        self.scanner = scanner
        self.max_new_per_scan = max_new_per_scan
        self.time_budget_seconds = time_budget_seconds
        self.workers = workers or default_workers()

    def sync(self, folders: Iterable[Path], force: bool = False) -> ScanReport:
        """OCR new or changed images, and forget images deleted from disk.

        Unchanged images are skipped, so calling this often is cheap. Each call
        stops after time_budget_seconds (or max_new_per_scan images) so a tool
        call never hangs; what is left is reported as 'postponed' and picked up
        by the next call. Every image is saved as soon as it is read, so stopping
        early never loses work.
        """
        report = ScanReport()
        pending: list[ImageFile] = []
        for image in self.scanner.find_images(folders):
            report.scanned += 1
            if not force and self.repository.is_up_to_date(image):
                report.skipped += 1
            else:
                pending.append(image)

        pending.sort(key=lambda i: i.modified, reverse=True)  # newest screenshots first
        deadline = time.monotonic() + self.time_budget_seconds
        done = 0
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            while done < len(pending) and report.indexed < self.max_new_per_scan:
                if time.monotonic() >= deadline:
                    break
                room = self.max_new_per_scan - report.indexed
                batch = pending[done : done + min(self.workers, room)]
                for image, outcome in zip(batch, pool.map(self._read, batch)):
                    if isinstance(outcome, Exception):
                        log.warning("OCR failed on %s: %s", image.path, outcome)
                        report.errors.append(f"{image.path.name}: {outcome}")
                    else:
                        self.repository.save(image, outcome)
                        report.indexed += 1
                done += len(batch)

        report.postponed = len(pending) - done
        report.removed = self._forget_deleted()
        return report

    def _read(self, image: ImageFile) -> str | OcrError:
        try:
            return self.extractor.extract(image.path)
        except OcrError as exc:  # one bad image must not stop the whole scan; real bugs still surface
            return exc

    def _forget_deleted(self) -> int:
        missing = [p for p in self.repository.all_paths() if not p.exists()]
        return self.repository.remove(missing) if missing else 0
