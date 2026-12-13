"""Pure rules for screenshot file names. No disk access, easy to unit-test.

A good name is:  "<date> <a few words from the screenshot>.<ext>"
e.g. "2026-12-06 סיסמה לרשת הביתית.png"
"""

from __future__ import annotations

import re
from datetime import datetime

MAX_STEM = 80  # characters, without the extension
MAX_WORDS = 7

# Characters Windows forbids in file names, plus control characters.
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

# Names the OS or apps give automatically: these are the ones worth renaming.
_DEFAULT_NAME = re.compile(
    r"^(screenshot|screen shot|צילום מסך|capture|snip|image|img|clipboard|תמונה|unnamed)"
    r"|^[\d\s_\-().]+$",
    re.IGNORECASE,
)

# A "word" worth putting in a name: has at least 2 letters or digits.
_WORD = re.compile(r"[\w֐-׿][\w֐-׿'.@\-]*[\w֐-׿]")


def has_default_name(stem: str) -> bool:
    return bool(_DEFAULT_NAME.search(stem.strip()))


def sanitize(stem: str) -> str:
    """Make any text safe to use as a Windows/macOS/Linux file name stem."""
    stem = _FORBIDDEN.sub(" ", stem)
    stem = " ".join(stem.split())  # collapse whitespace
    stem = stem[:MAX_STEM].rstrip(" .")  # Windows drops trailing dots/spaces
    if stem.split(".")[0].upper() in _WINDOWS_RESERVED:
        stem = "_" + stem
    return stem


def suggest_stem(text: str, taken_at: datetime) -> str:
    """Automatic name: the date plus the first meaningful words of the text."""
    words: list[str] = []
    for line in text.splitlines():
        words.extend(_WORD.findall(line))
        if len(words) >= MAX_WORDS:
            break
    title = " ".join(words[:MAX_WORDS]) or "ללא טקסט"
    return sanitize(f"{taken_at:%Y-%m-%d} {title}")


def unique_name(stem: str, suffix: str, taken: set[str]) -> str:
    """Add ' (2)', ' (3)'... so a rename never overwrites another file."""
    candidate = f"{stem}{suffix}"
    n = 2
    while candidate.lower() in taken:
        candidate = f"{stem} ({n}){suffix}"
        n += 1
    return candidate
