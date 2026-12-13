"""The MCP layer: tools are registered and wired to the services."""

import asyncio

from screenshot_search.config import Settings
from screenshot_search.container import Container
from screenshot_search.server import create_server
from tests.conftest import touch

EXPECTED_TOOLS = {
    "index_screenshots",
    "search_screenshots",
    "get_screenshot_text",
    "view_screenshot",
    "recent_screenshots",
    "index_status",
    "suggest_screenshot_names",
    "rename_screenshots",
    "undo_renames",
}


def _server(tmp_path, shots, fake_ocr):
    settings = Settings.from_env(
        {"SCREENSHOT_DIRS": str(shots), "SCREENSHOT_DB": str(tmp_path / "srv.db")}
    )
    return create_server(Container.build(settings, extractor=fake_ocr))


def _text(result) -> str:
    return "\n".join(getattr(block, "text", "") for block in result.content)


def test_all_tools_are_registered(tmp_path, shots, fake_ocr):
    tools = asyncio.run(_server(tmp_path, shots, fake_ocr).list_tools())
    assert {t.name for t in tools} == EXPECTED_TOOLS


def test_index_then_search_through_mcp(tmp_path, shots, fake_ocr):
    touch(shots, "wifi.png")
    server = _server(tmp_path, shots, fake_ocr)

    out = _text(asyncio.run(server.call_tool("index_screenshots", {})))
    assert "1 new/changed indexed" in out

    out = _text(asyncio.run(server.call_tool("search_screenshots", {"query": "סיסמה"})))
    assert "wifi.png" in out


def test_search_on_empty_index_explains_what_to_do(tmp_path, shots, fake_ocr):
    out = _text(asyncio.run(_server(tmp_path, shots, fake_ocr).call_tool("search_screenshots", {"query": "x"})))
    assert "index_screenshots" in out
