"""MCP tool definitions. Each tool validates input, calls one service, formats output."""

from __future__ import annotations

from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from ..container import Container
from ..services import ScreenshotNotIndexed
from . import formatting

INSTRUCTIONS = """\
Searches the text inside the user's screenshots (Hebrew and English).
Typical flow: index_screenshots (returns within ~40 seconds; newest images first)
-> search_screenshots -> get_screenshot_text or view_screenshot for the best match.
If index_screenshots reports images still waiting, search right away anyway; only call
index_screenshots again if the screenshot was not found.
If a search finds nothing, try a shorter word or part of a word: matching works on word pieces.

Renaming: call suggest_screenshot_names, then show the user the proposed names
(improve them from the text if you can: short, descriptive, keep the date prefix).
Only call rename_screenshots after the user approves the list. undo_renames reverts.
"""

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
CHANGES_FILES = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)


class RenameItem(BaseModel):
    path: str = Field(description="Full path of the screenshot, as returned by other tools")
    new_name: str = Field(description='New file name, e.g. "2026-12-06 סיסמה לוויפי". Extension is kept.')
NOT_INDEXED = "This file is not in the index. Use a path returned by search_screenshots."


def create_server(c: Container) -> MCPServer:
    mcp = MCPServer("screenshot-search", instructions=INSTRUCTIONS)

    @mcp.tool(annotations=ToolAnnotations(idempotent_hint=True, open_world_hint=False))
    def index_screenshots(folder: str | None = None, force: bool = False) -> str:
        """Read the text in screenshots (OCR) and add it to the search index.

        Only new or changed images are processed, so calling it again is quick.
        Call it before searching when the user may have taken new screenshots.

        Args:
            folder: A folder to index. Leave empty for the configured screenshot folders.
            force: Re-read every image even if it is already indexed.
        """
        folders = [Path(folder).expanduser()] if folder else list(c.settings.folders)
        if not folders:
            return "No screenshot folder is configured. Pass `folder` or set SCREENSHOT_DIRS."
        missing = [str(f) for f in folders if not f.is_dir()]
        if missing:
            return "These folders do not exist: " + ", ".join(missing)
        report = c.indexing.sync(folders, force=force)
        return formatting.scan_report(report, c.search.stats().total)

    @mcp.tool(annotations=READ_ONLY)
    def search_screenshots(query: str, limit: int = 10, days_back: int | None = None) -> str:
        """Find screenshots whose text contains all the given words (Hebrew or English).

        Matches pieces of words too, so "סיסמה" also finds "והסיסמה".
        Returns each match's path, date and the text around the match in [brackets].

        Args:
            query: Words to look for, e.g. "סיסמה", "order 4821", "wifi".
            limit: Maximum number of results (1-50).
            days_back: Only screenshots from the last N days, e.g. 1 for "since yesterday".
        """
        if c.search.stats().total == 0:
            return "The index is empty. Call index_screenshots first."
        results = c.search.search(query, limit, days_back)
        if not results:
            return f'No screenshot contains "{query}". Try a shorter word or a word piece.'
        return f'{len(results)} screenshot(s) contain "{query}":\n\n' + formatting.hits(results)

    @mcp.tool(annotations=READ_ONLY)
    def get_screenshot_text(path: str) -> str:
        """Return all the text that was read from one screenshot.

        Args:
            path: Full path as returned by search_screenshots or recent_screenshots.
        """
        try:
            return c.search.full_text(path) or "(no text was found in this image)"
        except ScreenshotNotIndexed:
            return NOT_INDEXED

    @mcp.tool(annotations=READ_ONLY)
    def view_screenshot(path: str) -> Image | str:
        """Show the screenshot image itself, to check details OCR may have misread.

        Args:
            path: Full path as returned by search_screenshots or recent_screenshots.
        """
        try:
            return Image(path=c.search.image_path(path))
        except ScreenshotNotIndexed:
            return NOT_INDEXED

    @mcp.tool(annotations=READ_ONLY)
    def recent_screenshots(limit: int = 10) -> str:
        """List the newest screenshots with the beginning of their text.

        Args:
            limit: How many to list (1-50).
        """
        results = c.search.recent(limit)
        return formatting.hits(results) if results else "The index is empty. Call index_screenshots first."

    @mcp.tool(annotations=READ_ONLY)
    def suggest_screenshot_names(limit: int = 20, only_default_names: bool = True) -> str:
        """Preview meaningful names for screenshots, based on the text inside them.

        Changes nothing on disk. Show the list to the user and ask for approval
        before calling rename_screenshots. You may improve each suggested name
        using the text shown.

        Args:
            limit: How many screenshots to suggest names for (1-50).
            only_default_names: True = only files still named like "Screenshot 2026-..."
                or "צילום מסך ...". False = every indexed screenshot.
        """
        items = c.renaming.suggest(max(1, min(limit, 50)), only_default_names)
        if not items:
            return "No screenshots need renaming (all have meaningful names, or the index is empty)."
        return f"{len(items)} suggestion(s). Nothing was renamed yet:\n\n" + formatting.suggestions(items)

    @mcp.tool(annotations=CHANGES_FILES)
    def rename_screenshots(renames: list[RenameItem]) -> str:
        """Rename screenshots on disk. Only after the user approved the names.

        Each file stays in its folder and keeps its extension. Existing files are
        never overwritten (a " (2)" is added instead). Every rename can be undone
        with undo_renames.

        Args:
            renames: The files to rename and their new names.
        """
        if not renames:
            return "Nothing to rename."
        results = c.renaming.rename_many([(r.path, r.new_name) for r in renames])
        return formatting.rename_results(results)

    @mcp.tool(annotations=CHANGES_FILES)
    def undo_renames(count: int = 1) -> str:
        """Give the last renamed screenshots their previous names back.

        Args:
            count: How many of the most recent renames to undo.
        """
        results = c.renaming.undo(max(1, count))
        if not results:
            return "There are no renames to undo."
        return formatting.rename_results(results, verb="Restored")

    @mcp.tool(annotations=READ_ONLY)
    def index_status() -> str:
        """Show the watched folders, how many screenshots are indexed, and whether OCR works."""
        try:
            ocr_line = c.extractor.describe()
        except Exception as exc:
            ocr_line = f"NOT WORKING ({exc}). Install Tesseract or set TESSERACT_CMD."
        return formatting.status(
            c.settings.folders, c.search.stats(), c.settings.db_path, ocr_line
        )

    return mcp
