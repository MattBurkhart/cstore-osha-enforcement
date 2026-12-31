"""Stages 4 to 6: denominators, the two separate series, and the citations link."""
import importlib.util

import pandas as pd
import pytest

from pipeline import analysis, bls, series, standards, stats
from pipeline.dol_api import ROOT
from pipeline.jurisdiction import (FEDERAL, STATE_PLAN, STATE_PLANS_ALL_SECTORS,
                                   STATE_PLANS_PUBLIC_ONLY, private_sector_program)


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- rules -----------------------------------------------------------------------------

def test_public_sector_only_plans_count_as_federal_for_private_employers():
    for state in STATE_PLANS_PUBLIC_ONLY:
        assert private_sector_program(state) == FEDERAL
    for state in STATE_PLANS_ALL_SECTORS:
        assert private_sector_program(state) == STATE_PLAN
    assert private_sector_program("TX") == FEDERAL


def test_the_threshold_is_twenty_and_the_interval_is_wilson():
    assert stats.MIN_CELL == 20 and not stats.drawable(19) and stats.drawable(20)
    low, high = stats.wilson(10, 20)
    assert round(low, 3) == 0.299 and round(high, 3) == 0.701   # textbook value for 10 of 20
    assert stats.wilson(0, 20)[0] == 0.0 and stats.wilson(20, 20)[1] == 1.0
    assert not stats.meets_nchs_proportion_standard(15, 29)
    assert stats.meets_nchs_proportion_standard(300, 500)


def test_the_clopper_pearson_interval_meets_its_definition():
    """At the lower limit, seeing k or more has probability 0.025; at the upper limit,
    seeing k or fewer has. The tails are summed here with math.comb, separately from the
    function. Where there is a closed form it is used: 0 of n gives 0 to 1 - 0.025^(1/n)."""
    import math

    def tail(n, p, counts):
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in counts)

    for k, n in [(10, 20), (3, 10), (18, 26), (82, 200), (316, 492)]:
        low, high = stats.clopper_pearson(k, n)
        assert abs(tail(n, low, range(k, n + 1)) - 0.025) < 1e-9
        assert abs(tail(n, high, range(0, k + 1)) - 0.025) < 1e-9
        # It is the wider of the two intervals: here it contains the Wilson interval.
        w_low, w_high = stats.wilson(k, n)
        assert low < w_low and w_high < high
    assert [round(x, 4) for x in stats.clopper_pearson(10, 20)] == [0.2720, 0.7280]
    low, high = stats.clopper_pearson(0, 10)
    assert low == 0.0 and round(high, 9) == round(1 - 0.025 ** 0.1, 9)
    low, high = stats.clopper_pearson(10, 10)
    assert high == 1.0 and round(low, 9) == round(0.025 ** 0.1, 9)


def test_the_stricter_standard_uses_its_own_interval():
    """Each rule of the NCHS standard, one case each."""
    assert stats.nchs_proportion_verdict(15, 29) == "denominator under 30"
    assert stats.nchs_proportion_verdict(20, 42) == "interval 0.30 wide or wider"      # width 0.318
    assert stats.nchs_proportion_verdict(2, 60) == "interval more than 130% of the share"
    assert stats.nchs_proportion_verdict(300, 500) == "passes"
    assert stats.nchs_proportion_verdict(1, 2000) == "passes"                          # narrower than 0.05
    # 23 of 57 passed the old test, which used the narrower Wilson interval (width 0.247 < 0.30
    # either way); 19 of 42 is a case the two intervals judge differently.
    low, high = stats.wilson(19, 42)
    assert high - low < 0.30 and not stats.meets_nchs_proportion_standard(19, 42)
    yearly = pd.read_csv(ROOT / "data" / "derived" / "stage6_citation_share_by_year.csv")
    seen = yearly.dropna(subset=["inspections"])
    for _, row in seen.iterrows():
        assert row["passes_nchs_proportion_standard"] == stats.meets_nchs_proportion_standard(
            int(row["with_a_citation"]), int(row["inspections"]))


