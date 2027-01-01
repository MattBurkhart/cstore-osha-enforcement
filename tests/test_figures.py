"""The README and docs/results.md quote the tables, docs/figures.md is current, and the words rule holds.

README is the short front page. RESULTS is the page that took the rest of the text: every
test of a result, check or limit reads it there. PAGES is both, for the rules that hold on each."""
import importlib.util
import re

import pandas as pd
import pytest

from pipeline import stats
from pipeline.dol_api import ROOT

DERIVED = ROOT / "data" / "derived"
README = (ROOT / "README.md").read_text()
RESULTS = (ROOT / "docs" / "results.md").read_text()
PAGES = {"README.md": README, "docs/results.md": RESULTS}


def table(name):
    return pd.read_csv(DERIVED / name, dtype={"section": str})


FIRST, PEAK = "FY2004-FY2007", "FY2008-FY2011"
RECENT = ("FY2020-FY2023", "FY2024-FY2026")


def test_the_readme_quotes_the_stage_6_tables():
    overall = table("stage6_citation_share_overall.csv").set_index("program")
    periods = table("stage6_citation_share_by_period.csv").set_index(["program", "period"])
    for program in ("federal", "state_plan"):
        row = overall.loc[program]
        assert f"{row['share_pct']:.1f}% ({int(row['with_a_citation']):,} of {int(row['inspections']):,})" in RESULTS
        for period in (FIRST, PEAK, *RECENT):
            cell = periods.loc[(program, period)]
            assert (f"{cell['share_pct']:.1f}% ({int(cell['with_a_citation'])} of "
                    f"{int(cell['inspections'])}), {cell['interval_low_pct']:.1f} to "
                    f"{cell['interval_high_pct']:.1f}") in RESULTS
    types = table("stage6_citation_types.csv")
    coverage = table("stage6_standards_coverage.csv").set_index("program")
    ranked = table("stage6_standards.csv")
    for program in ("federal", "state_plan"):
        serious = types[(types["program"] == program) & (types["type"] == "Serious")].iloc[0]
        assert f"{serious['share_of_citations_pct']:.1f}% of" in RESULTS
        assert f"{int(coverage.loc[program, 'citations']):,}" in RESULTS
        top = ranked[(ranked["program"] == program) & (ranked["rank"] == 1)].iloc[0]
        assert top["section"] == "1910.1200"
        assert f"{int(top['citations'])} citations on {int(top['inspections'])}" in RESULTS
    # Small numbers: the stricter standard, by its own interval, and the borrowed threshold.
    yearly = table("stage6_citation_share_by_year.csv")
    federal = yearly[(yearly["program"] == "federal") & yearly["share_drawn"]]
    verdicts = [stats.nchs_proportion_verdict(int(k), int(n))
                for k, n in zip(federal["with_a_citation"], federal["inspections"])]
    failing = [v for v in verdicts if v != "passes"]
    assert (f"{len(failing)} of the {len(federal)} federal yearly shares drawn would not pass the "
            "stricter standard") in RESULTS
    assert (f"{failing.count('denominator under 30')} rest on fewer than 30 inspections and "
            f"{failing.count('interval 0.30 wide or wider')} have an interval 0.30 wide or wider") in RESULTS
    assert len(failing) == failing.count("denominator under 30") + failing.count("interval 0.30 wide or wider")
    assert (f"{int((federal['with_a_citation'] < stats.MIN_CELL).sum())} of the {len(federal)} federal "
            "yearly shares drawn rest on fewer than 20 inspections with a citation") in RESULTS
    plans = yearly[(yearly["program"] == "state_plan") & yearly["share_drawn"]]
    assert plans["passes_nchs_proportion_standard"].all() and "Every State Plan yearly share passes" in RESULTS
    checks = table("stage6_checks.csv").set_index("item")["value"]
    assert f"the {int(checks['too_recent_left_out'])} inspections opened on or after 26 April 2026" in RESULTS


