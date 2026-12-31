"""Raw-pull cache with a manifest.

Each raw pull is one gzip-compressed JSON file under data/raw/, committed to
git so that a clone rebuilds every table and chart with no key and no pull.
The manifest records, for each file: the request URLs without the key, the
date retrieved, the row count and a sha256.

The sha256 is of the JSON text before compression, so it is the same hash
that was recorded when the rows were pulled, whatever compressed them.
`verify` is the check that a cached file still matches its manifest entry; an
altered file fails it.
"""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
from typing import Callable

from pipeline.dol_api import KEY_PARAM, ROOT

RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "manifest.json"


class CacheError(RuntimeError):
    pass


SUFFIX = ".json.gz"


def _read_text(path: Path, name: str) -> bytes:
    """The JSON text inside a cached file."""
    try:
        return gzip.decompress(path.read_bytes())
    except (OSError, EOFError, ValueError) as exc:
        raise CacheError(f"{name}: cached file cannot be read ({exc})") from None


def _write_text(path: Path, text: bytes) -> None:
    # mtime=0 and no file name in the header: the same rows give the same bytes.
    path.write_bytes(gzip.compress(text, compresslevel=9, mtime=0))


def sha256_of(text: bytes) -> str:
    return hashlib.sha256(text).hexdigest()


def read_manifest(manifest: Path = MANIFEST) -> dict:
    if not manifest.exists():
        return {}
    return json.loads(manifest.read_text())


def _write_manifest(entries: dict, manifest: Path) -> None:
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(entries, indent=2, sort_keys=True) + "\n")


def store(name: str, rows: list, urls: list[str], raw_dir: Path = RAW,
          manifest: Path = MANIFEST, retrieved: str | None = None,
          extra: dict | None = None) -> Path:
    """Write a raw pull and its manifest entry. `name` may contain a subfolder."""
    for url in urls:
        if KEY_PARAM in url:
            raise CacheError("refusing to record a URL that carries the API key parameter")
    path = raw_dir / f"{name}{SUFFIX}"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = (json.dumps(rows, sort_keys=True, separators=(",", ":")) + "\n").encode()
    _write_text(path, text)
    entries = read_manifest(manifest)
    entries[name] = {
        "file": f"{name}{SUFFIX}",
        "urls": urls,
        "retrieved": retrieved or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "rows": len(rows),
        "sha256": sha256_of(text),
    }
    if extra:
        entries[name].update(extra)
    _write_manifest(entries, manifest)
    return path


def verify(name: str, raw_dir: Path = RAW, manifest: Path = MANIFEST) -> list:
    """Load a cached pull, failing if its hash or row count differs from the manifest."""
    entries = read_manifest(manifest)
    if name not in entries:
        raise CacheError(f"{name}: no manifest entry")
    entry = entries[name]
    path = raw_dir / entry["file"]
    if not path.exists():
        raise CacheError(f"{name}: cached file is missing")
    text = _read_text(path, name)
    digest = sha256_of(text)
    if digest != entry["sha256"]:
        raise CacheError(f"{name}: sha256 {digest[:12]}… does not match the manifest")
    rows = json.loads(text)
    if len(rows) != entry["rows"]:
        raise CacheError(f"{name}: {len(rows)} rows, manifest says {entry['rows']}")
    return rows


def cached(name: str, fetch: Callable[[], tuple], refresh: bool = False) -> list:
    """Return the cached pull, fetching it if absent or on refresh.

    `fetch` returns (rows, urls) or (rows, urls, extra), where `extra` is a dict
    of further facts for the manifest entry (rows per page, for example).
    """
    path = RAW / f"{name}{SUFFIX}"
    if path.exists() and not refresh:
        return verify(name)
    print(f"pulling {name}", flush=True)
    result = fetch()
    rows, urls = result[0], result[1]
    extra = dict(result[2]) if len(result) > 2 else {}
    extra["retrieved_at_utc"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    store(name, rows, urls, extra=extra)
    return verify(name)


def entry(name: str) -> dict:
    return read_manifest()[name]
