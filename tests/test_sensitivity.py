"""Stage 6 sensitivity: the fourteen checks, what each one counts, and the reading rule."""
import importlib.util

import pandas as pd
import pytest

from pipeline import name_groups, series, stats
from pipeline.dol_api import ROOT
from pipeline.jurisdiction import FEDERAL, STATE_PLAN

DERIVED = ROOT / "data" / "derived"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def sens():
    return load_script("stage6_sensitivity")


@pytest.fixture(scope="module")
def base(sens):
    return sens.base_rows()


def test_the_table_has_every_check_for_both_programs_and_both_comparisons():
    table = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    assert list(table["check"].unique()) == ["0", "1", "2", "3", "4a", "4b", "4c", "4d", "5a", "5b",
                                             "6a", "6b", "6c", "6d"]
    assert len(table) == 14 * 2 * 2
    assert not table.duplicated(["check", "program", "comparison"]).any()
    assert set(table["program"]) == {FEDERAL, STATE_PLAN}


def test_the_table_on_disk_is_what_the_script_computes(sens, base):
    table = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    pd.testing.assert_frame_equal(sens.run(base).reset_index(drop=True), table, check_dtype=False)


def test_the_published_row_is_the_stage_6_result():
    table = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    published = pd.read_csv(DERIVED / "stage6_citation_share_differences.csv")
    first = published[published["from_period_is"] == "first period"].set_index(["program", "to_period"])
    mine = table[table["check"] == "0"].set_index(["program", "recent_block"])
    assert len(mine) == len(first) == 4
    for key, row in mine.iterrows():
        theirs = first.loc[key]
        assert (row["inspections_first"], row["with_a_citation_first"], row["inspections_recent"],
                row["with_a_citation_recent"]) == (theirs["inspections_from"], theirs["with_a_citation_from"],
                                                   theirs["inspections_to"], theirs["with_a_citation_to"])
        assert (row["difference_points"], row["interval_low_points"], row["interval_high_points"]) == (
            theirs["difference_points"], theirs["interval_low_points"], theirs["interval_high_points"])


def test_control_a_published_row_that_is_not_the_stage_6_result_is_refused(sens):
    """Control that must fail: move one number in the first row."""
    table = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    published = pd.read_csv(DERIVED / "stage6_citation_share_differences.csv")
    sens.check_published_row(table, published)          # the real table passes
    moved = table.copy()
    moved.loc[moved.index[0], "difference_points"] += 0.1
    with pytest.raises(ValueError, match="not the stage 6 result"):
        sens.check_published_row(moved, published)


def test_each_check_counts_what_its_name_says(sens, base):
    took = base[base["took_place"]]
    by_id = {check: (label, length, records) for check, label, length, records in sens.checks(base)}
    assert len(by_id["0"][2]) == len(took) and by_id["0"][2]["took_place"].all()
    assert not by_id["1"][2]["fiscal_year"].isin([2020, 2021]).any()
    assert len(by_id["1"][2]) == len(took) - int(took["fiscal_year"].isin([2020, 2021]).sum())
    assert "PR" not in set(by_id["2"][2]["site_state"])
    assert len(by_id["2"][2]) == len(took) - int((took["site_state"] == "PR").sum())
    assert len(by_id["3"][2]) == len(base) > len(took)           # No Inspection records are back in
    assert [by_id[c][1] for c in ("4a", "4b", "4c", "4d")] == [2, 3, 5, 6]
    assert all(len(by_id[c][2]) == len(took) for c in ("4a", "4b", "4c", "4d"))
    assert set(by_id["5a"][2]["naics_code"]) == {"445120"} and set(by_id["5b"][2]["naics_code"]) == {"447110"}
    assert len(by_id["5a"][2]) + len(by_id["5b"][2]) == len(took)
    for check, group in zip(("6a", "6b", "6c"), name_groups.LABELS):
        assert group not in set(by_id[check][2]["name_group"])
        assert len(by_id[check][2]) == len(took) - int((took["name_group"] == group).sum())
    assert set(by_id["6d"][2]["name_group"]) == {""}
    # Every check but the block lengths keeps the published four-year blocks.
    assert all(by_id[c][1] == 4 for c in by_id if not c.startswith("4"))


def test_the_blocks_compared_for_each_length(sens):
    assert series.last_full_fy() == 2026
    expected = {2: ("FY2004-FY2005", "FY2024-FY2025", "FY2026-FY2026"),
                3: ("FY2004-FY2006", "FY2022-FY2024", "FY2025-FY2026"),
                4: ("FY2004-FY2007", "FY2020-FY2023", "FY2024-FY2026"),
                5: ("FY2004-FY2008", "FY2019-FY2023", "FY2024-FY2026"),
                6: ("FY2004-FY2009", "FY2016-FY2021", "FY2022-FY2026")}
    table = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    for length, (first, before, last) in expected.items():
        part = table[table["block_years"] == length]
        assert set(part["first_block"]) == {first}
        assert set(part.loc[part["comparison"] == sens.BEFORE_LAST, "recent_block"]) == {before}
        assert set(part.loc[part["comparison"] == sens.LAST, "recent_block"]) == {last}


