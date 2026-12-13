"""OCR layer: turns an image file into text.

The rest of the app depends only on the TextExtractor protocol, so the engine
can be swapped (e.g. for EasyOCR or a cloud API) without touching anything else.
"""

from .base import TextExtractor
from .tesseract import TesseractExtractor

__all__ = ["TextExtractor", "TesseractExtractor"]