def test_the_cut_off_dates_come_from_the_pull_date():
    assert series.as_of() == pd.Timestamp("2026-11-22")
    assert series.last_full_fy() == 2026 == series.provisional_fy()
    assert series.CITATION_DAYS == 210
    assert series.citation_cutoff() == pd.Timestamp("2026-04-26")


def test_reading_a_cited_standard():
    assert standards.section("19101200 E01") == "1910.1200"
    assert standards.section("19100037 A03") == "1910.37"
    assert standards.section("19040039 A02") == "1904.39"
    assert standards.section("5A0001") == standards.GENERAL_DUTY
    for own in ("296-800-14005", "OAR 437-001-0765(1)", "3203(A)", "80014005", None):
        assert standards.section(own) is None


# --- stage 4 ---------------------------------------------------------------------------

def test_bls_files_exist_for_one_code_edition_per_year():
    _, files = analysis.denominators()
    found = files[files["file_found"]].groupby("year")["industry_code"].apply(set)
    assert set(found.index) == set(range(2014, 2026))
    for year, codes in found.items():
        assert codes == set(bls.CODES_2017 if year <= 2021 else bls.CODES_2022)


def test_every_state_year_has_a_denominator_or_is_listed_as_missing():
    stage4 = load_script("stage4_rates")
    inspections = analysis.inspections()
    den, files = analysis.denominators()
    grid, missing = stage4.state_year_grid(inspections, den, files)
    assert not grid.duplicated(["state", "fiscal_year"]).any()
    has = grid["no_denominator_because"] == ""
    assert grid.loc[has, "establishments"].notna().all()
    assert has.sum() + len(missing) == len(grid)
    # every inspection of a private employer sits in exactly one state-year of the grid
    assert grid["inspections"].sum() == int(inspections["private_employer"].sum())


def test_control_a_state_year_with_no_denominator_is_listed(monkeypatch):
    """Control that must fail: take one state-year's denominator away and it
    must appear in the missing list rather than vanish from the rate."""
    stage4 = load_script("stage4_rates")
    inspections = analysis.inspections()
    den, files = analysis.denominators()
    removed = den[~((den["state"] == "OR") & (den["fiscal_year"] == 2019))]
    _, missing = stage4.state_year_grid(inspections, removed, files)
    row = missing[(missing["state"] == "OR") & (missing["fiscal_year"] == 2019)]
    assert len(row) == 1 and row["inspections"].iloc[0] > 0


def test_no_rate_is_written_for_a_state_under_the_threshold():
    table = pd.read_csv(ROOT / "data" / "derived" / "stage4_rates_by_state.csv")
    small = table[table["inspections"] < stats.MIN_CELL]
    assert len(small) and small["rate_per_1000_establishment_years"].isna().all()
    assert table.loc[table["inspections"] >= stats.MIN_CELL,
                     "rate_per_1000_establishment_years"].notna().all()


# --- stage 5 ---------------------------------------------------------------------------

def test_the_two_series_are_kept_separate():
    stage5 = load_script("stage5_trend")
    inspections = analysis.inspections()
    den, _ = analysis.denominators()
    table = stage5.trend_table(inspections, den)
    stage5.check_separate(inspections, table)
    assert set(table["program"]) == {FEDERAL, STATE_PLAN}
    assert not table.duplicated(["program", "fiscal_year"]).any()
    assert table.loc[table["fiscal_year"] == 2026, "provisional"].all()
    assert table.loc[table["fiscal_year"] == 2026, "rate_per_1000_establishments"].isna().all()