def test_the_readme_reports_each_comparison_by_its_difference_and_interval():
    """Eight differences, each with Newcombe's interval, and what the results page says of them."""
    changes = table("stage6_citation_share_differences.csv")
    periods = table("stage6_citation_share_by_period.csv").set_index(["program", "period"])
    assert len(changes) == 8 and changes["difference_drawn"].all()
    assert set(changes["from_period"]) == {FIRST, PEAK} and set(changes["to_period"]) == set(RECENT)
    label = {"federal": "Federal OSHA", "state_plan": "State Plans"}
    words = {RECENT[0]: "FY2020 to FY2023", RECENT[1]: "FY2024 to FY2026 (provisional)"}

    def cell(row):
        return (f"{row['difference_points']:+.1f} ({row['interval_low_points']:+.1f} to "
                f"{row['interval_high_points']:+.1f})")

    for program in ("federal", "state_plan"):
        # The second period is the peak: the highest of the six pooled shares.
        assert periods.loc[(program, PEAK), "share_pct"] == periods.loc[program]["share_pct"].max()
        part = changes[changes["program"] == program].set_index(["to_period", "from_period"])
        assert (part.xs(PEAK, level="from_period")["from_period_is"] == "peak").all()
        for recent in RECENT:
            assert (f"| {label[program]} | {words[recent]} | {cell(part.loc[(recent, FIRST)])} | "
                    f"{cell(part.loc[(recent, PEAK)])} |") in RESULTS

    below = changes[changes["interval_high_points"] < 0]
    assert (changes["interval_excludes_zero"] == (changes["interval_high_points"] < 0)).all()
    assert len(below) == 7 and "Counted this one way, seven of the eight intervals lie wholly below zero" in RESULTS
    odd = changes[~changes["interval_excludes_zero"]].iloc[0]
    assert (odd["program"], odd["from_period"], odd["to_period"]) == ("state_plan", FIRST, RECENT[1])
    assert (f"a fall of {-odd['difference_points']:.1f} points with an interval from "
            f"{odd['interval_low_points']:+.1f} to {odd['interval_high_points']:+.1f}") in RESULTS

    # "overlap in three of the comparisons with the first period ... two of those three
    # differences still have an interval wholly below zero"
    against_first = changes[changes["from_period"] == FIRST]
    overlapping = against_first[against_first["the_two_periods_intervals_overlap"]]
    assert len(overlapping) == 3 and int(overlapping["interval_excludes_zero"].sum()) == 2
    assert not changes[changes["from_period"] == PEAK]["the_two_periods_intervals_overlap"].any()
    assert 'An overlap of two intervals means "not shown", not "no change".' in RESULTS

    # "Two of the intervals only just clear zero": the two whose upper limit is nearest zero.
    nearest = below.sort_values("interval_high_points", ascending=False).head(2)
    assert set(zip(nearest["program"], nearest["to_period"], nearest["from_period"])) == {
        ("federal", RECENT[1], FIRST), ("state_plan", RECENT[0], FIRST)}
    assert (nearest["interval_high_points"] > -2).all()
    # "and neither of those two falls holds in every check"
    summary = table("stage6_sensitivity_summary.csv").set_index(["program", "comparison"])
    assert not summary.loc[("federal", "last block"), "fall_holds_in_every_check"]
    assert not summary.loc[("state_plan", "block before the last"), "fall_holds_in_every_check"]
    assert "neither of those two falls holds in every check" in RESULTS

    assert "It is not a compliance rate for stores" in RESULTS
    assert RESULTS.index("pooled over four-year periods") < RESULTS.index("stage6_citation_share.png")
    limits = RESULTS[RESULTS.index("## 6. Limits"):]
    assert "mechanical four-year blocks counted from FY2004, fixed without regard to the result" in limits
    assert "with no adjustment for making several comparisons" in limits
    assert "The two method papers were not read." in RESULTS


def words(period: str) -> str:
    start, end = period.split("-")
    return start if start == end else f"{start} to {end}"


LABEL = {"federal": "Federal OSHA", "state_plan": "State Plans"}
SUMMARIES = {"README.md": README[:README.index("## What it does not say")],
             "docs/results.md": RESULTS[:RESULTS.index("## 1.")]}


def finding_from_the_tables() -> str:
    """The finding, word for word, from the period table and the sensitivity summary."""
    periods = table("stage6_citation_share_by_period.csv").set_index(["program", "period"])
    summary = table("stage6_sensitivity_summary.csv").set_index(["program", "comparison"])

    def share(program, period):
        cell = periods.loc[(program, period)]
        return f"{cell['share_pct']:.1f}% ({int(cell['with_a_citation'])} of {int(cell['inspections'])})"

    federal, plans = summary.loc[("federal", "block before the last")], summary.loc[("state_plan", "block before the last")]
    checks = int(federal["checks_run"])
    return (
        "**The finding.** For federal OSHA, the share of inspections ending in a citation fell from "
        f"{share('federal', FIRST)} in {words(FIRST)} to {share('federal', RECENT[0])} in {words(RECENT[0])}, "
        f"and the fall holds in all {checks} ways of counting that were tried. For State Plans the figures "
        f"are {share('state_plan', FIRST)} and {share('state_plan', RECENT[0])}, but the change is not "
        f"settled: it holds in {int(plans['checks_where_the_fall_holds'])} of the {checks}. For "
        f"{words(RECENT[1])} it is not settled in either program.")


@pytest.mark.parametrize("page", list(PAGES))
def test_the_summary_at_the_top_is_built_from_the_tables(page):
    """Change a number in the finding on either page, or in the tables, and this fails."""
    whole, summary_text, finding = PAGES[page], SUMMARIES[page], finding_from_the_tables()
    assert finding in summary_text

    summary = table("stage6_sensitivity_summary.csv").set_index(["program", "comparison"])
    federal, plans = summary.loc[("federal", "block before the last")], summary.loc[("state_plan", "block before the last")]
    checks = int(federal["checks_run"])
    # The rule the wording follows, written before any check was run:
    # a fall is stated only if it holds in every check; otherwise the change is "not settled";
    # the present tense is used only where the last block's fall holds in every check.
    assert federal["fall_holds_in_every_check"] and federal["checks_where_the_fall_holds"] == checks
    assert not plans["fall_holds_in_every_check"]
    for program in ("federal", "state_plan"):
        assert not summary.loc[(program, "last block"), "fall_holds_in_every_check"]
    assert " is lower" not in summary_text and "now ends" not in whole

    # Every number in the summary is one of those the finding was built from.
    built = set(re.findall(r"\d[\d,.]*\d|\d", finding))
    outside = whole[:whole.index("**The finding.**")] + summary_text[summary_text.index("**The measure.**"):]
    allowed = built | {"14", "3", "6"}          # "the 14 checks", "sections 3 and 6"
    assert set(re.findall(r"\d[\d,.]*\d|\d", summary_text.replace("stage6_citation_share", ""))) <= allowed
    assert not re.search(r"\d+\.\d", outside)


