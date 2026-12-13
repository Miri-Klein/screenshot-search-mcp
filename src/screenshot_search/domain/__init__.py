"""Domain layer: plain data objects shared by every other layer. No I/O here."""

from .exceptions import (
    ConfigError,
    OcrError,
    RenameError,
    ScreenshotNotIndexed,
    ScreenshotSearchError,
)
from .models import ImageFile, IndexStats, NameSuggestion, RenameResult, ScanReport, SearchHit

__all__ = [
    "ConfigError", "OcrError", "RenameError", "ScreenshotNotIndexed", "ScreenshotSearchError",
    "ImageFile", "IndexStats", "NameSuggestion", "RenameResult", "ScanReport", "SearchHit"]
