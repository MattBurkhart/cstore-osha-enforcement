"""The cache check: each cached file's hash and row count match the manifest."""
import gzip
import json

import pytest

from pipeline import cache


def _store(tmp_path, rows):
    cache.store("pull", rows, ["https://apiprod.dol.gov/v4/get/OSHA/inspection/json?limit=2"],
                raw_dir=tmp_path, manifest=tmp_path / "manifest.json", retrieved="2026-11-21")


def test_a_stored_pull_verifies(tmp_path):
    _store(tmp_path, [{"activity_nr": 1}, {"activity_nr": 2}])
    assert len(cache.verify("pull", tmp_path, tmp_path / "manifest.json")) == 2


def test_control_an_altered_cached_file_fails(tmp_path):
    """Control that must fail: one value changed in a cached file."""
    _store(tmp_path, [{"activity_nr": 1}, {"activity_nr": 2}])
    altered = json.dumps([{"activity_nr": 1}, {"activity_nr": 3}]).encode()
    (tmp_path / "pull.json.gz").write_bytes(gzip.compress(altered))
    with pytest.raises(cache.CacheError, match="sha256"):
        cache.verify("pull", tmp_path, tmp_path / "manifest.json")


def test_control_a_damaged_cached_file_fails(tmp_path):
    _store(tmp_path, [{"activity_nr": 1}, {"activity_nr": 2}])
    path = tmp_path / "pull.json.gz"
    path.write_bytes(path.read_bytes()[:-6])
    with pytest.raises(cache.CacheError, match="cannot be read"):
        cache.verify("pull", tmp_path, tmp_path / "manifest.json")


def test_the_same_rows_always_give_the_same_file(tmp_path):
    _store(tmp_path, [{"activity_nr": 1}])
    first = (tmp_path / "pull.json.gz").read_bytes()
    _store(tmp_path, [{"activity_nr": 1}])
    assert (tmp_path / "pull.json.gz").read_bytes() == first


def test_a_url_carrying_the_key_parameter_is_refused(tmp_path):
    with pytest.raises(cache.CacheError):
        cache.store("pull", [], ["https://apiprod.dol.gov/v4/x?X-API-KEY=anything"],
                    raw_dir=tmp_path, manifest=tmp_path / "manifest.json")


def test_every_cached_file_is_committed_and_matches_the_manifest():
    entries = cache.read_manifest()
    assert entries
    for name, entry in entries.items():
        cache.verify(name)
        assert "X-API-KEY" not in json.dumps(entry)


def test_no_cached_file_is_missing_from_the_manifest():
    listed = {entry["file"] for entry in cache.read_manifest().values()}
    on_disk = {str(p.relative_to(cache.RAW)) for p in cache.RAW.rglob("*.json.gz")}
    assert on_disk == listed