def test_the_readme_quotes_the_whole_sensitivity_table():
    sens = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    summary = table("stage6_sensitivity_summary.csv")

    def cell(row):
        return (f"{row['difference_points']:+.1f} ({row['interval_low_points']:+.1f} to "
                f"{row['interval_high_points']:+.1f})")

    assert sens["difference_drawn"].all()
    for check, part in sens.groupby("check", sort=False):
        cells = {(r["program"], r["comparison"]): cell(r) for _, r in part.iterrows()}
        blocks = {r["comparison"]: r["recent_block"] for _, r in part.iterrows()}
        label = part["check_label"].iloc[0]
        if part["block_years"].iloc[0] != 4:
            label += (f": {words(blocks['block before the last'])} and {words(blocks['last block'])}, "
                      f"against {words(part['first_block'].iloc[0])}")
        assert (f"| {check} | {label} | {cells[('federal', 'block before the last')]} | "
                f"{cells[('federal', 'last block')]} | {cells[('state_plan', 'block before the last')]} | "
                f"{cells[('state_plan', 'last block')]} |") in RESULTS, check
    side = {"block before the last": "earlier", "last block": "latest"}
    for _, row in summary.iterrows():
        fails = row["checks_where_it_does_not_hold"]
        line = (f"| {LABEL[row['program']]}, {side[row['comparison']]} | "
                f"{int(row['checks_where_the_fall_holds'])} of {int(row['checks_run'])} checks")
        line += " |" if pd.isna(fails) else f" (not in {', '.join(fails.split())}) |"
        assert line in RESULTS
    federal = sens[(sens["program"] == "federal") & (sens["comparison"] == "block before the last")]
    assert (f"The fall is between {-federal['difference_points'].max():.1f} and "
            f"{-federal['difference_points'].min():.1f} points in every check") in RESULTS
    plans = sens[sens["program"] == "state_plan"].set_index(["check", "comparison"])["difference_points"]
    assert f"the earlier fall becomes {plans['1', 'block before the last']:+.1f}" in RESULTS
    assert (f"the share fell by {-plans['5b', 'block before the last']:.1f} and {-plans['5b', 'last block']:.1f} "
            "points") in RESULTS
    assert f"it rose by {plans['5a', 'block before the last']:.1f} and {plans['5a', 'last block']:.1f}" in RESULTS
    assert f"{len(sens)} differences, no adjustment" in RESULTS
    assert "committed before any check was run" in RESULTS


def test_the_readme_quotes_the_second_measure():
    count = "with_a_serious_willful_or_repeat_citation"
    periods = table("stage6_graver_share_by_period.csv")
    for program in ("federal", "state_plan"):
        part = periods[periods["program"] == program]
        cells = " | ".join(f"{r['share_pct']:.1f}% ({int(r[count])} of {int(r['inspections'])})"
                           for _, r in part.iterrows())
        assert f"| {LABEL[program]} | {cells} |" in RESULTS
    changes = table("stage6_graver_share_differences.csv")
    first = changes[changes["from_period_is"] == "first period"]
    recent = {RECENT[0]: "FY2020 to FY2023", RECENT[1]: "FY2024 to FY2026 (provisional)"}
    for _, row in first.iterrows():
        assert (f"| {LABEL[row['program']]} | {recent[row['to_period']]} | {row['difference_points']:+.1f} "
                f"({row['interval_low_points']:+.1f} to {row['interval_high_points']:+.1f}) |") in RESULTS
    plans = periods[periods["program"] == "state_plan"]["share_pct"]
    assert f"between {plans.min():.1f}% and {plans.max():.1f}% in all six periods" in RESULTS
    # "shows no fall": neither State Plan interval excludes zero, and both differences are rises.
    plan_changes = first[first["program"] == "state_plan"]
    assert not plan_changes["interval_excludes_zero"].any() and (plan_changes["difference_points"] > 0).all()
    assert first[first["program"] == "federal"]["interval_excludes_zero"].all()