def _records(cells):
    """One row per inspection from (program, fiscal year, inspections, with a citation)."""
    frames = [pd.DataFrame({"program": program, "fiscal_year": fy,
                            "cited": [True] * k + [False] * (n - k)}) for program, fy, n, k in cells]
    return pd.concat(frames, ignore_index=True)


def test_the_comparison_on_a_case_worked_by_hand(sens):
    """9 of 10 against 3 of 10 is under the threshold. Doubled, it is 18 of 20 and 6 of 20,
    and the difference is Newcombe's interval on those counts."""
    cells = [(p, 2004, 20, 6) for p in (FEDERAL, STATE_PLAN)] + [(p, 2020, 20, 18) for p in (FEDERAL, STATE_PLAN)]
    cells += [(p, 2024, 20, 6) for p in (FEDERAL, STATE_PLAN)]
    rows = pd.DataFrame(sens.compare(_records(cells), 4)).set_index(["program", "comparison"])
    d, low, high = stats.newcombe_difference(18, 20, 6, 20)
    row = rows.loc[(FEDERAL, sens.BEFORE_LAST)]
    assert (row["difference_points"], row["interval_low_points"], row["interval_high_points"]) == (
        round(100 * d, 1), round(100 * low, 1), round(100 * high, 1))
    assert row["difference_points"] == 60.0 and not row["fall_holds"]      # a rise is not a fall
    assert rows.loc[(FEDERAL, sens.LAST), "difference_points"] == 0.0
    assert not rows.loc[(FEDERAL, sens.LAST), "fall_holds"]


def test_a_fall_holds_only_if_the_whole_interval_is_below_zero():
    """The rule is applied to the unrounded limit, so a limit printed as -0.0 still holds."""
    table = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    drawn = table[table["difference_drawn"]]
    assert drawn.loc[drawn["interval_high_points"] < 0, "fall_holds"].all()
    assert not drawn.loc[drawn["interval_high_points"] > 0, "fall_holds"].any()
    assert not table.loc[~table["difference_drawn"], "fall_holds"].any()


def test_control_a_block_under_the_threshold_has_no_difference(sens):
    cells = [(p, 2004, 19, 12) for p in (FEDERAL, STATE_PLAN)] + [(p, 2020, 100, 50) for p in (FEDERAL, STATE_PLAN)]
    cells += [(p, 2024, 100, 10) for p in (FEDERAL, STATE_PLAN)]
    rows = pd.DataFrame(sens.compare(_records(cells), 4))
    assert not rows["difference_drawn"].any() and not rows["fall_holds"].any()
    assert "difference_points" not in rows or rows["difference_points"].isna().all()
    assert (rows["inspections_first"] == 19).all()


def test_the_summary_counts_the_table():
    table = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    summary = pd.read_csv(DERIVED / "stage6_sensitivity_summary.csv")
    for _, row in summary.iterrows():
        part = table[(table["program"] == row["program"]) & (table["comparison"] == row["comparison"])]
        assert row["checks_run"] == 14 == len(part)
        assert row["checks_where_the_fall_holds"] == int(part["fall_holds"].sum())
        assert row["fall_holds_in_every_check"] == bool(part["fall_holds"].all())
        fails = "" if pd.isna(row["checks_where_it_does_not_hold"]) else row["checks_where_it_does_not_hold"]
        assert fails.split() == list(part.loc[~part["fall_holds"], "check"])


def test_the_groups_of_names_are_read_from_a_table_that_holds_no_name(base):
    """An inspection's number and its group, and nothing else. A record that is not in it is in no group."""
    groups = pd.read_csv(name_groups.TABLE)
    assert list(groups.columns) == ["activity_nr", "name_group"]
    assert groups["activity_nr"].dtype == "int64" and set(groups["name_group"]) == set(name_groups.LABELS)
    outside = base[~base["activity_nr"].isin(set(groups["activity_nr"]))]
    assert len(outside) and (outside["name_group"] == "").all()


@pytest.mark.parametrize("rows, reason", [
    ([(1, "truck_stops"), (1, "dollar_and_pharmacy")], "twice"),
    ([(1, "truck_stops"), (2, "a_store_name")], "no label"),
])
def test_control_a_wrong_table_of_groups_is_refused(rows, reason, tmp_path, monkeypatch):
    path = tmp_path / "groups.csv"
    pd.DataFrame(rows, columns=["activity_nr", "name_group"]).to_csv(path, index=False)
    monkeypatch.setattr(name_groups, "TABLE", path)
    with pytest.raises(ValueError, match=reason):
        name_groups.load()


