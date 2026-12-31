"""Stage 1 check: a planted supermarket row is rejected, and the scope is exactly four codes."""
import pandas as pd

from pipeline import pulls
from pipeline.dol_api import ROOT
from pipeline.scope import CODE_TABLE, OLD_FILTER_CODE, filter_scope, in_scope, normalise_code

# The scope, written out here a second time on purpose. A code added to or taken from
# pipeline/scope.py makes these tests fail until this list is changed as well.
THE_SCOPE = {"445120", "447110", "445131", "457110"}
# Other codes in the 445, 447 and 457 families of the 2017 and 2022 editions (not a full list).
NEIGHBOURS = ["445110", "445210", "445220", "445230", "445291", "445292", "445299", "445310",
              "447190", "445132", "445240", "445250", "445320", "457120", "457210"]


def test_control_the_scope_is_exactly_the_four_convenience_store_codes():
    """Control that must fail: add a code (say liquor stores, 445310) and this fails."""
    assert set(CODE_TABLE) == THE_SCOPE
    for code in NEIGHBOURS:
        assert not in_scope(code), code
    assert len(filter_scope(pd.DataFrame({"naics_code": NEIGHBOURS}))) == 0


def test_the_pull_asks_for_exactly_the_scope_and_holds_nothing_else():
    asked = [c for c in pulls.cstore_conditions() if c["field"] == "naics_code"]
    assert len(asked) == 1 and asked[0]["operator"] == "in" and set(asked[0]["value"]) == THE_SCOPE
    _, _, every = pulls.load_cstore()
    assert set(every["naics_code"]) <= THE_SCOPE
    # The 2022 codes are in scope and have no rows: OSHA's table never adopted that edition.
    assert set(every["naics_code"]) == {"445120", "447110"}


def test_control_planted_supermarket_row_is_rejected():
    """Control that must fail: a wrong-code row planted among real codes."""
    rows = pd.DataFrame([
        {"estab_name": "CORNER CONVENIENCE", "naics_code": "445120"},
        {"estab_name": "PLANTED SUPERMARKET", "naics_code": "445110"},
        {"estab_name": "GAS AND GO", "naics_code": "447110"},
    ])
    kept = filter_scope(rows)
    assert list(kept["estab_name"]) == ["CORNER CONVENIENCE", "GAS AND GO"]


def test_the_old_filters_code_is_not_a_convenience_store_code():
    assert OLD_FILTER_CODE == "445110" and OLD_FILTER_CODE not in CODE_TABLE


def test_both_editions_are_in_scope():
    assert all(in_scope(code) for code in ["445120", "447110", "445131", "457110"])


def test_neighbouring_codes_are_out_of_scope():
    # other gasoline stations, vending machine operators, no code recorded, blank
    for code in ["447190", "457120", "445132", "000000", "", None, float("nan")]:
        assert not in_scope(code)


def test_codes_are_compared_as_text_whatever_their_type():
    assert normalise_code(445120.0) == "445120" and in_scope(445120) and not in_scope(445110.0)


def test_the_whole_old_file_is_out_of_scope():
    """The old analysis's own data, as one row: all 5,807 rows are supermarkets, none a convenience store."""
    first = pd.read_csv(ROOT / "data" / "derived" / "stage1_first_version_file.csv")
    assert list(first.columns) == ["industry_code", "rows", "first_date", "last_date"] and len(first) == 1
    assert first["rows"].item() == 5807
    assert normalise_code(first["industry_code"].item()) == OLD_FILTER_CODE
    assert len(filter_scope(first.rename(columns={"industry_code": "naics_code"}))) == 0


# --- what the corrected filter finds over the old file's dates -----------------------------

def test_the_no_inspection_records_on_the_stage_1_chart_are_counted():
    derived = ROOT / "data" / "derived"
    chart = pd.read_csv(derived / "stage1_chart_records.csv").set_index("item")["value"]
    seen = pd.read_csv(derived / "stage2_stage1_chart_records.csv").set_index("item")["records"]
    assert seen["records_on_the_corrected_side_of_the_stage_1_chart"] == int(chart["records_in_scope_in_those_dates"])
    assert seen.iloc[1:].sum() == seen.iloc[0]
    assert seen["of_which_marked_no_inspection"] > 0
