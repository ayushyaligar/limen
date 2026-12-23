"""Data contract: each company is tracked on exactly one platform.

Some companies keep a board on two platforms (Helsing mirrors the same 152
jobs on Greenhouse and Ashby). Job ids differ between platforms, so the
loader can't tell they're the same job: tracking both would double-count.
"""

from pipelines.common.fetch import companies_file, load_slugs
from pipelines.run import SOURCES


def test_no_company_is_tracked_on_two_platforms():
    seen: dict[str, str] = {}
    clashes = []
    for name in SOURCES:
        for slug in load_slugs(companies_file(name)):
            if slug in seen:
                clashes.append(f"{slug}: {seen[slug]} and {name}")
            seen[slug] = name
    assert not clashes, clashes