def test_the_share_of_no_inspection_records_is_counted_from_every_record(base):
    table = pd.read_csv(DERIVED / "stage6_no_inspection_share.csv")
    assert table["records"].sum() == len(base)
    assert table["no_inspection_records"].sum() == int((~base["took_place"]).sum())
    assert ((100 * table["no_inspection_records"] / table["records"]).round(1) == table["no_inspection_pct"]).all()


# --- The same fourteen checks on the second measure -------------------------------------

def _graver():
    return pd.read_csv(DERIVED / "stage6_graver_sensitivity.csv", dtype={"check": str})


def test_the_second_measure_has_the_same_fourteen_checks(sens, base):
    table = _graver()
    first = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    assert len(table) == 14 * 2 * 2
    keys = ["check", "check_label", "block_years", "program", "comparison", "first_block", "recent_block"]
    pd.testing.assert_frame_equal(table[keys], first[keys])
    pd.testing.assert_frame_equal(sens.run(base, sens.GRAVER).reset_index(drop=True), table, check_dtype=False)


def test_the_second_measure_counts_the_same_records_and_a_narrower_flag():
    """Each check picks the same inspections for either measure. Only what is counted
    among them differs, and an inspection with a serious, willful or repeat citation
    is an inspection with a citation."""
    table, first = _graver(), pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    for column in ("inspections_first", "inspections_recent", "records_counted", "difference_drawn"):
        assert (table[column] == first[column]).all()
    count = "with_a_serious_willful_or_repeat_citation"
    assert f"{count}_first" in table and "with_a_citation_first" not in table
    for when in ("first", "recent"):
        assert (table[f"{count}_{when}"] <= first[f"with_a_citation_{when}"]).all()
        assert (table[f"{count}_{when}"] < first[f"with_a_citation_{when}"]).any()


def test_the_second_measures_published_row_is_the_stage_6_result(sens):
    table = _graver()
    published = pd.read_csv(DERIVED / "stage6_graver_share_differences.csv")
    first = published[published["from_period_is"] == "first period"].set_index(["program", "to_period"])
    mine = table[table["check"] == "0"].set_index(["program", "recent_block"])
    count = "with_a_serious_willful_or_repeat_citation"
    assert len(mine) == len(first) == 4
    for key, row in mine.iterrows():
        theirs = first.loc[key]
        assert (row["inspections_first"], row[f"{count}_first"], row["inspections_recent"],
                row[f"{count}_recent"]) == (theirs["inspections_from"], theirs[f"{count}_from"],
                                            theirs["inspections_to"], theirs[f"{count}_to"])
        assert (row["difference_points"], row["interval_low_points"], row["interval_high_points"]) == (
            theirs["difference_points"], theirs["interval_low_points"], theirs["interval_high_points"])
    sens.check_published_row(table, published)
    moved = table.copy()
    moved.loc[moved.index[0], "interval_high_points"] += 0.1
    with pytest.raises(ValueError, match="not the stage 6 result"):
        sens.check_published_row(moved, published)


def test_the_second_measure_on_a_case_worked_by_hand(sens):
    """60 of 100 cited and 40 of 100 with a graver citation in the first block; 30 of 100
    and 30 of 100 in the block before the last. The first measure falls 30 points, the
    second 10, on the same records."""
    cells = []
    for program in (FEDERAL, STATE_PLAN):
        cells += [(program, 2004, 100, 60), (program, 2020, 100, 30), (program, 2024, 100, 30)]
    records = _records(cells)
    graver = []
    for (_, _, n, _), k in zip(cells, [40, 30, 30] * 2):
        graver += [True] * k + [False] * (n - k)
    records[sens.GRAVER] = graver
    first = pd.DataFrame(sens.compare(records, 4))
    second = pd.DataFrame(sens.compare(records, 4, sens.GRAVER))
    assert set(first["difference_points"]) == {-30.0} and set(second["difference_points"]) == {-10.0}
    assert first["fall_holds"].all() and not second["fall_holds"].any()


def test_the_second_measures_summary_counts_its_table():
    table = _graver()
    summary = pd.read_csv(DERIVED / "stage6_graver_sensitivity_summary.csv")
    assert len(summary) == 4
    for _, row in summary.iterrows():
        part = table[(table["program"] == row["program"]) & (table["comparison"] == row["comparison"])]
        assert row["checks_run"] == 14 == len(part)
        assert row["checks_where_the_fall_holds"] == int(part["fall_holds"].sum())
        fails = "" if pd.isna(row["checks_where_it_does_not_hold"]) else row["checks_where_it_does_not_hold"]
        assert fails.split() == list(part.loc[~part["fall_holds"], "check"])