def test_the_readme_quotes_the_split_by_scope():
    split = table("stage6_by_scope_decomposition.csv")
    totals = split[split["inspection_scope"] == "All scopes"]
    for _, row in totals.iterrows():
        assert (f"| {LABEL[row['program']]} | {words(row['from_period'])} | {words(row['to_period'])} | "
                f"{row['change_points']:+.1f} | {row['within_scopes_points']:+.1f} | "
                f"{row['mix_of_scopes_points']:+.1f} |") in RESULTS
    plans = totals[(totals["program"] == "state_plan") & (totals["from_period"] == FIRST)]
    parts = [round(100 * r["mix_of_scopes_points"] / r["change_points"]) for _, r in plans.iterrows()]
    assert f"accounts for {parts[0]}% and {parts[1]}% of the two changes against the first period" in RESULTS
    federal = totals[totals["program"] == "federal"]
    assert f"the mix of scopes accounts for {federal['mix_of_scopes_points'].abs().max():.1f} points at most" in RESULTS
    complete = table("stage6_by_scope_complete_share.csv").set_index(["state", "period"])["complete_pct"]
    assert (f"from {complete['All State Plans', FIRST]:.1f}% of State Plan inspections in the first period to "
            f"{complete['All State Plans', RECENT[1]]:.1f}% in the latest; in Oregon, from "
            f"{complete['OR', FIRST]:.1f}% to {complete['OR', RECENT[0]]:.1f}% in FY2020 to FY2023 and "
            f"{complete['OR', RECENT[1]]:.1f}% in the latest") in RESULTS
    assert (f"went from {complete['All State Plans', FIRST]:.1f}% of State Plan inspections to "
            f"{complete['All State Plans', RECENT[1]]:.1f}%") in RESULTS
    scopes = table("stage6_by_scope.csv")
    plan = scopes[scopes["program"] == "state_plan"].groupby("inspection_scope")[["inspections", "with_a_citation"]].sum()
    rate = lambda name: 100 * plan.loc[name, "with_a_citation"] / plan.loc[name, "inspections"]   # noqa: E731
    assert (f"{rate('Complete'):.1f}% of {plan.loc['Complete', 'inspections']:,} against "
            f"{rate('Partial'):.1f}% of {plan.loc['Partial', 'inspections']:,}") in RESULTS
    assert "This is a caveat, not a second finding." in RESULTS
    # The by-type claim is limited to the mix of types, and its thin cells are stated.
    assert "This rules out one mix, the recorded type. It does not rule out others" in RESULTS
    by_type = table("stage6_by_type_decomposition.csv")
    row = by_type[(by_type["program"] == "federal") & (by_type["from_period"] == FIRST)
                  & (by_type["to_period"] == RECENT[0])].set_index("inspection_type")
    others = sorted(int(n) for n in row.drop(index=["All types", "Complaints"])["inspections_from"])
    assert (f"Of the {-row.loc['All types', 'within_types_points']:.1f} points within types in the first "
            f"federal row, {-row.loc['Complaints', 'within_types_points']:.1f} come from complaint "
            f"inspections. The rest comes from types with {others[0]}, {others[1]}, {others[2]} and "
            f"{others[3]} inspections in the first period.") in RESULTS


def test_the_readme_says_what_the_reconciliation_supports_and_cannot_see():
    recon = table("stage3_reconciliation.csv")
    stores = table("stage3_store_rows.csv")
    store, federal = int(stores["federal_store_inspections"].sum()), int(stores["federal_inspections_all_industries"].sum())
    assert federal == recon["computed"].sum()
    assert (f"federal convenience-store inspections are {store} of the {federal:,} federal inspections "
            f"reconciled ({100 * store / federal:.2f}%)") in RESULTS
    assert (f"the 1% allowance is never less than {int((0.01 * recon['published']).min())} inspections a year, "
            f"against {int(stores['federal_store_inspections'].max())} federal store inspections in the "
            "largest year") in RESULTS
    assert f"which is {100 * store / federal:.2f}% of what it counts" in RESULTS
    records = int(stores["federal_store_records"].sum())
    assert records == int(stores["with_the_same_scope_and_opening_date"].sum())
    assert f"All {records} federal convenience-store records for FY2018 to FY2025 are in the reconciled files" in RESULTS
    assert (f"would overshoot the published totals by {recon['all_rows_difference_pct'].min():.1f}% to "
            f"{recon['all_rows_difference_pct'].max():.1f}%") in RESULTS
    offices = table("stage3_residual_offices.csv")
    by_fy = recon.set_index("fiscal_year")["difference_rows"]
    assert len(offices) == 3 and offices[[f"fy{fy}" for fy in range(2020, 2026)]].sum().sum() == 0
    assert (f"they hold {offices['fy2018'].sum()} inspections in FY2018, beside a difference of "
            f"{by_fy[2018]:+}, and {offices['fy2019'].sum()} in FY2019, beside {by_fy[2019]:+}") in RESULTS
    assert f"FY2020 and FY2021 ({by_fy[2020]:+} and {by_fy[2021]:+})" in RESULTS
    assert "It does not test citations" in RESULTS and "the violation table is reconciled against nothing" in RESULTS
    assert "make it trustworthy" not in RESULTS


def test_the_readme_says_what_the_stage_1_chart_counts():
    chart = table("stage1_chart_records.csv").set_index("item")["value"]
    seen = table("stage2_stage1_chart_records.csv").set_index("item")["records"]
    assert (f"The corrected side has {int(chart['records_in_scope_in_those_dates']):,} inspection records, and "
            f"{seen['of_which_marked_no_inspection']} of them are records marked No Inspection") in RESULTS
    assert (f"{int(chart['of_which_federal'])} federal records and {int(chart['of_which_state_plan']):,} "
            "State Plan records") in RESULTS
    assert f"from {chart['old_file_first_date']} to {chart['old_file_last_date']}" in RESULTS
    assert f"opened in {pd.Timestamp(chart['first_opening_date_in_scope']):%B %Y}" in RESULTS


