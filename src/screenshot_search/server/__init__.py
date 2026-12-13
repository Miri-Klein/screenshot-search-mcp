"""Presentation layer: exposes the services as MCP tools. Thin on purpose."""

from .app import create_server

__all__ = ["create_server"]
