"""Use case: give screenshots meaningful names based on their text, safely.

Safety rules:
  * only indexed screenshots can be renamed, never an arbitrary file
  * a file stays in its folder and keeps its extension
  * an existing file is never overwritten
  * every rename is logged, so it can be undone
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from ..domain import NameSuggestion, RenameError, RenameResult
from ..storage import ScreenshotRepository
from . import naming

log = logging.getLogger(__name__)

EXCERPT_CHARS = 200
SCAN_WINDOW = 2000  # how many recent screenshots to look through for suggestions


class RenameService:
    def __init__(self, repository: ScreenshotRepository):
        self.repository = repository

    def suggest(self, limit: int = 20, only_default_names: bool = True) -> list[NameSuggestion]:
        """Preview: proposed names. Nothing on disk changes."""
        out: list[NameSuggestion] = []
        for path, modified, text in self.repository.with_text(SCAN_WINDOW):
            if only_default_names and not naming.has_default_name(path.stem):
                continue
            if not path.is_file():
                continue
            taken = datetime.fromtimestamp(modified)
            stem = naming.suggest_stem(text, taken)
            out.append(
                NameSuggestion(
                    path=path,
                    taken_at=taken,
                    excerpt=" ".join(text.split())[:EXCERPT_CHARS],
                    suggested=stem + path.suffix.lower(),
                )
            )
            if len(out) >= limit:
                break
        return out

    def rename(self, path: str, new_name: str) -> RenameResult:
        """Rename one file. Failures are returned, not raised, so a batch never stops halfway."""
        old = Path(path)
        try:
            return RenameResult(old, self._rename(old, new_name))
        except RenameError as exc:
            return RenameResult(old, None, str(exc))

    def _rename(self, old: Path, new_name: str) -> Path:
        if not self.repository.contains(old) or not old.is_file():
            raise RenameError("not an indexed screenshot")
        # Claude may send "name" or "name.png"; the original extension is always kept.
        if new_name.lower().endswith(old.suffix.lower()):
            new_name = new_name[: -len(old.suffix)]
        stem = naming.sanitize(new_name)
        if not stem:
            raise RenameError("the new name is empty after removing illegal characters")
        if stem == old.stem:
            return old  # nothing to do

        taken = {p.name.lower() for p in old.parent.iterdir() if p != old}
        new = old.with_name(naming.unique_name(stem, old.suffix, taken))
        try:
            old.rename(new)
        except OSError as exc:  # e.g. the image is open in another program
            raise RenameError(str(exc)) from exc
        self.repository.record_rename(old, new)
        log.info("Renamed %s -> %s", old.name, new.name)
        return new

    def rename_many(self, renames: list[tuple[str, str]]) -> list[RenameResult]:
        return [self.rename(path, name) for path, name in renames]

    def undo(self, count: int = 1) -> list[RenameResult]:
        """Undo the last `count` renames, newest first."""
        results = []
        for rename_id, old, new in self.repository.last_renames(count):
            try:
                self._restore(rename_id, old, new)
                results.append(RenameResult(new, old))
            except RenameError as exc:
                results.append(RenameResult(new, None, str(exc)))
        return results

    def _restore(self, rename_id: int, old: Path, new: Path) -> None:
        if not new.is_file():
            raise RenameError("the renamed file no longer exists")
        if old.exists():
            raise RenameError(f"another file already uses the name {old.name}")
        try:
            new.rename(old)
        except OSError as exc:
            raise RenameError(str(exc)) from exc
        self.repository.record_undo(rename_id, new, old)