def test_the_readme_states_the_scope_and_the_counting_rule_with_their_limits():
    groups = table("stage6_sensitivity_name_groups.csv").set_index("name_pattern")
    assert set(groups["kind"]) == {"group"}
    total = int(groups["all_records_in_scope"].iloc[0])
    truck, dollar, office = (int(groups.loc[name, "records_in_scope"]) for name in (
        "Truck stops and travel centers", "Dollar stores and pharmacies",
        "Warehouses, distribution centers and corporate offices"))
    assert (f"{truck} of the {total:,} in-scope records have names that look like truck stops and travel "
            f"centers, {dollar} like dollar stores and pharmacies, and {office} like warehouses") in RESULTS
    out = [c for c in groups if c.startswith("records_under_excluded_code_")][0]
    assert out.endswith("447190")
    everyone = [c for c in groups if c.startswith("all_records_under_")][0]
    truck_stops = groups.loc["Truck stops and travel centers"]
    assert (f"{truck_stops[out]} of its {truck_stops[everyone]} records in these years have names that look "
            "like truck stops and travel centers") in RESULTS
    assert "The rule follows the recorded code and errs in both directions." in RESULTS
    empty = table("stage6_no_inspection_share.csv").set_index(["program", "period"])["no_inspection_pct"]
    assert (f"for federal OSHA from {empty['federal', FIRST]:.1f}% in the first period to "
            f"{empty['federal', RECENT[0]]:.1f}% in FY2020 to FY2023, and for State Plans from "
            f"{empty['state_plan', FIRST]:.1f}% to {empty['state_plan', RECENT[0]]:.1f}%") in RESULTS
    assert "for federal inspections in FY2018 to FY2025 and for no other program or years" in RESULTS


def test_the_readme_states_the_two_added_limits():
    limits = RESULTS[RESULTS.index("## 6. Limits"):]
    states = table("stage6_standards_by_state.csv")
    three = states.head(3)
    share = 100 * three["inspections"].sum() / states["inspections"].sum()
    assert list(three["site_state"]) == ["OR", "WA", "CA"]
    assert '"State Plans" is 22 programs counted as one.' in limits
    assert (f"supply {share:.1f}% of the State Plan inspections used here: Oregon {three['inspections'].iloc[0]}, "
            f"Washington {three['inspections'].iloc[1]} and California {three['inspections'].iloc[2]}") in limits
    one = table("stage6_one_program_year.csv").set_index("years")
    detail = table("stage6_one_program_year_detail.csv").set_index("item")["value"]
    assert (f"Puerto Rico is {one.loc[FIRST, 'in_the_state_pct']:.1f}% of State Plan inspections in the first "
            f"period, {one.loc['FY2016-FY2019', 'in_the_state_pct']:.1f}% in FY2016 to FY2019 and "
            f"{one.loc[RECENT[0], 'in_the_state_pct']:.1f}% in FY2020 to FY2023, after "
            f"{one.loc['FY2019', 'in_the_state']} inspections in FY2019 ({detail['inspections_of_that_type']} "
            f"recorded as planned, all {detail['inspections_under_that_code']} under code "
            f"{detail['most_common_industry_code']}, {detail['with_a_citation']} with a citation)") in limits
    assert detail["most_common_recorded_type"] == "Planned"
    assert detail["inspections_under_that_code"] == detail["inspections_used_by_stage_6"]
    assert (f"{one.loc['FY2019', 'in_the_state']} of that year's {one.loc['FY2019', 'program_inspections']} "
            "State Plan inspections were in Puerto Rico") in RESULTS
    note4 = table("stage4_one_state_year.csv").set_index("item")["value"]
    assert (f"{note4['inspections_in_the_state_that_year']} of its {note4['inspections_in_the_state_all_years']} "
            "inspections were in FY2019") in RESULTS
    own = 100 * three["own_state_numbering"].sum() / three["citations"].sum()
    assert (f"Oregon, Washington and California ran {share:.1f}% of State Plan inspections, and {own:.1f}% of "
            "their citations use the state's own numbering") in RESULTS

    assert "A record may not mean the same thing across twenty years." in limits
    codes = table("stage6_by_type_codes.csv").set_index(["program", "insp_type", "period"])["inspections"].sort_index()
    assert codes["federal", "M", FIRST] == 0 and codes["state_plan", "M", FIRST] == 0
    assert (f"Federal OSHA has {codes['federal', 'A', FIRST]} inspections under code A (Accident) in that "
            f"period and none in FY2020 to FY2023, when it has {codes['federal', 'M', RECENT[0]]} under M") in limits
    assert codes["federal", "A", RECENT[0]] == 0
    plan_a, plan_m = codes["state_plan", "A"], codes["state_plan", "M"]
    assert (plan_a > 0).all() and list(plan_m[plan_m > 0].index)[0] == "FY2016-FY2019"


def test_sentences_the_review_showed_to_be_false_are_gone():
    for page in PAGES.values():
        for sentence in ("never added together", "provisional on every chart", "The most-cited standard in both programs",
                         "byte for byte the committed ones"):
            assert sentence not in page
    assert "on the stage 5 chart and on all four stage 6 charts" in RESULTS
    assert "Charts must match pixel for pixel" in RESULTS and "It does not need git." in RESULTS
    for script, needs in [("stage5_trend.py", "provisional"), ("stage6_by_type.py", "provisional")]:
        assert needs in (ROOT / "scripts" / script).read_text()


