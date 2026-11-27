from pathlib import Path

from migrate import pending_migrations


def test_pending_skips_applied_and_sorts_by_name():
    files = [Path("0003_c.sql"), Path("0001_init.sql"), Path("0002_jobs.sql")]
    assert [f.name for f in pending_migrations(files, {"0001_init"})] == [
        "0002_jobs.sql",
        "0003_c.sql",
    ]


def test_pending_empty_when_all_applied():
    files = [Path("0001_init.sql")]
    assert pending_migrations(files, {"0001_init"}) == []
