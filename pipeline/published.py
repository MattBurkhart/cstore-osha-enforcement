"""OSHA's published totals, read from cached excerpts of OSHA's own pages.

The totals that stage 3 reconciles against (pipeline/reconcile.py) were typed
in from six pages on osha.gov. This module holds a cached copy of the part of
each page that carries them, so that a build check and a test can compare the
typed constants with what OSHA's server sent.

What is cached, and what is not. For each page the cache holds an excerpt: the
bytes of the page from the opening tag of its "OSHA Inspection Statistics"
table to that table's closing tag (for osha.gov/data/commonstats, the heading
"OSHA inspections" and the paragraph under it). The excerpt is exactly as
served, not retyped. The whole page is not cached. The manifest records, for
each page: its address, when it was retrieved, the size and sha256 of the
whole page as served, the first and end byte of the excerpt within it, and
the sha256 of the excerpt. Anyone holding the same page can check that the
excerpt is those bytes of it.

Why an excerpt. osha.gov answers a scripted request with HTTP 403, whatever
the client calls itself (curl and Python requests, tried 2026-11-22). The
pages were therefore opened in a browser, which fetched each page again,
hashed it, cut the excerpt and hashed that. The browser could not write a
file, so the excerpts (about 3,000 bytes each) were copied out of it and each
copy was checked against the hash the browser had computed. A whole page is
about 100,000 bytes, mostly navigation, and was not copied.

`make refresh` does not pull these again, for the same reason. To replace
one, save the new excerpt with `store_excerpt`.

Grade: Sourced.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from pipeline import cache

SITE = "https://www.osha.gov/"
# Cache name -> page. The first five are OSHA's enforcement summaries; the last
# gives a second official figure for FY2024.
PAGES = {
    "published/2019-enforcement-summary": SITE + "enforcement/2019-enforcement-summary",
    "published/2021-enforcement-summary": SITE + "enforcement/2021-enforcement-summary",
    "published/2023-enforcement-summary": SITE + "enforcement/2023-enforcement-summary",
    "published/2024-enforcement-summary": SITE + "enforcement/2024-enforcement-summary",
    "published/current-enforcement-summary": SITE + "enforcement/current-enforcement-summary",
    "published/commonstats": SITE + "data/commonstats",
}
COMMONSTATS = "published/commonstats"
SUMMARIES = [name for name in PAGES if name != COMMONSTATS]
HOW = ("fetched in a browser, which hashed the page and cut the excerpt; "
       "osha.gov answers scripted requests with HTTP 403")

TOTAL = "Total Inspections"
# The row of the page's table that holds each category used by the residual check.
CATEGORY_ROW = {
    "Programmed": "Total Programmed Inspections",
    "Fatality/Catastrophe": "Fatality/Catastrophe Inspections",
    "Complaints": "Complaints Inspection",
    "Referrals": "Referrals",
    "Other unprogrammed": "Other Unprogrammed Inspections",
}
# One page writes "Complaint Inspections" where the others write "Complaints Inspection".
SAME_ROW = {"Complaint Inspections": "Complaints Inspection"}


class PublishedError(RuntimeError):
    pass


def store_excerpt(name: str, excerpt: str, *, retrieved_at_utc: str, page_bytes: int,
                  page_sha256: str, first_byte: int, end_byte: int, excerpt_sha256: str,
                  **where) -> None:
    """Cache one excerpt. Refuses a copy that is not the bytes the browser hashed."""
    data = excerpt.encode("utf-8")
    if cache.sha256_of(data) != excerpt_sha256 or len(data) != end_byte - first_byte:
        raise PublishedError(f"{name}: the excerpt is not the bytes that were hashed when it was retrieved")
    cache.store(name, [{"url": PAGES[name], "excerpt": excerpt}], [PAGES[name]],
                retrieved=retrieved_at_utc[:10],
                extra={"retrieved_at_utc": retrieved_at_utc, "how": HOW,
                       "page_bytes": page_bytes, "page_sha256": page_sha256,
                       "excerpt_first_byte": first_byte, "excerpt_end_byte": end_byte,
                       "excerpt_sha256": excerpt_sha256,
                       "what": "an excerpt of the page as served, not the whole page"},
                **where)


def excerpt(name: str, **where) -> str:
    """The cached excerpt, checked against both hashes in the manifest."""
    rows = cache.verify(name, **where)
    entry = cache.read_manifest(where.get("manifest", cache.MANIFEST))[name]
    text = rows[0]["excerpt"]
    data = text.encode("utf-8")
    if cache.sha256_of(data) != entry["excerpt_sha256"]:
        raise PublishedError(f"{name}: the excerpt does not match its sha256 in the manifest")
    if len(data) != entry["excerpt_end_byte"] - entry["excerpt_first_byte"]:
        raise PublishedError(f"{name}: the excerpt is not the length the manifest gives")
    return text


class _Rows(HTMLParser):
    """Every table row as a list of cell texts."""

    def __init__(self):
        super().__init__()
        self.rows, self._row, self._cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


_YEAR = re.compile(r"FY (\d{4})\**")
_NUMBER = re.compile(r"(\d{1,3}(?:,\d{3})*)\**")


def read_table(html: str) -> dict[str, dict[int, int]]:
    """{row label: {fiscal year: figure}} from an "OSHA Inspection Statistics" table.

    Footnote marks (asterisks) and the leading "~ " of a sub-row are dropped
    from labels and figures. Anything else that is not a figure stops the read:
    a table whose layout has changed must not be read as if it had not.
    """
    parser = _Rows()
    parser.feed(html)
    rows = [row for row in parser.rows if row]
    if not rows or rows[0][0] != "OSHA Inspection Statistics":
        raise PublishedError("no table headed 'OSHA Inspection Statistics' in the excerpt")
    years = []
    for cell in rows[0][1:]:
        match = _YEAR.fullmatch(cell)
        if not match:
            raise PublishedError(f"column heading {cell!r} is not a fiscal year")
        years.append(int(match.group(1)))
    table = {}
    for row in rows[1:]:
        if len(row) != len(years) + 1:
            continue        # a footnote spanning the table
        label = row[0].removeprefix("~ ").rstrip("*")
        label = SAME_ROW.get(label, label)
        figures = {}
        for year, cell in zip(years, row[1:]):
            match = _NUMBER.fullmatch(cell)
            if not match:
                raise PublishedError(f"{label}, FY{year}: {cell!r} is not a figure")
            figures[year] = int(match.group(1).replace(",", ""))
        if label in table:
            raise PublishedError(f"the row {label!r} appears twice")
        table[label] = figures
    if TOTAL not in table:
        raise PublishedError(f"no '{TOTAL}' row in the table")
    return table


def summary_tables(**where) -> dict[str, dict[str, dict[int, int]]]:
    """{cache name: the table on that enforcement summary page}."""
    return {name: read_table(excerpt(name, **where)) for name in SUMMARIES}


_SENTENCE = re.compile(r"FY (\d{4}) total federal inspections: ([\d,]+)<")


def commonstats(**where) -> dict[int, int]:
    """{fiscal year: total federal inspections} from the Commonly Used Statistics page."""
    found = _SENTENCE.findall(excerpt(COMMONSTATS, **where))
    if not found:
        raise PublishedError("no 'total federal inspections' sentence in the commonstats excerpt")
    return {int(year): int(figure.replace(",", "")) for year, figure in found}


def compare(totals: dict, source: dict, elsewhere: dict, by_category: dict, category_source: dict,
            tables: dict | None = None, second: dict | None = None) -> list[dict]:
    """One row for every typed-in figure, beside the figure on the page it cites.

    `totals` is {fiscal year: figure} and `source` {fiscal year: cache name};
    `elsewhere` is {fiscal year: (figure, where)}; `by_category` is
    {fiscal year: {category: figure}} and `category_source` {fiscal year: cache name}.
    Every other summary page that shows a total for the same year is listed too,
    so a page that disagrees with the one cited is seen.
    """
    tables = summary_tables() if tables is None else tables
    second = commonstats() if second is None else second
    rows = []

    def row(fy, what, typed, name, on_page, cited=True):
        rows.append({"fiscal_year": fy, "figure": what, "typed_in": typed,
                     "page": PAGES[name].removeprefix("https://www."), "cited_for_it": cited,
                     "on_the_page": on_page, "same": on_page == typed})

    if set(source) != set(totals):
        raise PublishedError("every published total needs the page it was read from, and no more")
    for fy, typed in sorted(totals.items()):
        row(fy, TOTAL, typed, source[fy], tables[source[fy]][TOTAL].get(fy))
        for name in SUMMARIES:
            if name != source[fy] and fy in tables[name][TOTAL]:
                row(fy, TOTAL, typed, name, tables[name][TOTAL][fy], cited=False)
    for fy, (typed, _) in sorted(elsewhere.items()):
        row(fy, "total federal inspections", typed, COMMONSTATS, second.get(fy))
    for fy, categories in sorted(by_category.items()):
        for category, typed in categories.items():
            name = category_source[fy]
            row(fy, category, typed, name, tables[name].get(CATEGORY_ROW[category], {}).get(fy))
    return rows


def check(rows: list[dict]) -> None:
    """Stop if any typed-in figure differs from a cached page, or is not on the page cited."""
    wrong = [r for r in rows if not r["same"]]
    if wrong:
        listed = "; ".join(f"FY{r['fiscal_year']} {r['figure']}: typed {r['typed_in']}, "
                           f"{r['page']} has {r['on_the_page']}" for r in wrong)
        raise PublishedError(f"typed-in figures differ from OSHA's pages as cached: {listed}")
