from datetime import datetime

import pytest

from screenshot_search.services import naming

DAY = datetime(2026, 12, 6, 14, 30)


@pytest.mark.parametrize(
    "stem",
    ["Screenshot 2026-12-06 143000", "צילום מסך 2026-12-06 143000", "Screen Shot 2026-01-01 at 10.00.00",
     "image (3)", "IMG_2045", "20261206_143000", "Capture"],
)
def test_default_names_are_detected(stem):
    assert naming.has_default_name(stem)


@pytest.mark.parametrize("stem", ["2026-12-06 סיסמה לוויפי", "קבלה מקרר", "invoice March"])
def test_meaningful_names_are_left_alone(stem):
    assert not naming.has_default_name(stem)


def test_suggest_uses_date_and_first_words():
    text = "הסיסמה לוויפי: Banana2026\nרשת: HomeNet\nעוד שורה ארוכה מאוד"
    assert naming.suggest_stem(text, DAY) == "2026-12-06 הסיסמה לוויפי Banana2026 רשת HomeNet עוד שורה"


def test_suggest_without_text():
    assert naming.suggest_stem("", DAY) == "2026-12-06 ללא טקסט"


def test_sanitize_removes_windows_forbidden_characters():
    assert naming.sanitize('a<b>c:"d/e\\f|g?h*') == "a b c d e f g h"


def test_sanitize_trims_length_and_trailing_dots():
    assert len(naming.sanitize("x" * 300)) == naming.MAX_STEM
    assert naming.sanitize("name. . ") == "name"


def test_sanitize_avoids_reserved_windows_names():
    assert naming.sanitize("CON") == "_CON"


def test_unique_name_never_reuses_a_taken_name():
    taken = {"a.png", "a (2).png"}
    assert naming.unique_name("a", ".png", taken) == "a (3).png"
    assert naming.unique_name("b", ".png", taken) == "b.png"
