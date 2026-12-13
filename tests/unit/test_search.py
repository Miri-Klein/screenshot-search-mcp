import time

import pytest

from screenshot_search.services import ScreenshotNotIndexed
from screenshot_search.storage.repository import make_snippet
from tests.conftest import touch

DAY = 24 * 3600


@pytest.fixture
def indexed(shots, indexing):
    now = time.time()
    touch(shots, "wifi.png", mtime=now - 3600)  # an hour ago
    touch(shots, "order.png", mtime=now - 10 * DAY)  # ten days ago
    touch(shots, "bank.jpg", mtime=now - 2 * DAY)
    indexing.sync([shots])
    return shots


def names(hits):
    return [h.path.name for h in hits]


def test_hebrew_word_piece_matches_word_with_prefix(indexed, search):
    # "סיסמה" is inside "הסיסמה": the trigram index handles Hebrew prefixes.
    assert names(search.search("סיסמה")) == ["wifi.png"]


def test_english_is_case_insensitive(indexed, search):
    assert names(search.search("ORDER")) == ["order.png"]


def test_numbers(indexed, search):
    assert names(search.search("48213")) == ["order.png"]


def test_all_words_must_match(indexed, search):
    assert names(search.search("order Tuesday")) == ["order.png"]
    assert search.search("order סיסמה") == []


def test_short_words_fall_back_to_like(indexed, search):
    assert names(search.search("on")) == ["order.png"]


def test_days_back_filter(indexed, search):
    assert names(search.search("order", days_back=30)) == ["order.png"]
    assert search.search("order", days_back=3) == []


def test_snippet_marks_the_match(indexed, search):
    assert "[48213]" in search.search("48213")[0].snippet


def test_special_characters_do_not_break_the_query(indexed, search):
    for q in ['"', "a*b", "50%", "x_y", "(", "AND OR NOT"]:
        search.search(q)  # must not raise


def test_recent_is_newest_first(indexed, search):
    assert names(search.recent()) == ["wifi.png", "bank.jpg", "order.png"]


def test_full_text_and_unknown_path(indexed, search):
    assert "Banana2026" in search.full_text(str(indexed / "wifi.png"))
    with pytest.raises(ScreenshotNotIndexed):
        search.full_text("C:/not/indexed.png")


def test_image_path_refuses_files_outside_the_index(indexed, search, tmp_path):
    secret = tmp_path / "secret.png"
    secret.write_bytes(b"x")
    with pytest.raises(ScreenshotNotIndexed):
        search.image_path(str(secret))
    assert search.image_path(str(indexed / "wifi.png")).name == "wifi.png"


def test_make_snippet_trims_long_text():
    text = "x " * 200 + "needle" + " y" * 200
    s = make_snippet(text, ["needle"], width=10)
    assert s.startswith("…") and s.endswith("…") and "[needle]" in s


def test_project_errors_share_one_base_class():
    from screenshot_search.domain import ScreenshotSearchError
    assert issubclass(ScreenshotNotIndexed, ScreenshotSearchError)