def test_figures_py_states_no_count_that_it_does_not_read_from_a_table():
    """The review found two sentences in scripts/figures.py that were true and typed in.
    A count with a thousands separator, written as a literal, is the mark of one."""
    source = (ROOT / "scripts" / "figures.py").read_text().replace("per 1,000", "per thousand")
    assert not re.search(r"\d,\d{3}", source)       # "per 1,000" is a unit, not a count
    spec = importlib.util.spec_from_file_location("figures", ROOT / "scripts" / "figures.py")
    figures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(figures)
    where = {row[1]: row[5] for row in figures.collect()}
    details = table("stage3_rule_details.csv")
    judged = details[details["grade"] == "Judgment"]
    assert (f"decides {judged['federal_inspections'].sum()} of {details['all_federal_inspections'].iloc[0]:,} "
            "federal inspections") in where["Any third digit other than 5 is federal; six-digit ids are padded"]
    types = table("stage3_residual_by_type.csv")
    fit = types[(types["fiscal_year"] == types["fiscal_year"].max()) & (types["category"] != "Total")]
    mapping = where["Which inspection-type codes make up each published category"]
    assert f"within {fit['difference_rows'].abs().max()} inspections in every category" in mapping
    assert f"within {fit['difference_rows'].abs().max()} inspections in every category" in RESULTS


def test_the_readme_quotes_the_check_by_type():
    split = table("stage6_by_type_decomposition.csv")
    totals = split[split["inspection_type"] == "All types"]
    assert len(totals) == 8
    for _, row in totals.iterrows():
        assert (f"| {LABEL[row['program']]} | {words(row['from_period'])} | {words(row['to_period'])} | "
                f"{row['change_points']:+.1f} | {row['within_types_points']:+.1f} | "
                f"{row['mix_of_types_points']:+.1f} |") in RESULTS
        # "The fall appears within types": every change is a fall, and most of it is within types.
        assert row["change_points"] < 0
        assert row["within_types_points"] / row["change_points"] >= 0.70
    assert "at least 70% of the change" in RESULTS
    assert f"the mix accounts for {totals['mix_of_types_points'].abs().max():.1f} points at most" in RESULTS

    by_type = table("stage6_by_type.csv").set_index(["program", "period", "inspection_type"])
    mix = by_type["share_of_period_inspections_pct"]
    assert (f"from {mix['state_plan', FIRST, 'Programmed']:.1f}% of inspections in the first period to "
            f"{mix['state_plan', RECENT[1], 'Programmed']:.1f}% in the latest") in RESULTS
    assert (f"complaint inspections from {mix['state_plan', FIRST, 'Complaints']:.1f}% to "
            f"{mix['state_plan', RECENT[1], 'Complaints']:.1f}%") in RESULTS
    drawn = by_type["share_drawn"].groupby("program").agg(["sum", "size"])
    assert f"{drawn.loc['federal', 'sum']} of {drawn.loc['federal', 'size']} federal type-and-period cells" in RESULTS
    assert f"{drawn.loc['state_plan', 'sum']} of {drawn.loc['state_plan', 'size']} State Plan cells" in RESULTS
    assert (f"{drawn.loc['federal', 'size'] - drawn.loc['federal', 'sum']} of "
            f"{drawn.loc['federal', 'size']} federal type-and-period cells have fewer than 20") in RESULTS
    complaints = by_type.xs("Complaints", level="inspection_type").loc["federal"]
    assert complaints["share_drawn"].all()
    others = by_type.loc["federal"].drop(index="Complaints", level="inspection_type")
    assert not others["share_drawn"].groupby("inspection_type").all().any()
    for period in (FIRST, *RECENT):
        cell = complaints.loc[period]
        assert f"{cell['share_pct']:.1f}% ({cell['with_a_citation']} of {cell['inspections']})" in RESULTS
    # "most inspections here followed a complaint, a referral, or a fatality or catastrophe"
    counts = by_type["inspections"].groupby(["program", "inspection_type"]).sum()
    for program in ("federal", "state_plan"):
        prompted = counts[program][["Complaints", "Referrals", "Fatality/Catastrophe"]].sum()
        assert prompted > 0.5 * counts[program].sum()


def test_the_readme_quotes_the_stated_limits():
    sample = table("stage0_jurisdiction_summary.csv").set_index(["plan_status", "employer"])
    cell = sample.loc[("State Plan, all sectors", "private")]
    assert f"{cell['federal_rows']} of {cell['federal_rows'] + cell['state_plan_rows']:,} in a sample" in RESULTS
    trend = table("stage5_trend.csv")
    crossed = trend[trend["program"] == "federal"]["of_which_in_the_other_programs_states"].sum()
    assert f"and {crossed} of the federal convenience-store inspections" in RESULTS
    recon = table("stage3_reconciliation.csv").set_index("fiscal_year")["difference_rows"]
    early, late = recon.loc[2018:2021], recon.loc[2022:2025]
    assert (f"by {early.min()} to {early.max()} inspections in FY2018 to FY2021 and by "
            f"{late.min()} to {late.max()} in FY2022 to FY2025") in RESULTS
    assert "which this project does not download" in RESULTS
    assert "The threshold stays at 20 inspections" in RESULTS
    for page in PAGES.values():         # section 7 was out of date and came out
        assert "The full engine" not in page and "to be added" not in page




