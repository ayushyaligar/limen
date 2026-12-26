from pathlib import Path

from migrate import checksum, edited_migrations, pending_migrations


def test_pending_skips_applied_and_sorts_by_name():
    files = [Path("0003_c.sql"), Path("0001_init.sql"), Path("0002_jobs.sql")]
    assert [f.name for f in pending_migrations(files, {"0001_init"})] == [
        "0002_jobs.sql",
        "0003_c.sql",
    ]


def test_pending_empty_when_all_applied():
    files = [Path("0001_init.sql")]
    assert pending_migrations(files, {"0001_init"}) == []


def test_edited_after_it_ran():
    files = {"0001_a": "SELECT 1", "0002_b": "SELECT 2 -- edited", "0003_c": "SELECT 3"}
    applied = {"0001_a": checksum("SELECT 1"), "0002_b": checksum("SELECT 2"), "0003_c": None}
    assert edited_migrations(files, applied) == ["0002_b"]