def test_control_a_combined_series_is_refused():
    """Control that must fail, three ways. A label alone is not what is tested: the rows
    hold the two programs' inspections added together."""
    stage5 = load_script("stage5_trend")
    inspections = analysis.inspections()
    den, _ = analysis.denominators()
    table = stage5.trend_table(inspections, den)
    stage5.check_separate(inspections, table)                       # the real table passes
    summed = table.groupby("fiscal_year", as_index=False)["inspections"].sum()

    # 1. One combined series in place of the two.
    with pytest.raises(ValueError, match="two programs"):
        stage5.check_separate(inspections, summed.assign(program="all"))
    # 2. A combined series added beside the two.
    with pytest.raises(ValueError, match="two programs"):
        stage5.check_separate(inspections, pd.concat([table, summed.assign(program="all")]))
    # 3. The sum hidden under one program's name, the other set to nought. The labels are
    #    right and the total is right; only the counts show it.
    hidden = table.copy()
    total = hidden.groupby("fiscal_year")["inspections"].transform("sum")
    hidden["inspections"] = total.where(hidden["program"] == FEDERAL, 0)
    assert int(hidden["inspections"].sum()) == int(table["inspections"].sum())
    with pytest.raises(ValueError, match="kept apart"):
        stage5.check_separate(inspections, hidden)


def test_no_table_holds_a_combined_program():
    """Every derived table with a program column holds the two programs and nothing else."""
    seen = 0
    for path in sorted((ROOT / "data" / "derived").glob("*.csv")):
        frame = pd.read_csv(path)
        if "program" in frame:
            seen += 1
            assert set(frame["program"]) <= {FEDERAL, STATE_PLAN}, path.name
    assert seen >= 15


# --- stage 6 ---------------------------------------------------------------------------

def _stage6_inputs():
    from pipeline import pulls
    inspections = analysis.inspections()
    _, _, every_row = pulls.load_cstore()
    citations, _ = pulls.load_violations(every_row["activity_nr"])
    return inspections, citations[citations["activity_nr"].isin(set(inspections["activity_nr"]))]


def test_stage6_links_and_leaves_out_recent_inspections():
    stage6 = load_script("stage6_findings")
    inspections, citations = _stage6_inputs()
    mature, kept, checks = stage6.link(inspections, citations)
    assert mature["opened"].max() < series.citation_cutoff()
    assert checks["too_recent_left_out"] == len(inspections) - len(mature) > 0
    assert set(kept["activity_nr"]) <= set(mature["activity_nr"])
    assert mature["cited"].sum() == kept["activity_nr"].nunique()


def test_control_a_deleted_citation_is_refused():
    stage6 = load_script("stage6_findings")
    inspections, citations = _stage6_inputs()
    planted = pd.concat([citations, citations.head(1).assign(delete_flag="X")])
    with pytest.raises(ValueError, match="deleted citation"):
        stage6.link(inspections, planted)


def test_control_a_repeated_inspection_is_refused():
    stage6 = load_script("stage6_findings")
    inspections, citations = _stage6_inputs()
    doubled = pd.concat([inspections, inspections.head(1)])
    with pytest.raises(ValueError, match="not unique"):
        stage6.link(doubled, citations)


def test_control_a_citation_with_no_inspection_is_refused():
    stage6 = load_script("stage6_findings")
    inspections, citations = _stage6_inputs()
    orphan = pd.concat([citations, citations.head(1).assign(activity_nr=1)])
    with pytest.raises(ValueError, match="no inspection"):
        stage6.link(inspections, orphan)


def test_no_share_is_written_for_a_year_under_the_threshold():
    yearly = pd.read_csv(ROOT / "data" / "derived" / "stage6_citation_share_by_year.csv")
    small = yearly[yearly["inspections"] < stats.MIN_CELL]
    assert len(small) and small["share_pct"].isna().all()
    drawn = yearly[yearly["inspections"] >= stats.MIN_CELL]
    assert (drawn["interval_low_pct"] <= drawn["share_pct"]).all()
    assert (drawn["share_pct"] <= drawn["interval_high_pct"]).all()


# --- stage 6, check by type of inspection ----------------------------------------------

def _typed():
    from pipeline import pulls
    by_type = load_script("stage6_by_type")
    mature = by_type.stage6_inspections()
    return by_type, mature, pulls.load_cstore_types()


def test_the_type_pull_is_one_request_and_covers_every_stage_6_inspection():
    from pipeline import cache, pulls
    entry = cache.entry(pulls.CSTORE_TYPES_NAME)
    assert len(entry["urls"]) == 1 and entry["rows_per_request"] == [entry["rows"]]
    by_type, mature, types = _typed()
    assert not types["activity_nr"].duplicated().any()
    assert set(mature["activity_nr"]) <= set(types["activity_nr"])
    assert types["insp_type"].notna().all()


