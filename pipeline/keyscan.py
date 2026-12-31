"""Scan the working tree for anything shaped like an API key.

The portal's keys are 43 characters from the URL-safe base64 alphabet, mixing
upper case, lower case and digits. The scan flags any free-standing token of
that shape, and any `X-API-KEY=<value>` that is not a placeholder. Runs of
ordinary base64 (embedded images in the old notebook) are not free-standing
and are skipped.
"""
from __future__ import annotations

import gzip
import re
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache"}
SKIP_FILES = {".env"}  # the one place the key is allowed to live; never in git

_EDGE = r"A-Za-z0-9_\-+/="
TOKEN = re.compile(rf"(?<![{_EDGE}])[A-Za-z0-9_\-]{{43}}(?![{_EDGE}])")
KEY_PARAM_VALUE = re.compile(r"X-API-KEY=([A-Za-z0-9_\-]{16,})")


def looks_like_key(token: str) -> bool:
    return (len(token) == 43 and any(c.isupper() for c in token)
            and any(c.islower() for c in token) and any(c.isdigit() for c in token))


def scan_text(text: str) -> list[str]:
    hits = [t for t in TOKEN.findall(text) if looks_like_key(t)]
    hits += KEY_PARAM_VALUE.findall(text)
    return hits


def read_for_scan(path: Path) -> str:
    """A file's content as text. Compressed cache files are scanned decompressed."""
    data = path.read_bytes()
    if path.suffix == ".gz":
        try:
            data = gzip.decompress(data)
        except (OSError, EOFError, ValueError):
            pass
    return data.decode("latin-1")


def scan_tree(root: Path) -> list[tuple[str, int]]:
    """(relative path, number of key-shaped strings) for every file with a hit."""
    found = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if not path.is_file() or path.name in SKIP_FILES or SKIP_DIRS & set(rel.parts):
            continue
        hits = scan_text(read_for_scan(path))
        if hits:
            found.append((str(rel), len(hits)))
    return found