def test_the_readme_quotes_the_stage_3_to_5_tables():
    recon = table("stage3_reconciliation.csv")
    assert recon["within_tolerance"].all() and len(recon) == 8
    worst = recon.loc[recon["difference_rows"].idxmax()]
    assert f"{worst['difference_rows']:+} inspections ({worst['difference_pct']:+.2f}%) in FY{worst['fiscal_year']}" in RESULTS
    groups = table("stage4_rates_by_program.csv").set_index("program")
    assert f"{groups.loc['federal', 'rate_per_1000_establishment_years']:.2f} inspections per 1,000" in RESULTS
    assert f"{groups.loc['state_plan', 'rate_per_1000_establishment_years']:.2f}" in RESULTS
    states = table("stage4_rates_by_state.csv").set_index("state")
    assert f"Puerto Rico ({states.loc['PR', 'rate_per_1000_establishment_years']:.2f})" in RESULTS
    assert f"Oregon ({states.loc['OR', 'rate_per_1000_establishment_years']:.2f})" in RESULTS
    assert f"{int(states['rate_drawn'].sum())} of {len(states)} states" in RESULTS
    assert f"The {len(table('stage4_missing_denominators.csv'))} state-years" in RESULTS
    trend = table("stage5_trend.csv")
    for program in ("federal", "state_plan"):
        part = trend[trend["program"] == program]
        rated = part.dropna(subset=["rate_per_1000_establishments"])
        assert f"| {part['inspections'].min()} to {part['inspections'].max()} |" in RESULTS
        if program == "federal":
            # Two counts of federal inspections a year, and what each counts: every employer
            # (the inspections stage 6 uses) and private employers only (the count used for rates).
            every = table("stage6_citation_share_by_year.csv")
            every = every[every["program"] == "federal"]["inspections"]
            both = (int(every.min()), int(every.max()), part["inspections"].min(), part["inspections"].max())
            assert ("With %d to %d federal inspections a year (all employers; %d to %d a year at "
                    "private employers" % both) in RESULTS
            assert ("federal OSHA made %d to %d convenience-store inspections a year; %d to %d of them "
                    "a year were at private employers" % both) in RESULTS
        assert (f"| {rated['rate_per_1000_establishments'].min():.2f} to "
                f"{rated['rate_per_1000_establishments'].max():.2f} |") in RESULTS


def test_the_all_rows_count_appears_once_and_in_the_limits():
    counts = table("stage2_row_counts.csv").set_index(["pull", "step"])["rows"]
    all_rows = f"{counts['convenience_store_inspections', 'returned']:,}"
    assert RESULTS.count(all_rows) == 1
    assert RESULTS.index(all_rows) > RESULTS.index("## 6. Limits")


def test_figures_md_is_current():
    spec = importlib.util.spec_from_file_location("figures", ROOT / "scripts" / "figures.py")
    figures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(figures)
    assert (ROOT / "docs" / "figures.md").read_text() == figures.render(figures.collect())
    grades = {row[3] for row in figures.collect()}
    assert grades == {"Sourced", "Derived", "Judgment"}


def test_words_no_business_is_called_an_offender():
    for path in [*(ROOT / page for page in PAGES), ROOT / "docs" / "figures.md",
                 ROOT / "docs" / "data_model.md", *sorted((ROOT / "scripts").glob("*.py")),
                 *sorted((ROOT / "pipeline").glob("*.py"))]:
        assert not re.search(r"offend|worst|violator", path.read_text(), re.IGNORECASE), path.name


def test_words_an_inspection_is_never_counted_as_a_violation():
    """Chart and table text speaks of citations. 'Violation' appears only as the
    name of the portal's table, of a field, or of the old notebook's column."""
    allowed = re.compile(r"violation table|violation tables|`violation`|violation_count|"
                         r"inspection and violation|not a violation|inspections violations|"
                         r"called a violation|runs from the violation, not from the visit", re.IGNORECASE)
    for page in PAGES.values():
        for line in page.splitlines():
            if re.search(r"violation", line, re.IGNORECASE):
                assert allowed.search(line), line