def test_the_counts_by_type_add_up_to_the_stage_6_table():
    """The check changes nothing in stage 6: same inspections, same periods, same counts."""
    derived = ROOT / "data" / "derived"
    table = pd.read_csv(derived / "stage6_by_type.csv")
    periods = pd.read_csv(derived / "stage6_citation_share_by_period.csv")
    sums = table.groupby(["program", "period"])[["inspections", "with_a_citation"]].sum()
    published = periods.set_index(["program", "period"])[["inspections", "with_a_citation"]]
    pd.testing.assert_frame_equal(sums.sort_index(), published.sort_index())
    codes = pd.read_csv(derived / "stage6_by_type_codes.csv")
    assert codes["inspections"].sum() == periods["inspections"].sum()


def test_control_counts_by_type_that_do_not_add_up_are_refused():
    by_type, mature, types = _typed()
    stage6 = load_script("stage6_findings")
    periods = stage6.by_period(mature)
    by_type.check_adds_up(by_type.by_type(by_type.typed(mature, types)), periods)   # real data passes
    short = by_type.by_type(by_type.typed(mature.iloc[1:], types))                 # one inspection lost
    with pytest.raises(ValueError, match="do not add up"):
        by_type.check_adds_up(short, periods)


def test_control_an_inspection_type_with_no_category_is_refused():
    by_type, mature, types = _typed()
    planted = types.copy()
    planted.loc[planted.index[0], "insp_type"] = "Z"
    planted.loc[planted.index[0], "activity_nr"] = mature["activity_nr"].iloc[0]
    planted = planted.drop_duplicates("activity_nr")
    with pytest.raises(ValueError, match="no category"):
        by_type.typed(mature, planted)


def test_no_share_is_written_for_a_type_and_period_under_the_threshold():
    table = pd.read_csv(ROOT / "data" / "derived" / "stage6_by_type.csv")
    small = table[table["inspections"] < stats.MIN_CELL]
    assert len(small) and small["share_pct"].isna().all() and not small["share_drawn"].any()
    drawn = table[table["inspections"] >= stats.MIN_CELL]
    assert drawn["share_drawn"].all()
    assert (drawn["interval_low_pct"] <= drawn["share_pct"]).all()
    assert (drawn["share_pct"] <= drawn["interval_high_pct"]).all()
    codes = pd.read_csv(ROOT / "data" / "derived" / "stage6_by_type_codes.csv")
    assert codes.loc[codes["inspections"] < stats.MIN_CELL, "share_pct"].isna().all()


def test_the_two_parts_of_each_change_add_up():
    split = pd.read_csv(ROOT / "data" / "derived" / "stage6_by_type_decomposition.csv")
    totals = split[split["inspection_type"] == "All types"]
    parts = split[split["inspection_type"] != "All types"]
    # Rounded to one decimal, so the sums may differ from the totals by rounding only.
    assert ((totals["within_types_points"] + totals["mix_of_types_points"]
             - totals["change_points"]).abs() <= 0.11).all()
    keys = ["program", "from_period", "to_period"]
    summed = parts.groupby(keys)[["within_types_points", "mix_of_types_points"]].sum()
    whole = totals.set_index(keys)[["within_types_points", "mix_of_types_points"]]
    assert ((summed - whole).abs() <= 0.26).all().all()


