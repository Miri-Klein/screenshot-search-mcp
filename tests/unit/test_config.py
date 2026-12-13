import pytest

from screenshot_search.config import Settings
from screenshot_search.domain import ConfigError


def test_defaults_need_no_environment():
    s = Settings.from_env({})
    assert (s.ocr_languages, s.max_new_per_scan, s.scan_seconds, s.ocr_workers) == ("heb+eng", 300, 40.0, None)


def test_values_come_from_environment():
    s = Settings.from_env({"SCAN_SECONDS": "15", "OCR_WORKERS": "2", "OCR_LANGS": "eng"})
    assert (s.scan_seconds, s.ocr_workers, s.ocr_languages) == (15.0, 2, "eng")


@pytest.mark.parametrize("value", ["abc", "0", "-5"])
def test_bad_number_gives_clear_error(value):
    with pytest.raises(ConfigError, match="SCAN_SECONDS"):
        Settings.from_env({"SCAN_SECONDS": value})
