"""Shared fixtures. Unit tests use FakeExtractor, so they need no Tesseract."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from screenshot_search.config import IMAGE_EXTENSIONS
from screenshot_search.domain import OcrError
from screenshot_search.services import FileScanner, IndexingService, SearchService
from screenshot_search.storage import ScreenshotRepository


class FakeExtractor:
    """Returns text from a dict instead of running real OCR."""

    def __init__(self, texts: dict[str, str] | None = None):
        self.texts = texts or {}
        self.calls: list[Path] = []

    def extract(self, image_path: Path) -> str:
        self.calls.append(image_path)
        if image_path.name not in self.texts:
            raise OcrError(f"{image_path.name}: unreadable image")
        return self.texts[image_path.name]

    def describe(self) -> str:
        return "fake OCR"


def touch(folder: Path, name: str, mtime: float | None = None) -> Path:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not really an image")
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


@pytest.fixture
def shots(tmp_path) -> Path:
    folder = tmp_path / "shots"
    folder.mkdir()
    return folder


@pytest.fixture
def repo(tmp_path):
    r = ScreenshotRepository(tmp_path / "index.db")
    yield r
    r.close()


@pytest.fixture
def fake_ocr():
    return FakeExtractor(
        {
            "wifi.png": "הסיסמה לוויפי: Banana2026\nרשת: HomeNet",
            "order.png": "Order number 48213\nDelivery on Tuesday",
            "bank.jpg": "אישור העברה בנקאית\nאסמכתא 7781",
        }
    )


@pytest.fixture
def indexing(repo, fake_ocr):
    return IndexingService(repo, fake_ocr, FileScanner(IMAGE_EXTENSIONS), max_new_per_scan=100)


@pytest.fixture
def search(repo):
    return SearchService(repo)
