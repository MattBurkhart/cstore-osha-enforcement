"""Client for the Department of Labor Open Data Portal API.

What this module relies on, and where each fact comes from (see docs/sources.md):

- Base URL and path template: DOL API User Guide (last updated 08/05/2024).
- The key is a *query parameter* named X-API-KEY. Sent as a header it is
  rejected with 401 (tested 2026-11-21). Because the key travels in the URL,
  this module never returns, logs or stores a URL that contains it:
  `public_url` builds the keyless form for the manifest, and every error is
  re-raised with the key scrubbed.
- At most 10,000 records or 5 MB per request (User Guide); 10 requests per
  10 minutes and 2,048 characters of query string (portal FAQ, "Updated: July
  2025"); an empty result is HTTP 204.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode

import requests

BASE = "https://apiprod.dol.gov/v4"
KEY_PARAM = "X-API-KEY"
KEY_ENV = "DOL_API_KEY"
MAX_RECORDS = 10_000
MAX_BYTES = 5 * 1024 * 1024
# Portal FAQ: "The system allows 10 requests each 10 minutes."
RATE_REQUESTS = 10
RATE_WINDOW_S = 600
RATE_MARGIN_S = 5
# Portal FAQ: "Parameters are limited to 2048 characters following the question mark".
MAX_QUERY_CHARS = 2048

ROOT = Path(__file__).resolve().parents[1]
# Timestamps of recent requests, shared between script runs so that two
# stages run back to back still respect the portal's limit. Not in git.
RATE_LOG = ROOT / "data" / "raw" / ".api_request_log.json"


class DolApiError(RuntimeError):
    """An API failure, with the key removed from the message."""


def get_key() -> str:
    """The key comes from the environment only."""
    key = os.environ.get(KEY_ENV, "").strip()
    if not key:
        raise DolApiError(
            f"{KEY_ENV} is not set. Put it in a local .env file and run through "
            "`make`, or export it in your shell. It is never read from anywhere else."
        )
    return key


def scrub(text: str, key: str | None = None) -> str:
    """Remove the key from any text before it is shown or stored."""
    key = key if key is not None else os.environ.get(KEY_ENV, "").strip()
    if key:
        text = text.replace(key, "<key removed>")
    return text


def public_url(path: str, params: dict | None = None) -> str:
    """The request URL without the key, for the manifest and for docs."""
    params = {k: v for k, v in (params or {}).items() if k != KEY_PARAM}
    query = urlencode(params)
    return f"{BASE}/{path}" + (f"?{query}" if query else "")


def _wait_for_rate_limit() -> None:
    now = time.time()
    try:
        stamps = [t for t in json.loads(RATE_LOG.read_text()) if now - t < RATE_WINDOW_S]
    except (OSError, ValueError):
        stamps = []
    if len(stamps) >= RATE_REQUESTS:
        wait = RATE_WINDOW_S - (now - sorted(stamps)[-RATE_REQUESTS]) + RATE_MARGIN_S
        if wait > 0:
            print(f"  rate limit: waiting {wait:.0f}s (10 requests per 10 minutes)", flush=True)
            time.sleep(wait)
    stamps.append(time.time())
    RATE_LOG.parent.mkdir(parents=True, exist_ok=True)
    RATE_LOG.write_text(json.dumps(stamps))


def get(path: str, params: dict | None = None, needs_key: bool = True, retries: int = 4):
    """One GET. Returns parsed JSON, or None for HTTP 204 (no matching rows)."""
    send = dict(params or {})
    key = None
    if needs_key:
        key = get_key()
        send[KEY_PARAM] = key
    shown = public_url(path, params)
    if len(urlencode(send)) > MAX_QUERY_CHARS:
        raise DolApiError(f"query string is over {MAX_QUERY_CHARS} characters: {shown[:200]}…")
    for attempt in range(retries + 1):
        if needs_key:
            _wait_for_rate_limit()
        try:
            resp = requests.get(f"{BASE}/{path}", params=send, timeout=180)
        except requests.RequestException as exc:
            # requests puts the full URL, key included, into its messages.
            raise DolApiError(f"request failed for {shown}: {scrub(str(exc), key)}") from None
        if resp.status_code == 204:
            return None
        if resp.status_code == 429 and attempt < retries:
            print("  HTTP 429 from the portal: waiting 150s before retrying", flush=True)
            time.sleep(150)
            continue
        if resp.status_code != 200:
            body = scrub(resp.text[:300], key)
            raise DolApiError(f"HTTP {resp.status_code} for {shown}: {body}")
        if len(resp.content) >= MAX_BYTES:
            raise DolApiError(
                f"response for {shown} reached the 5 MB cap; ask for fewer fields or rows"
            )
        return resp.json()
    raise DolApiError(f"gave up after {retries + 1} attempts for {shown}")


def get_rows(agency: str, endpoint: str, fields: list[str], filter_object: dict | None = None,
             sort_by: str | None = None, sort: str = "asc", limit: int = MAX_RECORDS,
             offset: int = 0) -> tuple[list[dict], str]:
    """One page of records. Returns (rows, keyless URL)."""
    params: dict = {"limit": limit, "offset": offset, "fields": ",".join(fields)}
    if sort_by:
        params["sort"] = sort
        params["sort_by"] = sort_by
    if filter_object is not None:
        params["filter_object"] = json.dumps(filter_object, separators=(",", ":"))
    path = f"get/{agency}/{endpoint}/json"
    data = get(path, params)
    rows = [] if data is None else data["data"]
    return rows, public_url(path, params)


def get_all_rows(agency: str, endpoint: str, fields: list[str], filter_object: dict | None,
                 sort_by: str, page_size: int = MAX_RECORDS) -> tuple[list[dict], list[str]]:
    """Every record matching the filter, paged with limit and offset.

    Pages are sorted on `sort_by` so that the paging order is defined; pass a
    unique field (activity_nr for inspections).
    """
    rows: list[dict] = []
    urls: list[str] = []
    offset = 0
    while True:
        page, url = get_rows(agency, endpoint, fields, filter_object, sort_by, "asc",
                             page_size, offset)
        urls.append(url)
        rows.extend(page)
        print(f"  {endpoint}: offset {offset}, {len(page)} rows", flush=True)
        if len(page) < page_size:
            return rows, urls
        offset += page_size


def _after(conditions: list[dict], key: str, last: int) -> dict | None:
    """The filter for "matches every condition and `key` is past `last`".

    The first page carries no key condition: the portal answers HTTP 500 to a
    comparison with the value 0 (seen 2026-11-21).
    """
    parts = list(conditions)
    if last:
        parts.append({"field": key, "operator": "gt", "value": last})
    if not parts:
        return None
    return parts[0] if len(parts) == 1 else {"and": parts}


def get_all_rows_keyset(agency: str, endpoint: str, fields: list[str], conditions: list[dict],
                        key: str = "activity_nr", page_size: int = MAX_RECORDS,
                        ) -> tuple[list[dict], list[str], list[int]]:
    """Every record matching all `conditions`, paged on the key instead of an offset.

    The table is reloaded daily, so `offset` paging can shift between requests:
    a row inserted ahead of the current offset pushes a later row onto a page
    already read, or off the next one. Here each page instead asks for
    "`key` greater than the last one seen", sorted on `key`, so rows added or
    removed elsewhere cannot move the boundary.

    Every page's row count is checked against the limit:
    - a full page means there may be more, so the next page is requested;
    - a short page claims to be the last. That claim is tested with one more
      request for anything past it. If a row comes back, the short page was not
      the end (a size cap cut it, for example) and the pull stops with an error.

    Returns (rows, keyless URLs, rows per page). `key` must be unique and numeric.
    """
    if key not in fields:
        raise ValueError(f"the paging key {key} must be among the requested fields")
    rows: list[dict] = []
    urls: list[str] = []
    page_rows: list[int] = []
    last = 0
    while True:
        page, url = get_rows(agency, endpoint, fields, _after(conditions, key, last), key,
                             "asc", page_size)
        urls.append(url)
        page_rows.append(len(page))
        print(f"  {endpoint}: {key} > {last}: {len(page)} rows", flush=True)
        if len(page) > page_size:
            raise DolApiError(f"{len(page)} rows returned for a limit of {page_size}")
        keys = [row[key] for row in page]
        if (keys and keys[0] <= last) or any(b < a for a, b in zip(keys, keys[1:])):
            raise DolApiError(f"page is not in ascending {key} order after {last}")
        rows.extend(page)
        if not page:
            return rows, urls, page_rows
        last = keys[-1]
        if len(page) < page_size:
            beyond, url = get_rows(agency, endpoint, fields, _after(conditions, key, last),
                                   key, "asc", 1)
            urls.append(url)
            page_rows.append(len(beyond))
            if beyond:
                raise DolApiError(
                    f"short page before the end: {len(page)} rows for a limit of {page_size}, "
                    f"but more rows exist after {key} {last}")
            return rows, urls, page_rows
