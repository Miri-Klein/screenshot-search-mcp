"""Database schema and migrations.

The FTS5 'trigram' tokenizer matches any 3+ character piece of a word, so a
search for "סיסמה" also finds "והסיסמה" and "לסיסמה". That matters a lot in
Hebrew, where prefixes are glued to the word.
"""

from __future__ import annotations

import sqlite3

SCHEMA_VERSION = 2

_V1 = """
CREATE TABLE IF NOT EXISTS screenshots (
    id          INTEGER PRIMARY KEY,
    path        TEXT    NOT NULL UNIQUE,
    modified    REAL    NOT NULL,
    size        INTEGER NOT NULL,
    indexed_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_screenshots_modified ON screenshots(modified);

CREATE VIRTUAL TABLE IF NOT EXISTS screenshot_text USING fts5(
    text,
    tokenize = 'trigram'
);
"""

# v2: a log of every rename, so renames can be undone.
_V2 = """
CREATE TABLE IF NOT EXISTS rename_history (
    id          INTEGER PRIMARY KEY,
    old_path    TEXT NOT NULL,
    new_path    TEXT NOT NULL,
    renamed_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    undone      INTEGER NOT NULL DEFAULT 0
);
"""

_MIGRATIONS = {1: _V1, 2: _V2}


def migrate(conn: sqlite3.Connection) -> None:
    """Bring the database up to SCHEMA_VERSION. Safe to call on every start."""
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    for version in range(current + 1, SCHEMA_VERSION + 1):
        conn.executescript(_MIGRATIONS[version])
        conn.execute(f"PRAGMA user_version = {version}")
    conn.commit()