def test_kitagawa_split_on_a_case_worked_by_hand():
    """Two types. Rates unchanged, mix moves: all of the change is mix.
    Mix unchanged, rates move: all of the change is within types."""
    by_type = load_script("stage6_by_type")

    def frame(cells):
        rows = [{"program": program, "period": period, "inspection_type": kind,
                 "inspections": n, "with_a_citation": k}
                for program in analysis.PROGRAMS for period, kind, n, k in cells]
        return pd.DataFrame(rows)

    mix_only = frame([("P1", "a", 80, 64), ("P1", "b", 20, 4), ("P2", "a", 20, 16), ("P2", "b", 80, 16),
                      ("P3", "a", 20, 16), ("P3", "b", 80, 16)])
    row = by_type.decompose(mix_only).query("inspection_type == 'All types' and to_period == 'P3'").iloc[0]
    assert (row["change_points"], row["within_types_points"], row["mix_of_types_points"]) == (-36.0, 0.0, -36.0)
    rate_only = frame([("P1", "a", 50, 40), ("P1", "b", 50, 30), ("P2", "a", 50, 20), ("P2", "b", 50, 20),
                       ("P3", "a", 50, 20), ("P3", "b", 50, 20)])
    row = by_type.decompose(rate_only).query("inspection_type == 'All types' and to_period == 'P3'").iloc[0]
    assert (row["change_points"], row["within_types_points"], row["mix_of_types_points"]) == (-30.0, -30.0, 0.0)


def test_kitagawa_split_on_a_case_with_an_interaction():
    """Rates and mix both move, so the weights matter. Worked by hand.

    Period 1: type a 80 inspections, 64 cited (0.8); type b 20, 4 cited (0.2). Share 68%.
    Period 3: type a 20 inspections, 10 cited (0.5); type b 80, 8 cited (0.1). Share 18%.
    Change -50 points.
      within, average weights: a (0.8+0.2)/2 x (0.5-0.8) = -0.15; b (0.2+0.8)/2 x (0.1-0.2) = -0.05: -20
      mix, average rates:      a (0.8+0.5)/2 x (0.2-0.8) = -0.39; b (0.2+0.1)/2 x (0.8-0.2) = +0.09: -30
    With the start period's weights instead the two parts are -26 and -36, which add to -62,
    not -50: the 12 points between are the interaction that the average weights share out.
    """
    by_type = load_script("stage6_by_type")
    n_a, k_a = pd.Series({"a": 80, "b": 20}), pd.Series({"a": 64, "b": 4})
    n_b, k_b = pd.Series({"a": 20, "b": 80}), pd.Series({"a": 10, "b": 8})
    within, mix = by_type.kitagawa(n_a, k_a, n_b, k_b)
    assert [round(x, 9) for x in within] == [-15.0, -5.0]
    assert [round(x, 9) for x in mix] == [-39.0, 9.0]
    assert round(within.sum(), 9) == -20.0 and round(mix.sum(), 9) == -30.0
    # The start-weight answer, to show this case tells the two apart.
    start_within = 100 * ((n_a / 100) * (k_b / n_b - k_a / n_a)).sum()
    start_mix = 100 * ((k_a / n_a) * (n_b / 100 - n_a / 100)).sum()
    assert (round(start_within, 9), round(start_mix, 9)) == (-26.0, -36.0)
    assert round(within.sum(), 9) != round(start_within, 9)

    rows = [{"program": program, "period": period, "inspection_type": kind, "inspections": n,
             "with_a_citation": k}
            for program in analysis.PROGRAMS
            for period, kind, n, k in [("P1", "a", 80, 64), ("P1", "b", 20, 4), ("P2", "a", 80, 64),
                                       ("P2", "b", 20, 4), ("P3", "a", 20, 10), ("P3", "b", 80, 8)]]
    row = by_type.decompose(pd.DataFrame(rows)).query(
        "inspection_type == 'All types' and from_period == 'P1' and to_period == 'P3'").iloc[0]
    assert (row["change_points"], row["within_types_points"], row["mix_of_types_points"]) == (-50.0, -20.0, -30.0)


# --- stage 6, the split by recorded scope ---------------------------------------------

def test_the_counts_by_scope_add_up_to_the_stage_6_table():
    derived = ROOT / "data" / "derived"
    table = pd.read_csv(derived / "stage6_by_scope.csv")
    periods = pd.read_csv(derived / "stage6_citation_share_by_period.csv")
    sums = table.groupby(["program", "period"])[["inspections", "with_a_citation"]].sum()
    published = periods.set_index(["program", "period"])[["inspections", "with_a_citation"]]
    pd.testing.assert_frame_equal(sums.sort_index(), published.sort_index())
    assert set(table["inspection_scope"]) == {"Complete", "Partial", "Records only"}
    small = table[table["inspections"] < stats.MIN_CELL]
    assert small["share_pct"].isna().all()


