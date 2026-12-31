"""The key never reaches the working tree, a cached URL or an error message."""
import gzip
import os

import pytest
import requests

from pipeline import dol_api
from pipeline.keyscan import read_for_scan, scan_text, scan_tree

ROOT = dol_api.ROOT


def _fake_key() -> str:
    # Built at run time so this file does not itself contain a key-shaped string.
    return "".join(["Qx7", "_", "aB3dE" * 7, "zZ9k"])


def test_the_working_tree_holds_nothing_shaped_like_a_key():
    assert scan_tree(ROOT) == []


def test_the_real_key_is_nowhere_but_dot_env():
    key = os.environ.get("DOL_API_KEY", "").strip()
    env_file = ROOT / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("DOL_API_KEY="):
                key = line.split("=", 1)[1].strip()
    if not key:
        pytest.skip("no key available to look for")
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if path.is_file() and rel.parts[0] not in {".git", ".venv"} and path.name != ".env":
            assert key not in read_for_scan(path), f"key found in {rel}"


def test_control_a_planted_fake_key_is_caught(tmp_path):
    """Control that must fail: a fake key planted in a file and in a URL."""
    assert len(_fake_key()) == 43
    (tmp_path / "notes.txt").write_text(f"remember: {_fake_key()}\n")
    (tmp_path / "manifest.json").write_text(
        '{"url": "https://apiprod.dol.gov/v4/datasets?X-API-KEY=%s"}' % ("abcdefghij" + "0123456789"))
    (tmp_path / "pull.json.gz").write_bytes(gzip.compress(f'[{{"note": "{_fake_key()}"}}]'.encode()))
    assert scan_tree(tmp_path) == [("manifest.json", 1), ("notes.txt", 1), ("pull.json.gz", 1)]


def test_ordinary_text_and_hashes_are_not_flagged():
    sha = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
    assert scan_text(f"sha256 {sha} and X-API-KEY=<api_key> and stage1_inspections_naics_445") == []


def test_public_urls_never_carry_the_key():
    url = dol_api.public_url("get/OSHA/inspection/json", {"limit": 1, "X-API-KEY": _fake_key()})
    assert "X-API-KEY" not in url and _fake_key() not in url


def test_a_failed_request_does_not_leak_the_key(monkeypatch):
    key = _fake_key()
    monkeypatch.setenv("DOL_API_KEY", key)
    monkeypatch.setattr(dol_api, "_wait_for_rate_limit", lambda: None)

    def boom(url, params=None, timeout=None):
        raise requests.ConnectionError(f"failed for url: {url}?X-API-KEY={params['X-API-KEY']}")

    monkeypatch.setattr(dol_api.requests, "get", boom)
    with pytest.raises(dol_api.DolApiError) as err:
        dol_api.get("get/OSHA/inspection/json", {"limit": 1})
    assert key not in str(err.value) and "<key removed>" in str(err.value)
    assert err.value.__cause__ is None and err.value.__suppress_context__


def test_without_a_key_the_client_stops_with_a_clear_message(monkeypatch):
    monkeypatch.delenv("DOL_API_KEY", raising=False)
    with pytest.raises(dol_api.DolApiError, match="DOL_API_KEY is not set"):
        dol_api.get_key()
