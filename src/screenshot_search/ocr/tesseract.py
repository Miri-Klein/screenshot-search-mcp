"""TextExtractor implementation backed by Tesseract OCR."""

from __future__ import annotations

from pathlib import Path

import pytesseract
from PIL import Image

from ..domain import OcrError
from .preprocessing import clean_text, prepare_for_ocr


class TesseractExtractor:
    def __init__(self, languages: str = "heb+eng", tesseract_cmd: str | None = None):
        self.languages = languages
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    def extract(self, image_path: Path) -> str:
        try:
            with Image.open(image_path) as img:
                prepared = prepare_for_ocr(img)
            text = pytesseract.image_to_string(prepared, lang=self.languages)
        except (OSError, pytesseract.TesseractError) as exc:
            raise OcrError(f"{image_path.name}: {exc}") from exc
        return clean_text(text)

    def describe(self) -> str:
        version = pytesseract.get_tesseract_version()
        installed = set(pytesseract.get_languages(config=""))
        missing = [lang for lang in self.languages.split("+") if lang not in installed]
        line = f"Tesseract {version}, languages: {self.languages}"
        if missing:
            line += f" (missing language packs: {', '.join(missing)})"
        return line