def test_the_scope_split_is_built_like_the_type_split():
    derived = ROOT / "data" / "derived"
    by_scope = pd.read_csv(derived / "stage6_by_scope_decomposition.csv")
    by_type = pd.read_csv(derived / "stage6_by_type_decomposition.csv")
    totals = by_scope[by_scope["inspection_scope"] == "All scopes"]
    assert len(totals) == 8
    assert ((totals["within_scopes_points"] + totals["mix_of_scopes_points"]
             - totals["change_points"]).abs() <= 0.11).all()
    keys = ["program", "from_period", "to_period"]
    same = totals.set_index(keys)["change_points"]
    assert same.equals(by_type[by_type["inspection_type"] == "All types"].set_index(keys)["change_points"])


def test_control_a_scope_code_with_no_name_is_refused():
    by_type, mature, types = _typed()
    frame = by_type.typed(mature, types)
    by_type.by_scope(frame)                                          # real data passes
    planted = frame.copy()
    planted.loc[planted.index[0], "insp_scope"] = "Z"
    with pytest.raises(ValueError, match="no name"):
        by_type.by_scope(planted)


def test_the_complete_share_table_counts_complete_inspections():
    by_type, mature, types = _typed()
    frame = by_type.typed(mature, types)
    table = pd.read_csv(ROOT / "data" / "derived" / "stage6_by_scope_complete_share.csv")
    whole = table[table["state"] == "All State Plans"]
    plan = frame[frame["program"] == STATE_PLAN]
    assert whole["inspections"].sum() == len(plan)
    assert whole["complete"].sum() == int((plan["insp_scope"] == "A").sum())
    assert list(table["state"].unique()[1:]) == list(plan["site_state"].value_counts().head(3).index)


# --- stage 6, the second measure -------------------------------------------------------

def test_the_second_measure_counts_serious_willful_or_repeat_citations():
    stage6 = load_script("stage6_findings")
    inspections, citations = _stage6_inputs()
    mature, kept, _ = stage6.link(inspections, citations)
    assert stage6.GRAVER_TYPES == ("S", "W", "R")
    graver = set(kept.loc[kept["viol_type"].isin(["S", "W", "R"]), "activity_nr"])
    assert set(mature.loc[mature["graver_cited"], "activity_nr"]) == graver
    assert not (mature["graver_cited"] & ~mature["cited"]).any()
    periods, changes = stage6.graver_by_period(mature)
    count = stage6.GRAVER_COUNT
    derived = ROOT / "data" / "derived"
    pd.testing.assert_frame_equal(periods, pd.read_csv(derived / "stage6_graver_share_by_period.csv"),
                                  check_dtype=False)
    first = pd.read_csv(derived / "stage6_citation_share_by_period.csv").set_index(["program", "period"])
    second = periods.set_index(["program", "period"])
    assert (second["inspections"] == first["inspections"]).all()        # the same inspections
    assert (second[count] <= first["with_a_citation"]).all()            # a subset of the first measure
    assert second[count].sum() == len(graver)
    assert len(changes) == 8
    for _, row in changes.iterrows():
        a, b = second.loc[(row["program"], row["from_period"])], second.loc[(row["program"], row["to_period"])]
        d, low, high = stats.newcombe_difference(b[count], b["inspections"], a[count], a["inspections"])
        assert (row["difference_points"], row["interval_low_points"], row["interval_high_points"]) == (
            round(100 * d, 1), round(100 * low, 1), round(100 * high, 1))


def test_control_a_graver_citation_on_an_inspection_with_no_citation_is_refused():
    stage6 = load_script("stage6_findings")
    inspections, citations = _stage6_inputs()
    mature, _, _ = stage6.link(inspections, citations)
    planted = mature.copy()
    index = planted.index[~planted["cited"]][0]
    planted.loc[index, "graver_cited"] = True
    with pytest.raises(ValueError, match="no citation"):
        stage6.graver_by_period(planted)


