"""Real OCR: draws screenshots with Pillow, reads them with Tesseract, searches them.

Skipped automatically when Tesseract (with Hebrew) is not installed.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont, features

from screenshot_search.config import IMAGE_EXTENSIONS
from screenshot_search.ocr import TesseractExtractor
from screenshot_search.services import FileScanner, IndexingService, SearchService

pytestmark = pytest.mark.integration

FONTS = [r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


@pytest.fixture(scope="module")
def ocr():
    extractor = TesseractExtractor("heb+eng")
    try:
        if "missing" in extractor.describe():
            pytest.skip("Tesseract Hebrew language pack not installed")
    except Exception:
        pytest.skip("Tesseract not installed")
    return extractor


def _font():
    for f in FONTS:
        if Path(f).exists():
            return ImageFont.truetype(f, 34)
    pytest.skip("No TrueType font found")


def _draw(path: Path, lines: list[str], dark: bool = False) -> None:
    bg, fg = ("#1e1e1e", "#e8e8e8") if dark else ("white", "black")
    img = Image.new("RGB", (1100, 80 + 60 * len(lines)), bg)
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        # Pillow without libraqm draws Hebrew left-to-right; reverse so it reads correctly.
        rtl = any("\u0590" <= ch <= "\u05ff" for ch in line)
        shown = line[::-1] if rtl and not features.check("raqm") else line
        draw.text((40, 40 + 60 * i), shown, fill=fg, font=_font())
    img.save(path)


def test_real_screenshots_are_searchable(tmp_path, repo, ocr):
    shots = tmp_path / "shots"
    shots.mkdir()
    _draw(shots / "wifi.png", ["WiFi password: Banana2026", "סיסמה לרשת"])
    _draw(shots / "order.png", ["Order number 48213", "Delivery on Tuesday"])
    _draw(shots / "dark.png", ["Meeting link: zoom 99812"], dark=True)

    report = IndexingService(repo, ocr, FileScanner(IMAGE_EXTENSIONS)).sync([shots])
    assert report.indexed == 3 and not report.errors

    search = SearchService(repo)
    assert [h.path.name for h in search.search("password")] == ["wifi.png"]
    assert [h.path.name for h in search.search("48213")] == ["order.png"]
    assert [h.path.name for h in search.search("99812")] == ["dark.png"]
    assert [h.path.name for h in search.search("סיסמה")] == ["wifi.png"]


def test_corrupt_image_becomes_ocr_error(tmp_path, ocr):
    from screenshot_search.domain import OcrError

    broken = tmp_path / "broken.png"
    broken.write_bytes(b"this is not a png")
    with pytest.raises(OcrError, match="broken.png"):
        ocr.extract(broken)
