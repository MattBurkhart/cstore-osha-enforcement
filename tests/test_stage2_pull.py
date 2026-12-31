"""Stage 2: paging that cannot shift, short pages caught, duplicates removed."""
import json
from urllib.parse import urlencode

import pandas as pd
import pytest

from pipeline import dol_api, pulls


class FakeTable:
    """Stands in for the portal: answers 'key greater than N' requests from a list."""

    def __init__(self, keys, truncate_first_page_to=None):
        self.keys = sorted(keys)
        self.truncate = truncate_first_page_to
        self.calls = 0

    def get_rows(self, agency, endpoint, fields, flt, sort_by, sort, limit, offset=0):
        self.calls += 1
        conditions = [] if flt is None else flt.get("and", [flt])
        last = max([c["value"] for c in conditions if c.get("field") == "activity_nr"] + [0])
        page = [{"activity_nr": k} for k in self.keys if k > last][:limit]
        if self.truncate and self.calls == 1:
            page = page[:self.truncate]
        return page, f"https://example.invalid/page{self.calls}"


def _pull(monkeypatch, table, page_size):
    monkeypatch.setattr(dol_api, "get_rows", table.get_rows)
    return dol_api.get_all_rows_keyset("OSHA", "inspection", ["activity_nr"], [], page_size=page_size)


def test_paging_reads_every_row_once(monkeypatch):
    rows, urls, pages = _pull(monkeypatch, FakeTable(range(1, 26)), page_size=10)
    assert [r["activity_nr"] for r in rows] == list(range(1, 26))
    # two full pages, one short page, then one request past the end that finds nothing
    assert pages == [10, 10, 5, 0] and len(urls) == 4


def test_an_exact_multiple_ends_on_an_empty_page(monkeypatch):
    rows, _, pages = _pull(monkeypatch, FakeTable(range(1, 21)), page_size=10)
    assert len(rows) == 20 and pages == [10, 10, 0]


def test_control_a_short_page_before_the_end_is_caught(monkeypatch):
    """Control that must fail: the first page comes back short although more rows exist."""
    table = FakeTable(range(1, 26), truncate_first_page_to=7)
    with pytest.raises(dol_api.DolApiError, match="short page before the end"):
        _pull(monkeypatch, table, page_size=10)


def test_a_page_out_of_order_stops_the_pull(monkeypatch):
    def backwards(*args, **kwargs):
        return [{"activity_nr": 5}, {"activity_nr": 3}], "https://example.invalid/x"

    monkeypatch.setattr(dol_api, "get_rows", backwards)
    with pytest.raises(dol_api.DolApiError, match="ascending"):
        dol_api.get_all_rows_keyset("OSHA", "inspection", ["activity_nr"], [], page_size=10)


def test_duplicates_are_removed_by_activity_nr():
    frame = pd.DataFrame({"activity_nr": [1, 2, 2, 3], "x": ["a", "b", "b2", "c"]})
    kept, removed = pulls.dedupe(frame)
    assert list(kept["activity_nr"]) == [1, 2, 3] and removed == 1 and list(kept["x"]) == ["a", "b", "c"]


def test_fiscal_year_windows_and_date_conditions():
    assert pulls.fy_window(2024) == ("2023-10-01", "2024-09-30")
    after, before = pulls.date_conditions(*pulls.fy_window(2024))
    assert (after["operator"], after["value"]) == ("gt", "2023-09-30")
    assert (before["operator"], before["value"]) == ("lt", "2024-10-01")


def test_the_federal_office_filter_never_asks_for_a_third_digit_of_five():
    patterns = [c["value"] for c in pulls.federal_office_condition()["or"]]
    assert len(patterns) == 10 and "__5%" not in patterns and "______" in patterns


def _query_length(endpoint, fields, flt):
    params = {"limit": 10000, "offset": 0, "fields": ",".join(fields), "sort": "asc",
              "sort_by": "activity_nr", "filter_object": json.dumps(flt, separators=(",", ":")),
              "X-API-KEY": "k" * 43}
    return len(urlencode(params))


def test_every_request_fits_the_portals_query_string_limit():
    federal = {"and": pulls.date_conditions(*pulls.fy_window(2024))
               + [pulls.federal_office_condition(),
                  {"field": "activity_nr", "operator": "gt", "value": 999_999_999}]}
    assert _query_length("inspection", pulls.FEDERAL_FIELDS, federal) <= dol_api.MAX_QUERY_CHARS
    ids = [999_999_999] * pulls.VIOLATION_IDS_PER_REQUEST
    lookup = {"field": "activity_nr", "operator": "in", "value": ids}
    assert _query_length("violation", pulls.VIOLATION_FIELDS, lookup) <= dol_api.MAX_QUERY_CHARS


def test_an_over_long_query_is_refused_before_it_is_sent(monkeypatch):
    monkeypatch.setenv("DOL_API_KEY", "k" * 43)
    with pytest.raises(dol_api.DolApiError, match="2048"):
        dol_api.get("get/OSHA/violation/json", {"filter_object": "x" * 3000})


def test_violation_parts_cover_every_inspection_once():
    parts = pulls.violation_parts(range(1, 301))
    assert [len(p) for p in parts] == [120, 120, 60]
    assert sorted(i for p in parts for i in p) == list(range(1, 301))