# --- what the charts say ---------------------------------------------------------------

def test_the_stage_6_charts_name_the_periods_the_cut_off_and_the_provisional_year():
    stage6 = load_script("stage6_findings")
    derived = ROOT / "data" / "derived"
    note = pd.read_csv(derived / "stage6_one_program_year.csv")
    by_state = pd.read_csv(derived / "stage6_standards_by_state.csv")
    share, types, ranked = stage6.share_text(note), stage6.types_text(), stage6.standards_text(by_state)
    # The last period has three years, and the chart says so in words.
    assert stage6.period_text() == "four-year periods from FY2004 (the last, FY2024 to FY2026, has three years)"
    assert stage6.period_text() in share["footer"] and "4-year" not in share["footer"]
    assert "thickness means nothing" in share["footer"]
    for text in (share["footer"], types["footer"], ranked["footer"]):
        assert "26 April 2026" in text and "FY2026 is provisional" in text
    assert "(FY2026 provisional)" in types["title"] and "(FY2026 provisional)" in ranked["title"]
    by_type_source = (ROOT / "scripts" / "stage6_by_type.py").read_text()
    assert "stage6.period_text()" in by_type_source and "provisional" in by_type_source
    assert "-year periods" not in by_type_source
    three = by_state.head(3)
    assert list(three["site_state"]) == ["OR", "WA", "CA"]
    assert "Oregon, Washington and California" in ranked["footer"]
    assert f"{100 * three['inspections'].sum() / by_state['inspections'].sum():.0f}% of State Plan" in ranked["footer"]


def test_puerto_ricos_fy2019_program_is_marked_on_the_charts_it_moves():
    stage4, stage5, stage6 = (load_script(n) for n in ("stage4_rates", "stage5_trend", "stage6_findings"))
    inspections = analysis.inspections()
    private = inspections[inspections["private_employer"]]
    pr_2019 = private[(private["site_state"] == "PR") & (private["fiscal_year"] == 2019)]

    note5 = stage5.one_state_year(inspections)
    plan_2019 = private[(private["program"] == STATE_PLAN) & (private["fiscal_year"] == 2019)]
    assert stage5.one_state_year_text(note5) == f"FY2019: {len(pr_2019)} of the {len(plan_2019)}\nwere in Puerto Rico"

    den, files = analysis.denominators()
    grid, _ = stage4.state_year_grid(inspections, den, files)
    have = grid[grid["no_denominator_because"] == ""]
    note4 = stage4.one_state_year(inspections, int(have["fiscal_year"].min()), int(have["fiscal_year"].max()))
    table = pd.read_csv(ROOT / "data" / "derived" / "stage4_rates_by_state.csv").set_index("state")
    assert stage4.one_state_year_text(note4) == (
        f"{len(pr_2019)} of the {table.loc['PR', 'inspections']} were in FY2019 alone")

    _, citations = _stage6_inputs()
    mature, _, _ = stage6.link(inspections, citations)
    note6 = stage6.one_program_year(mature)
    year = mature[(mature["program"] == STATE_PLAN) & (mature["fiscal_year"] == 2019)]
    here = year[year["site_state"] == "PR"]
    assert stage6.share_text(note6)["one_program_year"] == (
        f"FY2019: {len(here)} of the {len(year)}\nwere in Puerto Rico,\n{int(here['cited'].sum())} with a citation")
    # It is the year to mark: Puerto Rico's share of State Plan inspections is largest in that year.
    share = (mature[mature["program"] == STATE_PLAN].groupby("fiscal_year")["site_state"]
             .agg(lambda s: (s == "PR").mean()))
    assert share.idxmax() == analysis.PUERTO_RICO_PROGRAM_FY == 2019


def test_the_type_names_are_the_portals():
    from pipeline.reconcile import CATEGORY_OF_TYPE, TYPE_NAME
    sources = (ROOT / "docs" / "sources.md").read_text()
    assert set(TYPE_NAME) == set(CATEGORY_OF_TYPE)
    for code, name in TYPE_NAME.items():
        assert f"{code}={name}" in sources


