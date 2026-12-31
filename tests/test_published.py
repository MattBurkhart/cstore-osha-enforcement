"""OSHA's published figures: the typed-in constants against OSHA's pages as cached."""
import pytest

from pipeline import cache, published
from pipeline.reconcile import (PUBLISHED, PUBLISHED_BY_CATEGORY, PUBLISHED_BY_CATEGORY_SOURCE,
                                PUBLISHED_ELSEWHERE, PUBLISHED_SOURCE)

SMALL = """<table>
<thead><tr><th><strong>OSHA Inspection Statistics</strong></th>
<th><strong>FY 2019</strong></th><th><strong>FY 2020<sup>*</sup></strong></th></tr></thead>
<tbody>
<tr><td>Total Inspections</td><td>36,163<sup>**</sup></td><td>21,710</td></tr>
<tr><th scope="row">~ Referrals*</th><td>6,718</td><td>4,810</td></tr>
<tr><th scope="row">~ Complaint Inspections</th><td>7,391</td><td>987</td></tr>
<tr><td colspan="3">*A footnote that spans the table. 1,234 is not a figure in it.</td></tr>
</tbody></table>"""


def _compare(totals=PUBLISHED, elsewhere=PUBLISHED_ELSEWHERE, by_category=PUBLISHED_BY_CATEGORY):
    return published.compare(totals, PUBLISHED_SOURCE, elsewhere, by_category, PUBLISHED_BY_CATEGORY_SOURCE)


def test_every_typed_in_figure_is_the_figure_on_the_cached_page():
    """The eight totals, the second FY2024 figure and the ten category figures, each read
    from the cached excerpt of the page it cites. No key and no network."""
    rows = _compare()
    cited = [r for r in rows if r["cited_for_it"]]
    assert len(cited) == len(PUBLISHED) + len(PUBLISHED_ELSEWHERE) + sum(map(len, PUBLISHED_BY_CATEGORY.values()))
    assert all(r["same"] and r["on_the_page"] == r["typed_in"] for r in rows)
    published.check(rows)


def test_the_test_reads_the_pages_and_not_the_constants():
    """The figures come out of the cached HTML: read here without the constants in sight."""
    tables = published.summary_tables()
    assert tables["published/2019-enforcement-summary"]["Total Inspections"] == {
        2014: 36163, 2015: 35820, 2016: 31948, 2017: 32408, 2018: 32023, 2019: 33393}
    assert tables["published/current-enforcement-summary"]["Total Inspections"][2025] == 30273
    assert tables["published/current-enforcement-summary"]["Complaints Inspection"][2025] == 6664
    assert published.commonstats() == {2024: 34696}


def test_every_page_that_repeats_a_year_gives_the_same_total():
    """pipeline/reconcile.py says each later page repeats the earlier years unchanged."""
    seen = {}
    for name, table in published.summary_tables().items():
        for fy, total in table["Total Inspections"].items():
            seen.setdefault(fy, set()).add(total)
    assert sorted(seen) == list(range(2014, 2026))
    assert all(len(totals) == 1 for totals in seen.values())
    repeats = [r for r in _compare() if not r["cited_for_it"]]
    assert repeats and all(r["same"] for r in repeats)


@pytest.mark.parametrize("change", ["a total", "the second figure", "a category"])
def test_control_a_mistyped_figure_is_caught(change):
    """Control that must fail: one typed-in figure off by one."""
    totals, elsewhere, by_category = dict(PUBLISHED), dict(PUBLISHED_ELSEWHERE), dict(PUBLISHED_BY_CATEGORY)
    if change == "a total":
        totals[2021] += 1
    elif change == "the second figure":
        elsewhere[2024] = (elsewhere[2024][0] - 1, elsewhere[2024][1])
    else:
        by_category[2023] = {**by_category[2023], "Referrals": by_category[2023]["Referrals"] + 1}
    with pytest.raises(published.PublishedError, match="typed-in figures differ"):
        published.check(_compare(totals, elsewhere, by_category))


def test_control_a_total_with_no_page_cited_is_refused():
    with pytest.raises(published.PublishedError, match="needs the page"):
        published.compare({**PUBLISHED, 2017: 32408}, PUBLISHED_SOURCE, {}, {}, {})


def test_each_excerpt_is_the_bytes_that_were_hashed_when_it_was_retrieved():
    entries = cache.read_manifest()
    assert set(published.PAGES) == {name for name in entries if name.startswith("published/")}
    for name, url in published.PAGES.items():
        entry = entries[name]
        data = published.excerpt(name).encode()
        assert cache.sha256_of(data) == entry["excerpt_sha256"]
        assert len(data) == entry["excerpt_end_byte"] - entry["excerpt_first_byte"]
        assert 0 < entry["excerpt_first_byte"] < entry["excerpt_end_byte"] <= entry["page_bytes"]
        assert entry["urls"] == [url] and url.startswith("https://www.osha.gov/")
        assert len(entry["page_sha256"]) == 64 and entry["retrieved_at_utc"].startswith(entry["retrieved"])
        assert "not the whole page" in entry["what"]


def test_control_an_altered_excerpt_is_refused(tmp_path):
    """Control that must fail: a copy that is not the bytes the browser hashed, at storing
    and at reading."""
    where = {"raw_dir": tmp_path, "manifest": tmp_path / "manifest.json"}
    name, good = "published/commonstats", "<p>FY 2024 total federal inspections: 34,696</p>"
    facts = dict(retrieved_at_utc="2026-11-22T00:00:00Z", page_bytes=1000, page_sha256="0" * 64,
                 first_byte=10, end_byte=10 + len(good), excerpt_sha256=cache.sha256_of(good.encode()))
    with pytest.raises(published.PublishedError, match="not the bytes that were hashed"):
        published.store_excerpt(name, good.replace("34,696", "34,697"), **facts, **where)
    published.store_excerpt(name, good, **facts, **where)
    assert published.commonstats(**where) == {2024: 34696}
    # Rewrite the cached copy with another figure and a consistent outer hash: the excerpt's own hash still catches it.
    entry = cache.read_manifest(where["manifest"])[name]
    cache.store(name, [{"url": published.PAGES[name], "excerpt": good.replace("34,696", "34,697")}],
                entry["urls"], extra={k: v for k, v in entry.items() if k not in ("file", "urls", "rows", "sha256")},
                **where)
    with pytest.raises(published.PublishedError, match="does not match its sha256"):
        published.commonstats(**where)


def test_reading_a_table_drops_footnote_marks_and_keeps_figures():
    table = published.read_table(SMALL)
    assert table == {"Total Inspections": {2019: 36163, 2020: 21710},
                     "Referrals": {2019: 6718, 2020: 4810},
                     "Complaints Inspection": {2019: 7391, 2020: 987}}


@pytest.mark.parametrize("old, new, message", [
    ("OSHA Inspection Statistics", "Some other table", "no table headed"),
    ("FY 2019", "2019", "not a fiscal year"),
    ("21,710", "about 21,710", "not a figure"),
    ("21,710", "21710.5", "not a figure"),
    ("Total Inspections", "All Inspections", "no 'Total Inspections' row"),
    ("~ Complaint Inspections", "~ Referrals", "appears twice"),
])
def test_control_a_table_whose_layout_changed_is_not_read(old, new, message):
    with pytest.raises(published.PublishedError, match=message):
        published.read_table(SMALL.replace(old, new))
