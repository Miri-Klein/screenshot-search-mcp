"""SQLite repository for screenshots and their OCR text."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from ..domain import ImageFile, IndexStats, SearchHit
from .schema import migrate

MIN_FTS_TERM = 3  # the trigram tokenizer cannot match shorter terms
SNIPPET_CHARS = 60


class ScreenshotRepository:
    def __init__(self, db_path: Path | str):
        if str(db_path) != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        # MCP may call tools from worker threads; one connection guarded by a lock.
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._lock = threading.Lock()
        migrate(self._conn)

    def close(self) -> None:
        self._conn.close()

    # ------------------------------------------------------------- writing

    def is_up_to_date(self, image: ImageFile) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT modified, size FROM screenshots WHERE path = ?", (str(image.path),)
            ).fetchone()
        return row is not None and row[0] == image.modified and row[1] == image.size

    def save(self, image: ImageFile, text: str) -> None:
        with self._lock, self._conn:
            self._delete(str(image.path))
            cur = self._conn.execute(
                "INSERT INTO screenshots (path, modified, size) VALUES (?, ?, ?)",
                (str(image.path), image.modified, image.size),
            )
            self._conn.execute(
                "INSERT INTO screenshot_text (rowid, text) VALUES (?, ?)", (cur.lastrowid, text)
            )

    def remove(self, paths: list[Path]) -> int:
        with self._lock, self._conn:
            for p in paths:
                self._delete(str(p))
        return len(paths)

    def record_rename(self, old: Path, new: Path) -> None:
        """Point the index at the new path and log the rename (one transaction)."""
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE screenshots SET path = ? WHERE path = ?", (str(new), str(old))
            )
            self._conn.execute(
                "INSERT INTO rename_history (old_path, new_path) VALUES (?, ?)", (str(old), str(new))
            )

    def last_renames(self, count: int) -> list[tuple[int, Path, Path]]:
        """Most recent renames that were not undone yet: (id, old_path, new_path)."""
        with self._lock:
            rows = self._conn.execute(
                """SELECT id, old_path, new_path FROM rename_history
                   WHERE undone = 0 ORDER BY id DESC LIMIT ?""",
                (count,),
            ).fetchall()
        return [(i, Path(o), Path(n)) for i, o, n in rows]

    def record_undo(self, rename_id: int, current: Path, restored: Path) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE screenshots SET path = ? WHERE path = ?", (str(restored), str(current))
            )
            self._conn.execute("UPDATE rename_history SET undone = 1 WHERE id = ?", (rename_id,))

    def with_text(self, limit: int) -> list[tuple[Path, float, str]]:
        """Newest screenshots with their full text: (path, modified, text)."""
        with self._lock:
            rows = self._conn.execute(
                """SELECT s.path, s.modified, t.text
                   FROM screenshots s JOIN screenshot_text t ON t.rowid = s.id
                   ORDER BY s.modified DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [(Path(p), m, t) for p, m, t in rows]

    def all_paths(self) -> list[Path]:
        with self._lock:
            return [Path(r[0]) for r in self._conn.execute("SELECT path FROM screenshots")]

    def _delete(self, path: str) -> None:
        row = self._conn.execute("SELECT id FROM screenshots WHERE path = ?", (path,)).fetchone()
        if row:
            self._conn.execute("DELETE FROM screenshot_text WHERE rowid = ?", (row[0],))
            self._conn.execute("DELETE FROM screenshots WHERE id = ?", (row[0],))

    # ------------------------------------------------------------- reading

    def search(self, query: str, limit: int = 10, since: datetime | None = None) -> list[SearchHit]:
        """All words must appear. Long words use the FTS index, short ones a LIKE scan."""
        terms = query.split()
        if not terms:
            return []
        long_terms = [t for t in terms if len(t) >= MIN_FTS_TERM]
        short_terms = [t for t in terms if len(t) < MIN_FTS_TERM]

        where, params = [], []
        if long_terms:
            where.append("screenshot_text MATCH ?")
            params.append(" AND ".join('"' + t.replace('"', '""') + '"' for t in long_terms))
        for t in short_terms:
            where.append("screenshot_text.text LIKE ? ESCAPE '\\'")
            params.append("%" + _escape_like(t) + "%")
        if since:
            where.append("s.modified >= ?")
            params.append(since.timestamp())
        order = "rank" if long_terms else "s.modified DESC"

        sql = f"""
            SELECT s.path, s.modified, screenshot_text.text
            FROM screenshot_text JOIN screenshots s ON s.id = screenshot_text.rowid
            WHERE {' AND '.join(where)}
            ORDER BY {order}
            LIMIT ?
        """
        with self._lock:
            rows = self._conn.execute(sql, (*params, limit)).fetchall()
        return [
            SearchHit(Path(p), datetime.fromtimestamp(m), make_snippet(text, terms))
            for p, m, text in rows
        ]

    def get_text(self, path: Path) -> str | None:
        with self._lock:
            row = self._conn.execute(
                """SELECT t.text FROM screenshot_text t
                   JOIN screenshots s ON s.id = t.rowid WHERE s.path = ?""",
                (str(path),),
            ).fetchone()
        return row[0] if row else None

    def contains(self, path: Path) -> bool:
        with self._lock:
            return (
                self._conn.execute(
                    "SELECT 1 FROM screenshots WHERE path = ?", (str(path),)
                ).fetchone()
                is not None
            )

    def recent(self, limit: int = 10) -> list[SearchHit]:
        with self._lock:
            rows = self._conn.execute(
                """SELECT s.path, s.modified, t.text
                   FROM screenshots s JOIN screenshot_text t ON t.rowid = s.id
                   ORDER BY s.modified DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [SearchHit(Path(p), datetime.fromtimestamp(m), make_snippet(t, [])) for p, m, t in rows]

    def stats(self) -> IndexStats:
        with self._lock:
            total, newest, oldest = self._conn.execute(
                "SELECT COUNT(*), MAX(modified), MIN(modified) FROM screenshots"
            ).fetchone()
        return IndexStats(
            total=total,
            newest=datetime.fromtimestamp(newest) if newest else None,
            oldest=datetime.fromtimestamp(oldest) if oldest else None,
        )


def make_snippet(text: str, terms: list[str], width: int = SNIPPET_CHARS) -> str:
    """A one-line excerpt around the first matching term, with the term in [brackets]."""
    flat = " ".join(text.split())
    if not flat:
        return "(no text)"
    lower = flat.lower()
    for term in terms:
        i = lower.find(term.lower())
        if i >= 0:
            start, end = max(0, i - width), min(len(flat), i + len(term) + width)
            body = flat[start:i] + "[" + flat[i : i + len(term)] + "]" + flat[i + len(term) : end]
            return ("…" if start else "") + body + ("…" if end < len(flat) else "")
    return flat[: width * 2] + ("…" if len(flat) > width * 2 else "")


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
