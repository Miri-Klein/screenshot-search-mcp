"""Entry point:  python -m screenshot_search   (or the `screenshot-search-mcp` command)."""

from __future__ import annotations

import logging
import sys

from .config import Settings
from .container import Container
from .server import create_server


def main() -> None:
    # MCP speaks JSON over stdout, so every log line must go to stderr.
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    container = Container.build(Settings.from_env())
    create_server(container).run()


if __name__ == "__main__":
    main()