# --- stage 6, the interval on a difference ---------------------------------------------

def test_newcombe_interval_on_the_published_example():
    """9 of 10 against 3 of 10 at 95%: 0.1705 to 0.8090, width 0.6385. The example is
    Newcombe's (1998, page 877) as given in NCSS's PASS documentation, chapter 216."""
    d, low, high = stats.newcombe_difference(9, 10, 3, 10)
    assert (round(d, 4), round(low, 4), round(high, 4)) == (0.6, 0.1705, 0.8090)
    assert round(high - low, 4) == 0.6385


def test_newcombe_interval_on_a_case_worked_by_hand():
    """10 of 20 against 10 of 20. Each Wilson interval is 0.299 to 0.701, so each side is
    0.201 from the share, and the limits are plus and minus sqrt(0.201^2 + 0.201^2) = 0.284."""
    d, low, high = stats.newcombe_difference(10, 20, 10, 20)
    assert d == 0 and round(low, 3) == -0.284 and round(high, 3) == 0.284
    # Turning the comparison round turns the interval round.
    a, b = stats.newcombe_difference(82, 200, 77, 119), stats.newcombe_difference(77, 119, 82, 200)
    assert [round(x, 12) for x in a] == [round(-x, 12) for x in (b[0], b[2], b[1])]
    # A difference from a share with no uncertainty left is that share's Wilson interval, moved.
    low_w, high_w = stats.wilson(10, 20)
    d, low, high = stats.newcombe_difference(10, 20, 500_000_000, 1_000_000_000)
    assert round(low, 4) == round(low_w - 0.5, 4) and round(high, 4) == round(high_w - 0.5, 4)


def test_the_differences_table_is_built_from_the_period_table():
    derived = ROOT / "data" / "derived"
    changes = pd.read_csv(derived / "stage6_citation_share_differences.csv")
    periods = pd.read_csv(derived / "stage6_citation_share_by_period.csv").set_index(["program", "period"])
    assert len(changes) == 8
    for _, row in changes.iterrows():
        a, b = periods.loc[(row["program"], row["from_period"])], periods.loc[(row["program"], row["to_period"])]
        assert (row["inspections_from"], row["with_a_citation_from"]) == (a["inspections"], a["with_a_citation"])
        assert (row["inspections_to"], row["with_a_citation_to"]) == (b["inspections"], b["with_a_citation"])
        d, low, high = stats.newcombe_difference(b["with_a_citation"], b["inspections"],
                                                 a["with_a_citation"], a["inspections"])
        assert (row["difference_points"], row["interval_low_points"], row["interval_high_points"]) == (
            round(100 * d, 1), round(100 * low, 1), round(100 * high, 1))
        assert row["interval_low_points"] <= row["difference_points"] <= row["interval_high_points"]
        assert row["from_period"] < row["to_period"]


def test_no_difference_is_written_when_a_period_is_under_the_threshold():
    stage6 = load_script("stage6_findings")
    rows = []
    for program in analysis.PROGRAMS:
        for period, n, k in [("FY2004-FY2007", 19, 12), ("FY2008-FY2011", 100, 70),
                             ("FY2020-FY2023", 100, 50), ("FY2024-FY2026", 100, 55)]:
            rows.append({"program": program, "period": period, "cited": True, "n": n, "k": k})
    frame = pd.concat([pd.DataFrame({"program": r["program"], "period": r["period"],
                                     "cited": [True] * r["k"] + [False] * (r["n"] - r["k"])})
                       for r in rows])
    periods = stage6.share_rows(frame, ["program", "period"])
    periods["includes_provisional_year"] = False
    changes = stage6.differences(periods)
    small = changes[changes["from_period"] == "FY2004-FY2007"]
    assert len(small) == 4 and not small["difference_drawn"].any()
    assert small[["difference_points", "interval_low_points", "interval_high_points"]].isna().all().all()
    drawn = changes[changes["from_period"] == "FY2008-FY2011"]
    assert drawn["difference_drawn"].all() and (drawn["from_period_is"] == "peak").all()
