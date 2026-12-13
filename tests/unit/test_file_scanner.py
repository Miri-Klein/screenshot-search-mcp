from screenshot_search.config import IMAGE_EXTENSIONS
from screenshot_search.services import FileScanner
from tests.conftest import touch


def test_finds_images_recursively_and_ignores_other_files(shots):
    touch(shots, "a.png")
    touch(shots, "B.JPG")
    touch(shots, "sub/c.webp")
    touch(shots, "notes.txt")

    names = sorted(i.path.name for i in FileScanner(IMAGE_EXTENSIONS).find_images([shots]))
    assert names == ["B.JPG", "a.png", "c.webp"]


def test_missing_folder_is_skipped(tmp_path):
    assert list(FileScanner(IMAGE_EXTENSIONS).find_images([tmp_path / "nope"])) == []


def test_same_folder_twice_yields_each_file_once(shots):
    touch(shots, "a.png")
    assert len(list(FileScanner(IMAGE_EXTENSIONS).find_images([shots, shots]))) == 1