def test_the_readme_quotes_the_second_measures_sensitivity_table():
    sens = pd.read_csv(DERIVED / "stage6_graver_sensitivity.csv", dtype={"check": str})
    first = pd.read_csv(DERIVED / "stage6_sensitivity.csv", dtype={"check": str})
    summary = table("stage6_graver_sensitivity_summary.csv")
    section = RESULTS[RESULTS.index("**The same fourteen checks, on this measure.**"):
                     RESULTS.index("### Is the fall a change in the mix of inspection types?")]

    def cell(row):
        return (f"{row['difference_points']:+.1f} ({row['interval_low_points']:+.1f} to "
                f"{row['interval_high_points']:+.1f})")

    assert sens["difference_drawn"].all() and len(sens) == len(first) == 56
    for check, part in sens.groupby("check", sort=False):
        cells = {(r["program"], r["comparison"]): cell(r) for _, r in part.iterrows()}
        blocks = {r["comparison"]: r["recent_block"] for _, r in part.iterrows()}
        label = part["check_label"].iloc[0]
        if part["block_years"].iloc[0] != 4:
            label += (f": {words(blocks['block before the last'])} and {words(blocks['last block'])}, "
                      f"against {words(part['first_block'].iloc[0])}")
        assert (f"| {check} | {label} | {cells[('federal', 'block before the last')]} | "
                f"{cells[('federal', 'last block')]} | {cells[('state_plan', 'block before the last')]} | "
                f"{cells[('state_plan', 'last block')]} |") in section, check
    side = {"block before the last": "earlier", "last block": "latest"}
    for _, row in summary.iterrows():
        held, run, fails = int(row["checks_where_the_fall_holds"]), int(row["checks_run"]), row["checks_where_it_does_not_hold"]
        line = f"| {LABEL[row['program']]}, {side[row['comparison']]} | {held} of {run} checks"
        line += " |" if held in (0, run) else f" (not in {', '.join(fails.split())}) |"
        assert line in section
    federal = sens[(sens["program"] == "federal") & (sens["comparison"] == "block before the last")]
    assert (f"is between {-federal['difference_points'].max():.1f} and "
            f"{-federal['difference_points'].min():.1f} points in every check") in section
    # "two intervals reach or cross zero": exactly the two named, and nothing else in that column.
    misses = federal[~federal["fall_holds"]].set_index("check")
    assert list(misses.index) == ["4a", "5a"]
    assert f"two-year blocks, {cell(misses.loc['4a'])}, and code 445120 alone, {cell(misses.loc['5a'])}" in section
    # "less settled than the fall in the first": the first measure's federal fall holds in every check.
    first_federal = first[(first["program"] == "federal") & (first["comparison"] == "block before the last")]
    assert first_federal["fall_holds"].all()
    plans = sens[sens["program"] == "state_plan"]
    assert not plans["fall_holds"].any()
    assert "No check shows a fall whose interval lies below zero" in section
    assert (f"run from {plans['difference_points'].min():+.1f} to {plans['difference_points'].max():+.1f} "
            "points") in section
    code = plans[plans["check"] == "5a"]
    assert (code["interval_low_points"] > 0).all()
    assert f"both intervals lie wholly above zero: {cell(code.iloc[0])} and {cell(code.iloc[1])}" in section
    # Only that code's rises have an interval wholly above zero.
    assert set(plans.loc[plans["interval_low_points"] > 0, "check"]) == {"5a"}
    assert "for this measure the list was not written in advance" in section
    assert "were not run on this measure" not in RESULTS


def test_the_readme_states_the_state_plan_fatality_inspections_with_their_caution():
    by_type = table("stage6_by_type.csv")
    cells = by_type[(by_type["program"] == "state_plan")
                    & (by_type["inspection_type"] == "Fatality/Catastrophe")].set_index("period")
    a, b = cells.loc[FIRST], cells.loc[RECENT[0]]
    section = RESULTS[RESULTS.index("## 3. Results in detail"):RESULTS.index("## 4.")]
    assert (f"fatality and catastrophe inspections ended in a citation in {a['share_pct']:.1f}% of cases "
            f"({int(a['with_a_citation'])} of {int(a['inspections'])}) in FY2004 to FY2007 and in "
            f"{b['share_pct']:.1f}% ({int(b['with_a_citation'])} of {int(b['inspections'])}) in FY2020 to FY2023") in section
    assert (int(a["with_a_citation"]), int(a["inspections"]), int(b["with_a_citation"]), int(b["inspections"])) == (7, 20, 26, 45)
    assert int(a["inspections"]) == stats.MIN_CELL                      # "exactly at the threshold of 20"
    assert a["interval_high_pct"] > b["interval_low_pct"]               # "their 95% intervals overlap"
    assert (f"({a['interval_low_pct']:.1f}% to {a['interval_high_pct']:.1f}%, and "
            f"{b['interval_low_pct']:.1f}% to {b['interval_high_pct']:.1f}%)") in section
    assert "both cells are small" in section and "not a settled rise" in section


def test_the_readme_says_what_is_cached_of_oshas_pages_and_how_verify_is_tested():
    sources = table("stage3_published_sources.csv")
    cited, repeats = sources[sources["cited_for_it"]], sources[~sources["cited_for_it"]]
    assert sources["same"].all()
    assert (f"{int(cited['same'].sum())} of {len(cited)} are the same, and so are "
            f"{int(repeats['same'].sum())} of {len(repeats)} totals that a second page repeats") in RESULTS
    assert sources["page"].nunique() == 6 and "each of the six OSHA pages" in RESULTS
    limits = RESULTS[RESULTS.index("## 6. Limits"):]
    assert "not the whole page" in limits and "HTTP 403" in limits and "`make refresh` does not fetch it again" in limits
    assert "No copy of those pages is cached" not in RESULTS
    assert "[`.github/workflows/verify.yml`](../.github/workflows/verify.yml)" in RESULTS
    assert "runs `make verify` on Linux with Python 3.12 on every push and pull request" in RESULTS
    assert "run on one machine" not in RESULTS


def test_the_readme_says_how_a_chart_difference_is_reported_and_that_none_is_tolerated():
    section = RESULTS[RESULTS.index("## 2. How to run it"):RESULTS.index("## 3.")]
    assert "No difference is tolerated" in section
    assert "prints how many pixels differ, the largest difference in a color channel and the box" in section
    assert "Its first run failed" in section
    assert "does not say whether the latest one passed" in section
    assert "tolerance" not in (ROOT / "scripts" / "verify_outputs.py").read_text().lower()
