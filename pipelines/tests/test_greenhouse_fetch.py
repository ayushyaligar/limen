import gzip
import json

from pipelines.greenhouse.fetch import load_slugs, save_raw


def test_load_slugs_skips_comments_and_blanks(tmp_path):
    f = tmp_path / "companies.txt"
    f.write_text("# header\nStripe\n\n  figma  # design tool\n", encoding="utf-8")
    assert load_slugs(f) == ["stripe", "figma"]


def test_save_raw_round_trips_unicode(tmp_path):
    payload = {"jobs": [{"title": "Ingénieure logiciel", "content": "world’s"}]}
    path = save_raw(payload, tmp_path / "2026-11-27", "acme")
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        assert json.load(fh) == payload
