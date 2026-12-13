# Screenshot Search MCP 📸🔎

**English** | [עברית](README.he.md)

An MCP server that makes **the text inside your screenshots** searchable.
Ask Claude "find the screenshot with the Wi-Fi password", and it finds it, shows you the text, and can even show you the image itself.

- **OCR** in Hebrew and English (Tesseract)
- **Full-text search** with SQLite FTS5 and a trigram tokenizer, so a search for a word also finds it inside longer words (important for Hebrew, where prefixes attach to the word)
- **Incremental indexing**: only new or changed images are OCR'd, and deleted images are removed from the index
- **Rename by content**: `Screenshot 2026-12-06 101010.png` becomes `2026-12-06 WiFi password.png`, only after approval, and every rename can be undone
- Dark-mode screenshots are supported
- 61 tests, including a real end-to-end OCR test
- Every design choice and its reasons: [DECISIONS.md](DECISIONS.md)

---

## Tools Claude gets

| Tool | What it does |
|---|---|
| `index_screenshots` | Scans the folders and OCRs new images |
| `search_screenshots` | Searches by words, optionally only in the last N days |
| `get_screenshot_text` | Returns all the text read from one screenshot |
| `view_screenshot` | Returns the image itself, so Claude can look at it |
| `recent_screenshots` | Lists the newest screenshots |
| `index_status` | System status: folders, index size, whether OCR works |
| `suggest_screenshot_names` | **Preview** of new names based on the text. Changes nothing on disk |
| `rename_screenshots` | Renames files, only after the user approved the list |
| `undo_renames` | Restores the previous names |

**Safe renaming:** only indexed screenshots can be renamed; a file stays in its folder and keeps its extension; an existing file is never overwritten (` (2)` is added instead); characters Windows forbids are removed; and every rename is logged in a history table so it can be undone.

---

## Architecture

The project uses a **layered architecture**. Each layer only knows the layers below it:

```
┌──────────────────────────────────────────────┐
│  server/     MCP layer: tool definitions and │  ← Presentation
│              output formatting. Thin, no     │
│              business logic                  │
├──────────────────────────────────────────────┤
│  services/   Use cases: indexing, search,    │  ← Application
│              renaming, file scanning         │
├──────────────────────┬───────────────────────┤
│  ocr/                │  storage/             │  ← Infrastructure
│  image → text        │  SQLite + FTS5        │
├──────────────────────┴───────────────────────┤
│  domain/     Plain data objects, no I/O      │  ← Domain
└──────────────────────────────────────────────┘
      container.py wires everything together (Composition Root)
```

**Design principles:**

1. **Separation of Concerns**: only `storage/` knows SQL, only `ocr/` knows Tesseract, and only `server/` knows MCP. Each can be replaced without touching the others.
2. **Dependency Inversion**: services depend on the `TextExtractor` protocol, not on Tesseract. Tests swap in a `FakeExtractor`, so they run in about a second without real OCR.
3. **Dependency Injection**: every class receives what it needs through its constructor. The wiring happens in one place only, `container.py`.
4. **Repository Pattern**: `ScreenshotRepository` hides the database behind methods like `search()` and `save()`.
5. **Resilience and performance**: one broken image never stops a scan; each scan call is time-limited (40 seconds) and starts with the newest screenshots, so they are searchable right away; OCR runs on several images in parallel; `view_screenshot` refuses files that are not in the index (security).
6. **Schema migrations**: `PRAGMA user_version` lets the database structure be upgraded without losing data. That is how the `rename_history` table was added in version 2: an existing index upgrades automatically.
7. **Pure logic kept separate**: the file-naming rules (`naming.py`) are functions with no disk access, so they are easy to unit-test.

---

## Folder structure

```
screenshot-search-mcp/
├── pyproject.toml              Project settings, dependencies, entry point
├── README.md                   This file (English)
├── README.he.md                Hebrew version
├── DECISIONS.md                Decision log: options, choice, and why
├── DECISIONS.he.md             Decision log in Hebrew
├── src/screenshot_search/
│   ├── __main__.py             Entry point: python -m screenshot_search
│   ├── config.py               Settings from environment variables, with defaults
│   ├── container.py            Wires all components (Composition Root)
│   ├── domain/
│   │   ├── exceptions.py       One base error class, one class per concern
│   │   └── models.py           ImageFile, SearchHit, ScanReport, IndexStats, ...
│   ├── ocr/
│   │   ├── base.py             The TextExtractor interface
│   │   ├── preprocessing.py    Image prep: grayscale, upscaling, dark-mode inversion
│   │   └── tesseract.py        Tesseract implementation
│   ├── storage/
│   │   ├── schema.py           Tables, FTS5 index and migrations
│   │   └── repository.py       All SQL queries
│   ├── services/
│   │   ├── file_scanner.py     Finds image files in folders
│   │   ├── indexing_service.py Keeps the index in sync with the disk
│   │   ├── naming.py           File-naming rules (pure functions)
│   │   ├── rename_service.py   Name suggestions, renaming and undo
│   │   └── search_service.py   Search, full text, image access
│   └── server/
│       ├── app.py              The nine MCP tools
│       └── formatting.py       Formats the replies Claude reads
└── tests/
    ├── conftest.py             FakeExtractor and shared fixtures
    ├── unit/                   Fast tests, no Tesseract needed
    └── integration/            Real OCR on images generated by the test
```

---

## Installation (Windows)

**1. Install Tesseract** (the engine that reads text from images)
Download the installer from [UB-Mannheim/tesseract](https://github.com/UB-Mannheim/tesseract/wiki). During setup, under *Additional language data*, select **Hebrew**.
It installs to `C:\Program Files\Tesseract-OCR\`, where the server finds it automatically.

**2. Install the project**
```bash
cd screenshot-search-mcp
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

**3. Run the tests**
```bash
.venv\Scripts\python.exe -m pytest -v
```

**4. Connect to Claude Desktop**
In Claude Desktop open **Settings → Developer → Edit Config** and add (use your own paths):

```json
{
  "mcpServers": {
    "screenshot-search": {
      "command": "C:\\path\\to\\screenshot-search-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "screenshot_search"],
      "env": {
        "SCREENSHOT_DIRS": "C:\\Users\\YOU\\Pictures\\Screenshots"
      }
    }
  }
}
```

Then quit Claude Desktop completely and open it again.

**5. Try it**
> "Scan my screenshots and find the one with the order number"
>
> "Suggest new names for my screenshots based on what's in them"

---

## Settings (environment variables, all optional)

| Variable | Default | Description |
|---|---|---|
| `SCREENSHOT_DIRS` | `Pictures\Screenshots` and the OneDrive equivalent | Several folders separated by `;` |
| `SCREENSHOT_DB` | `~/.screenshot_search/index.db` | Location of the index file |
| `OCR_LANGS` | `heb+eng` | Tesseract languages |
| `TESSERACT_CMD` | auto-detected | Full path to `tesseract.exe` |
| `MAX_NEW_PER_SCAN` | `300` | Maximum new images per scan call |
| `SCAN_SECONDS` | `40` | How long one scan call runs before returning |
| `OCR_WORKERS` | CPU cores − 1 (max 4) | How many images are read in parallel |

---

## Ideas for extension

- **Semantic search**: add embeddings so "the fridge receipt" also finds "refrigerator invoice". This only adds an implementation in the `storage/` layer.
- **Another OCR engine**: a new class implementing `TextExtractor` (e.g. EasyOCR) and a one-line change in `container.py`.
- **Automatic watching**: the `watchdog` library could index a screenshot the moment it is saved.
