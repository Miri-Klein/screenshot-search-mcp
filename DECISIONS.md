# Decision Log

**English** | [עברית](DECISIONS.he.md)

Each decision: the options, what was chosen, and why.

---

## 1. Layered architecture with a composition root

**Options:** one `server.py` file · flat modules · layers (`domain`, `ocr`, `storage`, `services`, `server`).
**Chosen:** layers, wired together only in `container.py`.
**Why:** each layer knows only the layers below it. SQL lives only in `storage/`, Tesseract only in `ocr/`, MCP only in `server/`. Any of them can be replaced without touching the rest, and services can be tested without MCP, SQLite files or OCR.

## 2. OCR behind an interface (`TextExtractor` Protocol)

**Options:** call `pytesseract` directly from the services · an interface with one implementation.
**Chosen:** a `Protocol` with `TesseractExtractor`, and a `FakeExtractor` in the tests.
**Why:** unit tests run in about two seconds with no Tesseract installed. Swapping to another OCR engine (EasyOCR, a cloud API) is one new class and one line in `container.py`.

## 3. Storage: SQLite FTS5 with the `trigram` tokenizer

**Options:** a JSON file + `in` search · SQLite `LIKE` · FTS5 `unicode61` · FTS5 `trigram` · embeddings.
**Chosen:** FTS5 `trigram`, with a `LIKE` fallback for words shorter than 3 characters.
**Why:** Hebrew attaches prefixes to words (ה, ו, ל, ב...). With word tokenizers, searching "סיסמה" misses "והסיסמה". Trigram matches any piece of a word, and is built into Python's SQLite with no extra dependency. Embeddings were left as a future extension.

## 4. Incremental indexing by file fingerprint

**Options:** re-OCR everything on each scan · content hash · `(mtime, size)` fingerprint.
**Chosen:** `(mtime, size)`.
**Why:** OCR is the slow part (seconds per image). Hashing would read every file on every scan; mtime + size is free and enough to detect a changed screenshot. Deleted files are removed from the index on each scan.

## 5. Scans are time-limited, newest first, and parallel

**Options:** OCR all new images in one call · a fixed count per call · a time budget.
**Chosen:** a 40-second budget per call, newest screenshots first, several images OCR'd in parallel.
**Why:** this came from real use. The first version OCR'd up to 300 images per call; on a real screenshot folder one call ran for over 20 minutes and looked frozen. Now each call returns quickly, the most recent screenshots (the ones people usually look for) are searchable after the first call, and the rest are picked up by the next calls. Every image is saved as soon as it is read, so stopping early never loses work. Tesseract runs as a separate process per image, so threads really run in parallel.

## 6. Renaming: preview → approve → rename → undo

**Options:** rename automatically while indexing · one tool that renames directly · a separate preview step.
**Chosen:** `suggest_screenshot_names` (changes nothing) → user approval → `rename_screenshots` → `undo_renames`.
**Why:** renaming the user's files is a visible, side-effecting action, so the user must see the list first. Safety rules: only indexed files, same folder, same extension, never overwrite (" (2)" is added), Windows-illegal characters removed, every rename logged in `rename_history` so it can be undone.

## 7. Name rules as pure functions

**Chosen:** `services/naming.py` has no disk access.
**Why:** sanitizing, default-name detection and collision handling are the trickiest logic, and pure functions can be tested exhaustively without creating files.

## 8. Schema migrations with `PRAGMA user_version`

**Options:** delete and rebuild the index on schema change · versioned migrations.
**Chosen:** versioned migrations.
**Why:** rebuilding means hours of OCR again. Adding the `rename_history` table in version 2 upgraded existing indexes automatically.

## 9. Errors: one base class, one class per concern

**Chosen:** `ScreenshotSearchError` with `ConfigError`, `OcrError`, `ScreenshotNotIndexed`, `RenameError`.
**Why:** only expected failures are caught. A corrupt image becomes `OcrError` and is reported without stopping the scan; a bug in our own code (any other exception) is not swallowed, and a test checks this. Batch renames return a result per file instead of raising, so one locked file does not stop the batch.

## 10. Security: tools only touch indexed files

**Chosen:** `view_screenshot` and `rename_screenshots` refuse any path that is not in the index.
**Why:** the tool arguments come from the model. Without this check, a path like `C:\Users\...\secret.png` could be read or renamed.

---

## Problems found along the way

| Problem | How it was found | Fix |
|---|---|---|
| One scan ran for 20+ minutes | Real use in Claude Desktop | Time budget, newest first, parallel OCR (decision 5) |
| Tesseract adds invisible direction marks (U+200E/U+200F) around Hebrew | Inspecting the raw OCR output | Stripped in `clean_text()` |
| Hebrew test images came out reversed | The Hebrew integration test failed | Reverse only when Pillow lacks `libraqm` |
| Dark-mode screenshots OCR poorly | Integration test with a dark image | Invert images whose mean brightness is low |
| Scanning the Desktop by default was far too broad | Reviewing the default folders | Defaults are only the Screenshots folders |
