"""Turns domain objects into the text Claude reads. No logic, only wording."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from ..domain import IndexStats, NameSuggestion, RenameResult, ScanReport, SearchHit

DATE_FMT = "%d/%m/%Y %H:%M"


def hits(results: Sequence[SearchHit]) -> str:
    return "\n\n".join(
        f"{i}. {h.path.name}  ({h.taken_at.strftime(DATE_FMT)})\n"
        f"   path: {h.path}\n"
        f"   {h.snippet}"
        for i, h in enumerate(results, 1)
    )


def scan_report(report: ScanReport, total: int) -> str:
    lines = [
        f"Scanned {report.scanned} images: {report.indexed} new/changed indexed, "
        f"{report.skipped} unchanged skipped.",
    ]
    if report.removed:
        lines.append(f"Removed {report.removed} that were deleted from disk.")
    if report.postponed:
        lines.append(
            f"{report.postponed} more new images are still waiting. The newest are already "
            "searchable; call index_screenshots again to continue (each call runs ~40 seconds)."
        )
    if report.errors:
        lines.append(f"{len(report.errors)} errors: " + "; ".join(report.errors[:5]))
    lines.append(f"Total in index: {total}.")
    return "\n".join(lines)


def suggestions(items: Sequence[NameSuggestion]) -> str:
    return "\n\n".join(
        f"{i}. {s.path.name}  ({s.taken_at.strftime(DATE_FMT)})\n"
        f"   path: {s.path}\n"
        f"   text: {s.excerpt or '(no text)'}\n"
        f"   suggested name: {s.suggested}"
        for i, s in enumerate(items, 1)
    )


def rename_results(results: Sequence[RenameResult], verb: str = "Renamed") -> str:
    done = [r for r in results if r.ok and r.new_path != r.old_path]
    failed = [r for r in results if not r.ok]
    lines = [f"{verb} {len(done)} file(s)."]
    lines += [f"  ✓ {r.old_path.name}  →  {r.new_path.name}" for r in done]
    if failed:
        lines.append(f"{len(failed)} failed:")
        lines += [f"  ✗ {r.old_path.name}: {r.error}" for r in failed]
    return "\n".join(lines)


def status(folders: Sequence[Path], stats: IndexStats, db_path: Path, ocr_line: str) -> str:
    folder_lines = "\n".join(
        f"  - {f}" + ("" if f.is_dir() else "  (NOT FOUND)") for f in folders
    ) or "  (none configured; set SCREENSHOT_DIRS)"
    span = (
        f"{stats.oldest.strftime(DATE_FMT)} to {stats.newest.strftime(DATE_FMT)}"
        if stats.total
        else "-"
    )
    return (
        f"Folders:\n{folder_lines}\n"
        f"Screenshots indexed: {stats.total} (dates: {span})\n"
        f"Index file: {db_path}\n"
        f"OCR: {ocr_line}"
    )
