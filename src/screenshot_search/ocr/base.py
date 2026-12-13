"""The contract every OCR engine must fulfil."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class TextExtractor(Protocol):
    def extract(self, image_path: Path) -> str:
        """Return the text found in the image ('' if none). Raise on unreadable files."""
        ...

    def describe(self) -> str:
        """One line about the engine and its health. Raise if it cannot run."""
        ...
