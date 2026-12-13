import pytest

from screenshot_search.config import IMAGE_EXTENSIONS
from screenshot_search.services import FileScanner, IndexingService
from tests.conftest import touch


def test_indexes_new_images(shots, indexing, repo):
    touch(shots, "wifi.png")
    touch(shots, "order.png")
    report = indexing.sync([shots])
    assert (report.scanned, report.indexed, report.errors) == (2, 2, [])
    assert repo.stats().total == 2


def test_unchanged_images_are_not_ocrd_again(shots, indexing, fake_ocr):
    touch(shots, "wifi.png")
    indexing.sync([shots])
    report = indexing.sync([shots])
    assert (report.indexed, report.skipped) == (0, 1)
    assert len(fake_ocr.calls) == 1


def test_changed_image_is_reindexed(shots, indexing):
    touch(shots, "wifi.png", mtime=1_000_000)
    indexing.sync([shots])
    touch(shots, "wifi.png", mtime=2_000_000)
    assert indexing.sync([shots]).indexed == 1


def test_force_reindexes_everything(shots, indexing):
    touch(shots, "wifi.png")
    indexing.sync([shots])
    assert indexing.sync([shots], force=True).indexed == 1


def test_deleted_image_is_forgotten(shots, indexing, repo):
    touch(shots, "wifi.png")
    order = touch(shots, "order.png")
    indexing.sync([shots])
    order.unlink()
    report = indexing.sync([shots])
    assert report.removed == 1 and repo.stats().total == 1


def test_one_bad_image_does_not_stop_the_scan(shots, indexing):
    touch(shots, "wifi.png")
    touch(shots, "corrupt.png")  # FakeExtractor raises for unknown names
    report = indexing.sync([shots])
    assert report.indexed == 1 and len(report.errors) == 1
    assert "corrupt.png" in report.errors[0]


def test_limit_per_call_postpones_the_rest(shots, repo, fake_ocr):
    for name in ["wifi.png", "order.png", "bank.jpg"]:
        touch(shots, name)
    service = IndexingService(repo, fake_ocr, FileScanner(IMAGE_EXTENSIONS), max_new_per_scan=2)

    first = service.sync([shots])
    assert (first.indexed, first.postponed) == (2, 1)
    second = service.sync([shots])
    assert (second.indexed, second.postponed) == (1, 0)


def test_time_budget_stops_early_and_newest_go_first(shots, repo, fake_ocr):
    touch(shots, "order.png", mtime=1_000_000)
    touch(shots, "wifi.png", mtime=2_000_000)  # newer
    service = IndexingService(
        repo, fake_ocr, FileScanner(IMAGE_EXTENSIONS), time_budget_seconds=0, workers=1
    )
    report = service.sync([shots])
    assert (report.indexed, report.postponed) == (0, 2)  # budget already used up

    service.time_budget_seconds = 60
    service.max_new_per_scan = 1
    service.sync([shots])
    assert [p.name for p in repo.all_paths()] == ["wifi.png"]


def test_parallel_workers_index_everything(shots, repo, fake_ocr):
    for name in ["wifi.png", "order.png", "bank.jpg"]:
        touch(shots, name)
    service = IndexingService(repo, fake_ocr, FileScanner(IMAGE_EXTENSIONS), workers=3)
    assert service.sync([shots]).indexed == 3


def test_a_real_bug_is_not_swallowed(shots, repo):
    class BuggyExtractor:
        def extract(self, image_path):
            raise ZeroDivisionError("bug in our code")

        def describe(self):
            return "buggy"

    touch(shots, "wifi.png")
    service = IndexingService(repo, BuggyExtractor(), FileScanner(IMAGE_EXTENSIONS), workers=1)
    with pytest.raises(ZeroDivisionError):
        service.sync([shots])
