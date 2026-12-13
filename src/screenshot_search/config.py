"""Settings, read once from environment variables.

Every setting has a sensible default, so the server works with no setup.

    SCREENSHOT_DIRS   folders to index, separated by ';' on Windows or ':' elsewhere
    SCREENSHOT_DB     where the index file lives
    OCR_LANGS         Tesseract languages, default "heb+eng"
    TESSERACT_CMD     full path to tesseract.exe, if it is not on PATH
    MAX_NEW_PER_SCAN  how many new images one scan call may OCR at most
    SCAN_SECONDS      how long one scan call may run before it returns (default 40)
    OCR_WORKERS       how many images to OCR in parallel (default: CPU cores - 1, max 4)
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}
)

_WINDOWS_TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


@dataclass(frozen=True)
class Settings:
    folders: tuple[Path, ...]
    db_path: Path
    ocr_languages: str
    tesseract_cmd: str | None
    max_new_per_scan: int
    scan_seconds: float
    ocr_workers: int | None

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        env = dict(os.environ if env is None else env)
        return cls(
            folders=_folders(env.get("SCREENSHOT_DIRS", "")),
            db_path=Path(
                env.get("SCREENSHOT_DB") or Path.home() / ".screenshot_search" / "index.db"
            ).expanduser(),
            ocr_languages=env.get("OCR_LANGS") or "heb+eng",
            tesseract_cmd=_tesseract_cmd(env.get("TESSERACT_CMD")),
            max_new_per_scan=int(env.get("MAX_NEW_PER_SCAN") or 300),
            scan_seconds=float(env.get("SCAN_SECONDS") or 40),
            ocr_workers=int(env["OCR_WORKERS"]) if env.get("OCR_WORKERS") else None,
        )


def _folders(raw: str) -> tuple[Path, ...]:
    raw = raw.strip()
    if raw:
        return tuple(Path(p.strip()).expanduser() for p in raw.split(os.pathsep) if p.strip())
    # The usual places screenshots end up on Windows (also with OneDrive) and macOS.
    home = Path.home()
    candidates = [
        home / "Pictures" / "Screenshots",
        home / "OneDrive" / "Pictures" / "Screenshots",
    ]
    return tuple(p for p in candidates if p.is_dir())


def _tesseract_cmd(explicit: str | None) -> str | None:
    if explicit:
        return explicit
    if shutil.which("tesseract"):
        return None  # pytesseract finds it on PATH by itself
    if _WINDOWS_TESSERACT.exists():
        return str(_WINDOWS_TESSERACT)
    return None
