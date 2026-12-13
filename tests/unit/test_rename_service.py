import pytest

from screenshot_search.services import RenameService
from tests.conftest import touch


@pytest.fixture
def renaming(repo):
    return RenameService(repo)


@pytest.fixture
def indexed(shots, indexing, fake_ocr):
    fake_ocr.texts["Screenshot 2026-12-06 101010.png"] = "הסיסמה לוויפי Banana2026"
    fake_ocr.texts["קבלה מקרר.png"] = "חשבונית מקרר"
    touch(shots, "Screenshot 2026-12-06 101010.png")
    touch(shots, "קבלה מקרר.png")
    indexing.sync([shots])
    return shots


def test_suggest_only_default_names_and_changes_nothing(indexed, renaming):
    items = renaming.suggest()
    assert [i.path.name for i in items] == ["Screenshot 2026-12-06 101010.png"]
    assert "הסיסמה לוויפי" in items[0].suggested and items[0].suggested.endswith(".png")
    assert (indexed / "Screenshot 2026-12-06 101010.png").exists()


def test_suggest_all_names(indexed, renaming):
    assert len(renaming.suggest(only_default_names=False)) == 2


def test_rename_moves_file_and_keeps_index_and_search_working(indexed, renaming, search):
    old = indexed / "Screenshot 2026-12-06 101010.png"
    result = renaming.rename(str(old), "סיסמה לוויפי")
    assert result.ok and result.new_path.name == "סיסמה לוויפי.png"
    assert not old.exists() and result.new_path.exists()
    assert [h.path.name for h in search.search("Banana")] == ["סיסמה לוויפי.png"]


def test_extension_is_kept_even_if_given(indexed, renaming):
    old = indexed / "Screenshot 2026-12-06 101010.png"
    assert renaming.rename(str(old), "wifi.png").new_path.name == "wifi.png"


def test_never_overwrites_existing_file(indexed, renaming):
    old = indexed / "Screenshot 2026-12-06 101010.png"
    result = renaming.rename(str(old), "קבלה מקרר")
    assert result.new_path.name == "קבלה מקרר (2).png"
    assert (indexed / "קבלה מקרר.png").exists()


def test_refuses_files_outside_the_index(tmp_path, renaming):
    stranger = touch(tmp_path, "Screenshot 1.png")
    result = renaming.rename(str(stranger), "hacked")
    assert not result.ok and stranger.exists()


def test_illegal_name_is_cleaned(indexed, renaming):
    old = indexed / "Screenshot 2026-12-06 101010.png"
    assert renaming.rename(str(old), 'a/b:c?').new_path.name == "a b c.png"


def test_undo_restores_name_and_index(indexed, renaming, search):
    old = indexed / "Screenshot 2026-12-06 101010.png"
    renaming.rename(str(old), "wifi")
    undone = renaming.undo()
    assert undone[0].ok and old.exists()
    assert [h.path.name for h in search.search("Banana")] == [old.name]
    assert renaming.undo() == []  # nothing left to undo


def test_rename_many_reports_each_file(indexed, renaming, tmp_path):
    old = indexed / "Screenshot 2026-12-06 101010.png"
    results = renaming.rename_many([(str(old), "wifi"), (str(tmp_path / "nope.png"), "x")])
    assert [r.ok for r in results] == [True, False]
