"""One error class per layer, all under one base class.

Catch ScreenshotSearchError to catch every error this project raises on purpose.
Anything else that escapes is a bug, and should not be caught silently.
"""


class ScreenshotSearchError(Exception):
    """Base class for every error of the project."""


class ConfigError(ScreenshotSearchError):
    """An environment variable has an invalid value."""


class OcrError(ScreenshotSearchError):
    """An image could not be read (corrupt file, unsupported format, Tesseract failed)."""


class ScreenshotNotIndexed(ScreenshotSearchError, LookupError):
    """A path that is not in the index, or was deleted from disk."""


class RenameError(ScreenshotSearchError):
    """A screenshot could not be renamed or restored."""
