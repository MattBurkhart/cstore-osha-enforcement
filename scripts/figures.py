"""Write docs/figures.md: every published figure, its grade and the script behind it.

Grades:
- Sourced: read from a named source as published.
- Derived: computed by a script from sourced data.
- Judgment: a choice made in this project. The choice is stated.

The values are read from the tables under data/derived/, so this file cannot
drift from them. tests/test_figures.py checks that the README and docs/results.md
quote the same values.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stage7_store_hours as stage7  # noqa: E402
from pipeline import dol_api, reconcile, series, stats  # noqa: E402

ROOT = dol_api.ROOT
DERIVED = ROOT / "data" / "derived"
LABEL = {"federal": "Federal OSHA", "state_plan": "State Plan"}


def table(name: str) -> pd.DataFrame:
    return pd.read_csv(DERIVED / name, dtype={"section": str})


def collect() -> list[tuple[str, str, str, str, str, str]]:
    """(section, figure, value, grade, script, table or source)"""
    rows = []

    def add(section, figure, value, grade, script, where):
        rows.append((section, figure, str(value), grade, script, where))

    # --- Stage 1 ---------------------------------------------------------------------
    codes = table("stage1_scope_by_year.csv")
    s1 = "Stage 1: scope"
    add(s1, "Rows under 445120 and 447110 in OSHA's table, all years",
        f"{int(codes['445120'].sum()):,} and {int(codes['447110'].sum()):,}", "Derived",
        "scripts/stage1_scope.py", "stage1_scope_by_year.csv")
    add(s1, "Rows under the 2022 codes 445131 and 457110",
        f"{int(codes['445131'].sum())} and {int(codes['457110'].sum())}", "Derived",
        "scripts/stage1_scope.py", "stage1_scope_by_year.csv")
    add(s1, "Industry code titles and editions", "445120, 447110 (through 2017); 445131, 457110 (2022)",
        "Sourced", "pipeline/scope.py", "census.gov/naics")
    add(s1, "Rows in the old file, all under 445110 (supermarkets)",
        f"{int(table('stage1_chart_records.csv').set_index('item')['value']['records_in_the_old_file']):,}",
        "Derived", "scripts/stage1_scope.py", "stage1_first_version_file.csv")
    add(s1, "First fiscal year in which every inspection has an industry code", "FY2004", "Derived",
        "scripts/stage1_scope.py", "stage1_sic_era_by_year.csv")
    add(s1, "OSHA began using NAICS codes on 1 January 2003", "2003-01-01", "Sourced",
        "docs/sources.md", "archived enforcedata.dol.gov FAQ")
    chart = table("stage1_chart_records.csv").set_index("item")["value"]
    seen = table("stage2_stage1_chart_records.csv").set_index("item")["records"]
    add(s1, "In-scope records within the old file's dates: all, federal, State Plan",
        f"{int(chart['records_in_scope_in_those_dates']):,}; {int(chart['of_which_federal']):,}; "
        f"{int(chart['of_which_state_plan']):,}", "Derived", "scripts/stage1_scope.py",
        "stage1_chart_records.csv")
    add(s1, "Old file's dates, and the first opening date of an in-scope record within them",
        f"{chart['old_file_first_date']} to {chart['old_file_last_date']}; "
        f"{chart['first_opening_date_in_scope']}", "Derived", "scripts/stage1_scope.py",
        "stage1_chart_records.csv")
    add(s1, "Of those records: marked No Inspection; opened before FY2004, scope code not pulled",
        f"{int(seen['of_which_marked_no_inspection']):,}; "
        f"{int(seen['of_which_opened_before_fy2004_scope_code_not_pulled']):,}", "Derived",
        "scripts/stage2_pull.py", "stage2_stage1_chart_records.csv")
    add(s1, "The scope follows the industry code the inspector recorded", "scope rule", "Judgment",
        "pipeline/scope.py", "no name or address is used to decide what a convenience store is")

    # --- Stage 2 ---------------------------------------------------------------------
    counts = table("stage2_row_counts.csv").set_index(["pull", "step"])["rows"]
    s2 = "Stage 2: pull"
    add(s2, "Federal rows pulled, all industries, FY2018 to FY2025",
        f"{counts['federal_all_industries', 'returned']:,}", "Derived", "scripts/stage2_pull.py",
        "stage2_row_counts.csv")
    add(s2, "Convenience-store rows pulled, FY2004 on (the all-rows count)",
        f"{counts['convenience_store_inspections', 'returned']:,}", "Derived",
        "scripts/stage2_pull.py", "stage2_row_counts.csv")
    add(s2, "Of those, records marked No Inspection",
        f"{counts['convenience_store_inspections', 'no_inspection_rows']:,}", "Derived",
        "scripts/stage2_pull.py", "stage2_row_counts.csv")
    add(s2, "Convenience-store inspections that took place, FY2004 on",
        f"{counts['convenience_store_inspections', 'inspections']:,}", "Derived",
        "scripts/stage2_pull.py", "stage2_row_counts.csv")
    add(s2, "Citations not deleted; deleted citations left out",
        f"{counts['convenience_store_violations', 'citations']:,}; "
        f"{counts['convenience_store_violations', 'deleted_citations']:,}", "Derived",
        "scripts/stage2_pull.py", "stage2_row_counts.csv")
    add(s2, "A record marked No Inspection is not counted as an inspection", "insp_scope = D left out",
        "Judgment", "pipeline/pulls.py", "set before the pull; stage 3 shows the other choice misses")
    add(s2, "Federal or State Plan: third digit of reporting_id is 5 for a State Plan office",
        "rule", "Sourced", "pipeline/jurisdiction.py", "archived enforcedata.dol.gov FAQ")
    details = table("stage3_rule_details.csv").set_index("grade")
    judged = details.loc["Judgment"]
    add(s2, "Any third digit other than 5 is federal; six-digit ids are padded", "rule details",
        "Judgment", "pipeline/jurisdiction.py",
        f"decides {int(judged['federal_inspections'].sum())} of "
        f"{int(judged['all_federal_inspections'].iloc[0]):,} federal inspections, FY2018 to FY2025 "
        "(stage3_rule_details.csv)")
    sample = table("stage0_jurisdiction_summary.csv").set_index(["plan_status", "employer"])
    cell = sample.loc[("State Plan, all sectors", "private")]
    add(s2, "Private-employer inspections in State Plan states that the rule makes federal, in a "
            f"sample of the {int(sample[['federal_rows', 'state_plan_rows']].sum().sum()):,} most recent "
            "inspections of all industries (not checked row by row)",
        f"{int(cell['federal_rows'])} of {int(cell['federal_rows'] + cell['state_plan_rows']):,}",
        "Derived", "scripts/stage0_sources.py", "stage0_jurisdiction_summary.csv")

    # --- Stage 3 ---------------------------------------------------------------------
    recon = table("stage3_reconciliation.csv")
    s3 = "Stage 3: reconciliation"
    for _, row in recon.iterrows():
        add(s3, f"FY{row['fiscal_year']} federal inspections, published by OSHA",
            f"{row['published']:,}", "Sourced", "pipeline/reconcile.py", "OSHA enforcement summary")
        add(s3, f"FY{row['fiscal_year']} federal inspections, computed (difference)",
            f"{row['computed']:,} ({row['difference_rows']:+,}, {row['difference_pct']:+.2f}%)",
            "Derived", "scripts/stage3_reconcile.py", "stage3_reconciliation.csv")
    add(s3, "Tolerance", f"{reconcile.TOLERANCE:.0%} a year", "Judgment", "pipeline/reconcile.py",
        "set before the comparison")
    add(s3, "Second published FY2024 figure", f"{reconcile.PUBLISHED_ELSEWHERE[2024][0]:,}", "Sourced",
        "pipeline/reconcile.py", "osha.gov/data/commonstats")
    sources = table("stage3_published_sources.csv")
    cited = sources[sources["cited_for_it"]]
    add(s3, "Typed-in published figures that equal the figure on the page cited for them, read from "
            "the cached excerpt of that page",
        f"{int(cited['same'].sum())} of {len(cited)}", "Derived", "scripts/stage3_reconcile.py",
        "stage3_published_sources.csv")
    repeats = sources[~sources["cited_for_it"]]
    add(s3, "Totals repeated on another enforcement summary page, and the same there",
        f"{int(repeats['same'].sum())} of {len(repeats)}", "Derived", "scripts/stage3_reconcile.py",
        "stage3_published_sources.csv")
    for page, part in sources.groupby("page", sort=False):
        first = part.iloc[0]
        add(s3, f"{page}: retrieved; size of the page as served; sha256 of the page; sha256 of the "
                "cached excerpt",
            f"{first['retrieved_at_utc']}; {int(first['page_bytes']):,} bytes; "
            f"{first['page_sha256'][:16]}...; {first['excerpt_sha256'][:16]}...", "Sourced",
            "pipeline/published.py", "data/raw/manifest.json (full hashes)")
    add(s3, "What is cached of each OSHA page", "the statistics table as served, not the whole page",
        "Judgment", "pipeline/published.py", "osha.gov refuses scripted requests; see the module's note")
    add(s3, "Difference if No Inspection records were counted",
        f"{recon['all_rows_difference_pct'].min():+.1f}% to {recon['all_rows_difference_pct'].max():+.1f}%",
        "Derived", "scripts/stage3_reconcile.py", "stage3_reconciliation.csv")
    add(s3, "The federal / State Plan split for FY2004 to FY2017", "not reconciled", "Judgment",
        "pipeline/jurisdiction.py", "no published total was compared for those years")
    types = table("stage3_residual_by_type.csv")
    for fy in sorted(types["fiscal_year"].unique()):
        part = types[(types["fiscal_year"] == fy) & (types["category"] != "Total")]
        add(s3, f"FY{fy} difference by type of inspection, smallest to largest",
            f"{part['difference_rows'].min():+} to {part['difference_rows'].max():+}", "Derived",
            "scripts/stage3_residual.py", "stage3_residual_by_type.csv")
    fit_year = int(types["fiscal_year"].max())
    fit = types[(types["fiscal_year"] == fit_year) & (types["category"] != "Total")]
    add(s3, "Which inspection-type codes make up each published category", "mapping", "Judgment",
        "pipeline/reconcile.py",
        f"fits FY{fit_year} within {int(fit['difference_rows'].abs().max())} inspections in every "
        "category (stage3_residual_by_type.csv)")
    stores = table("stage3_store_rows.csv")
    add(s3, "Federal convenience-store records, FY2018 to FY2025, found in the reconciled files with "
            "the same scope code and opening date",
        f"{int(stores['with_the_same_scope_and_opening_date'].sum())} of "
        f"{int(stores['federal_store_records'].sum())}", "Derived", "scripts/stage3_reconcile.py",
        "stage3_store_rows.csv")
    add(s3, "Federal convenience-store inspections among the federal inspections reconciled",
        f"{int(stores['federal_store_inspections'].sum())} of "
        f"{int(stores['federal_inspections_all_industries'].sum()):,} "
        f"({100 * stores['federal_store_inspections'].sum() / stores['federal_inspections_all_industries'].sum():.2f}%)",
        "Derived", "scripts/stage3_reconcile.py", "stage3_store_rows.csv")
    add(s3, "Smallest yearly allowance under the 1% tolerance, beside the largest yearly count of "
            "federal store inspections",
        f"{int((reconcile.TOLERANCE * recon['published']).min())} and "
        f"{int(stores['federal_store_inspections'].max())}", "Derived", "scripts/stage3_reconcile.py",
        "stage3_reconciliation.csv, stage3_store_rows.csv")
    offices = table("stage3_residual_offices.csv")
    by_fy = recon.set_index("fiscal_year")["difference_rows"]
    add(s3, f"Offices that appear in FY2018 and FY2019 and not after: {len(offices)}. Their "
            "inspections beside the difference from the published total",
        f"FY2018: {int(offices['fy2018'].sum())} beside {by_fy[2018]:+}; "
        f"FY2019: {int(offices['fy2019'].sum())} beside {by_fy[2019]:+}; "
        f"FY2020 on: {int(offices[[c for c in offices if c.startswith('fy') and int(c[2:]) >= 2020]].sum().sum())}",
        "Derived", "scripts/stage3_residual.py", "stage3_residual_offices.csv")
    add(s3, "What the reconciliation tests", "federal inspection counts, all industries, FY2018 to FY2025",
        "Judgment", "docs/results.md", "it does not test citations, State Plans, or years before FY2018")

    # --- Stage 4 ---------------------------------------------------------------------
    files = table("stage4_denominator_files.csv")
    found = files[files["file_found"]]
    states = table("stage4_rates_by_state.csv")
    groups = table("stage4_rates_by_program.csv").set_index("program")
    missing = table("stage4_missing_denominators.csv")
    s4 = "Stage 4: rates by state"
    add(s4, "Years with a BLS establishment file", f"{found['year'].min()} to {found['year'].max()}",
        "Sourced", "pipeline/bls.py", "stage4_denominator_files.csv")
    add(s4, "Private establishments by state and year", "see table", "Sourced", "pipeline/bls.py",
        "stage4_establishments_by_state_year.csv")
    add(s4, "State-years with no denominator, listed", f"{len(missing):,}", "Derived",
        "scripts/stage4_rates.py", "stage4_missing_denominators.csv")
    add(s4, "Which program covers private employers in each state", "22 State Plan, the rest federal",
        "Sourced", "pipeline/jurisdiction.py", "osha.gov/stateplans and /approvedstateplans")
    for program in ("federal", "state_plan"):
        group = groups.loc[program]
        add(s4, f"{LABEL[program]} states: inspections and rate per 1,000 establishment-years, "
                f"FY{states['first_fiscal_year'].min()} to FY{states['last_fiscal_year'].max()}",
            f"{int(group['inspections']):,} and {group['rate_per_1000_establishment_years']:.2f}",
            "Derived", "scripts/stage4_rates.py", "stage4_rates_by_program.csv")
    drawn = states[states["rate_drawn"]]
    top = drawn.sort_values("rate_per_1000_establishment_years", ascending=False).head(2)
    add(s4, "States with a rate (20 or more inspections)", f"{len(drawn)} of {len(states)}", "Derived",
        "scripts/stage4_rates.py", "stage4_rates_by_state.csv")
    add(s4, "Highest state rates", "; ".join(
        f"{r['state']} {r['rate_per_1000_establishment_years']:.2f}" for _, r in top.iterrows()),
        "Derived", "scripts/stage4_rates.py", "stage4_rates_by_state.csv")
    add(s4, "Fiscal year matched to the calendar year of the same number", "matching rule", "Judgment",
        "pipeline/analysis.py", "nine of the twelve months overlap")

    # --- Stage 5 ---------------------------------------------------------------------
    trend = table("stage5_trend.csv")
    s5 = "Stage 5: trend"
    for program in ("federal", "state_plan"):
        part = trend[trend["program"] == program]
        rated = part.dropna(subset=["rate_per_1000_establishments"])
        add(s5, f"{LABEL[program]} inspections of private employers a year, "
                f"FY{part['fiscal_year'].min()} to FY{part['fiscal_year'].max()}",
            f"{part['inspections'].min()} to {part['inspections'].max()}", "Derived",
            "scripts/stage5_trend.py", "stage5_trend.csv")
        add(s5, f"{LABEL[program]} rate per 1,000 establishments, "
                f"FY{rated['fiscal_year'].min()} to FY{rated['fiscal_year'].max()}",
            f"{rated['rate_per_1000_establishments'].min():.2f} to "
            f"{rated['rate_per_1000_establishments'].max():.2f}", "Derived",
            "scripts/stage5_trend.py", "stage5_trend.csv")
    crossed = trend[trend["program"] == "federal"]["of_which_in_the_other_programs_states"].sum()
    add(s5, "Federal inspections of private employers at sites in State Plan states (not checked row "
            "by row)", f"{int(crossed)}", "Derived", "scripts/stage5_trend.py", "stage5_trend.csv")
    add(s5, "Provisional fiscal year", f"FY{series.provisional_fy()}", "Judgment", "pipeline/series.py",
        "the latest fiscal year that had ended at the pull")
    add(s5, "Pandemic years marked", "FY2020 and FY2021", "Sourced", "pipeline/series.py",
        "OSHA enforcement summaries mark the same two years")

    # --- Stage 6 ---------------------------------------------------------------------
    checks = table("stage6_checks.csv").set_index("item")["value"]
    overall = table("stage6_citation_share_overall.csv").set_index("program")
    periods = table("stage6_citation_share_by_period.csv")
    ctypes = table("stage6_citation_types.csv")
    ranked = table("stage6_standards.csv")
    coverage = table("stage6_standards_coverage.csv").set_index("program")
    lag = table("stage6_citation_lag.csv").set_index("program")
    s6 = "Stage 6: what inspections found"
    add(s6, "Inspections that took place, FY2004 to FY2026", f"{int(checks['inspections_that_took_place']):,}",
        "Derived", "scripts/stage6_findings.py", "stage6_checks.csv")
    add(s6, f"Too recent, left out (opened on or after {checks['too_recent_cutoff']})",
        f"{int(checks['too_recent_left_out']):,}", "Derived", "scripts/stage6_findings.py",
        "stage6_checks.csv")
    add(s6, "Cut-off: 210 days before the pull", "180 days to issue plus 30 to appear", "Judgment",
        "pipeline/series.py", "the two periods are Sourced (archived FAQ); adding them is the choice")
    for program in ("federal", "state_plan"):
        row = overall.loc[program]
        add(s6, f"{LABEL[program]}: inspections with at least one citation",
            f"{int(row['with_a_citation']):,} of {int(row['inspections']):,} ({row['share_pct']:.1f}%, "
            f"interval {row['interval_low_pct']:.1f}% to {row['interval_high_pct']:.1f}%)", "Derived",
            "scripts/stage6_findings.py", "stage6_citation_share_overall.csv")
        for _, period in periods[periods["program"] == program].iterrows():
            add(s6, f"{LABEL[program]}, {period['period']}",
                f"{int(period['with_a_citation'])} of {int(period['inspections'])} "
                f"({period['share_pct']:.1f}%, interval {period['interval_low_pct']:.1f}% to "
                f"{period['interval_high_pct']:.1f}%)", "Derived", "scripts/stage6_findings.py",
                "stage6_citation_share_by_period.csv")
        serious = ctypes[(ctypes["program"] == program) & (ctypes["type"] == "Serious")].iloc[0]
        cover = coverage.loc[program]
        add(s6, f"{LABEL[program]}: citations, and the share recorded as serious",
            f"{int(cover['citations']):,}; {int(serious['citations']):,} "
            f"({serious['share_of_citations_pct']:.1f}%)", "Derived", "scripts/stage6_findings.py",
            "stage6_citation_types.csv")
        first = ranked[(ranked["program"] == program) & (ranked["rank"] == 1)].iloc[0]
        add(s6, f"{LABEL[program]}: most-cited standard",
            f"{first['section']} {first['title']}: {int(first['citations'])} citations on "
            f"{int(first['inspections'])} inspections", "Derived", "scripts/stage6_findings.py",
            "stage6_standards.csv")
        add(s6, f"{LABEL[program]}: citations under federal numbering",
            f"{int(cover['federally_numbered']):,} of {int(cover['citations']):,} "
            f"({cover['federally_numbered_pct']:.1f}%)", "Derived", "scripts/stage6_findings.py",
            "stage6_standards_coverage.csv")
        add(s6, f"{LABEL[program]}: first citation within 210 days of opening",
            f"{lag.loc[program, 'within_210_days_pct']:.1f}% of "
            f"{int(lag.loc[program, 'inspections_with_a_citation']):,}", "Derived",
            "scripts/stage6_findings.py", "stage6_citation_lag.csv")
    add(s6, "Titles of the cited standards", "see table", "Sourced", "pipeline/standards.py",
        "osha.gov/laws-regs/regulations/standardnumber/1910 and /1904")
    add(s6, "Words in square brackets after a \"General\" title", "added here", "Judgment",
        "pipeline/standards.py", "name the subject of the section")
    add(s6, f"No rate or share for a cell under {stats.MIN_CELL} inspections", f"{stats.MIN_CELL}",
        "Judgment", "pipeline/stats.py",
        "the convention is Sourced (CDC WONDER: fewer than 20 is unreliable); adopting it is the choice")
    every = table("stage6_citation_share_by_year.csv")
    every = every[every["program"] == "federal"]["inspections"]
    add(s6, "Federal OSHA inspections a year used by stage 6, every employer, FY2004 to FY2026",
        f"{int(every.min())} to {int(every.max())}", "Derived", "scripts/stage6_findings.py",
        "stage6_citation_share_by_year.csv")
    add(s6, "Interval on every share", "95% Wilson score interval", "Derived", "pipeline/stats.py",
        "stage6_citation_share_by_year.csv")
    add(s6, "Pooled periods: mechanical four-year blocks from FY2004; the last has three",
        "period rule", "Judgment", "scripts/stage6_findings.py",
        "the length was set once, when the script was written; no other length was tried")
    changes = table("stage6_citation_share_differences.csv")
    for _, row in changes.iterrows():
        add(s6, f"{LABEL[row['program']]}, {row['to_period']} against {row['from_period']} "
                f"({row['from_period_is']}): difference in points (95% interval)",
            f"{row['difference_points']:+.1f} ({row['interval_low_points']:+.1f} to "
            f"{row['interval_high_points']:+.1f})", "Derived", "scripts/stage6_findings.py",
            "stage6_citation_share_differences.csv")
    add(s6, "Differences whose interval lies wholly below zero",
        f"{int(changes['interval_excludes_zero'].sum())} of {len(changes)}", "Derived",
        "scripts/stage6_findings.py", "stage6_citation_share_differences.csv")
    add(s6, "Interval on every difference", "Newcombe's score interval", "Derived", "pipeline/stats.py",
        "Newcombe 1998, Statistics in Medicine 17(8); citation checked in Crossref, paper not read; "
        "formula and worked example read in NCSS PASS documentation, chapter 216")
    add(s6, "Adjustment for making several comparisons", "none", "Judgment", "docs/results.md",
        "eight differences, each with its own 95% interval")
    peaks = {program: periods[periods["program"] == program].sort_values("share_pct").iloc[-1]["period"]
             for program in ("federal", "state_plan")}
    add(s6, "The peak: the period with the highest share, picked by looking at the shares",
        "; ".join(f"{LABEL[program]} {period}" for program, period in peaks.items()), "Derived",
        "scripts/stage6_findings.py", "stage6_citation_share_by_period.csv")
    add(s6, "What the share measures", "how inspections ended, not a compliance rate for stores",
        "Judgment", "docs/results.md", "it depends on which stores are inspected and why")

    # --- Stage 6: small numbers ----------------------------------------------------------
    yearly = table("stage6_citation_share_by_year.csv")
    for program in ("federal", "state_plan"):
        drawn = yearly[(yearly["program"] == program) & yearly["share_drawn"]]
        verdicts = [stats.nchs_proportion_verdict(int(k), int(n))
                    for k, n in zip(drawn["with_a_citation"], drawn["inspections"])]
        failing = [v for v in verdicts if v != "passes"]
        add(s6, f"{LABEL[program]}: yearly shares drawn that fail the stricter NCHS standard for "
                "proportions, by that standard's own Clopper-Pearson interval",
            f"{len(failing)} of {len(drawn)}"
            + (f" ({'; '.join(f'{failing.count(v)} {v}' for v in sorted(set(failing)))})" if failing else ""),
            "Derived", "pipeline/stats.py", "stage6_citation_share_by_year.csv")
        add(s6, f"{LABEL[program]}: yearly shares drawn that rest on fewer than {stats.MIN_CELL} "
                "inspections with a citation",
            f"{int((drawn['with_a_citation'] < stats.MIN_CELL).sum())} of {len(drawn)}", "Derived",
            "scripts/stage6_findings.py", "stage6_citation_share_by_year.csv")
    add(s6, "The stricter standard, as read", "denominator of 30 or more; Clopper-Pearson interval "
        "narrower than 0.30; if wider than 0.05, no more than 130% of the share", "Sourced",
        "pipeline/stats.py", "Parker and others, Vital Health Stat 2(175), 2017")

    # --- Stage 6: the second measure -----------------------------------------------------
    s6g = "Stage 6: a second measure, inspections with a serious, willful or repeat citation"
    count = "with_a_serious_willful_or_repeat_citation"
    graver = table("stage6_graver_share_by_period.csv")
    for _, row in graver.iterrows():
        add(s6g, f"{LABEL[row['program']]}, {row['period']}",
            f"{int(row[count])} of {int(row['inspections'])} ({row['share_pct']:.1f}%, interval "
            f"{row['interval_low_pct']:.1f}% to {row['interval_high_pct']:.1f}%)", "Derived",
            "scripts/stage6_findings.py", "stage6_graver_share_by_period.csv")
    for _, row in table("stage6_graver_share_differences.csv").iterrows():
        add(s6g, f"{LABEL[row['program']]}, {row['to_period']} against {row['from_period']} "
                 f"({row['from_period_is']}): difference in points (95% interval)",
            f"{row['difference_points']:+.1f} ({row['interval_low_points']:+.1f} to "
            f"{row['interval_high_points']:+.1f})", "Derived", "scripts/stage6_findings.py",
            "stage6_graver_share_differences.csv")
    add(s6g, "Which citation types count", "serious, willful, repeat (viol_type S, W, R)", "Judgment",
        "scripts/stage6_findings.py", "the types are Sourced (violation table); grouping them is the choice")

    # --- Stage 6: sensitivity ------------------------------------------------------------
    s6s = "Stage 6: sensitivity of the headline"
    script = "scripts/stage6_sensitivity.py"
    sens = table("stage6_sensitivity.csv")
    for _, row in sens.iterrows():
        value = (f"{row['difference_points']:+.1f} ({row['interval_low_points']:+.1f} to "
                 f"{row['interval_high_points']:+.1f})" if row["difference_drawn"]
                 else f"no difference ({int(row['inspections_recent'])} inspections)")
        add(s6s, f"Check {row['check']}, {row['check_label']}: {LABEL[row['program']]}, "
                 f"{row['recent_block']} against {row['first_block']}", value, "Derived", script,
            "stage6_sensitivity.csv")
    for _, row in table("stage6_sensitivity_summary.csv").iterrows():
        fails = row["checks_where_it_does_not_hold"]
        add(s6s, f"{LABEL[row['program']]}, {row['comparison']} against the first: checks in which the "
                 "interval lies wholly below zero",
            f"{int(row['checks_where_the_fall_holds'])} of {int(row['checks_run'])}"
            + ("" if pd.isna(fails) else f" (not in {', '.join(str(fails).split())})"), "Derived", script,
            "stage6_sensitivity_summary.csv")
    s6gs = "Stage 6: sensitivity of the second measure"
    graver_sens = table("stage6_graver_sensitivity.csv")
    for _, row in graver_sens.iterrows():
        value = (f"{row['difference_points']:+.1f} ({row['interval_low_points']:+.1f} to "
                 f"{row['interval_high_points']:+.1f})" if row["difference_drawn"]
                 else f"no difference ({int(row['inspections_recent'])} inspections)")
        add(s6gs, f"Check {row['check']}, {row['check_label']}: {LABEL[row['program']]}, "
                  f"{row['recent_block']} against {row['first_block']}", value, "Derived", script,
            "stage6_graver_sensitivity.csv")
    for _, row in table("stage6_graver_sensitivity_summary.csv").iterrows():
        fails = row["checks_where_it_does_not_hold"]
        add(s6gs, f"{LABEL[row['program']]}, {row['comparison']} against the first: checks in which the "
                  "interval lies wholly below zero",
            f"{int(row['checks_where_the_fall_holds'])} of {int(row['checks_run'])}"
            + ("" if pd.isna(fails) else f" (not in {', '.join(str(fails).split())})"), "Derived", script,
            "stage6_graver_sensitivity_summary.csv")
    add(s6gs, "When these checks were run", "after the first table was read; same list and rule",
        "Judgment", script, "the script's note")
    add(s6s, "The list of checks and the reading rule", "written and committed before any was run",
        "Judgment", script, "the script's note")
    add(s6s, "Name patterns for truck stops, dollar stores and pharmacies, warehouses and offices",
        "patterns", "Judgment", "pipeline/name_groups.py",
        "written from names only; not checked by hand; not published")
    groups = table("stage6_sensitivity_name_groups.csv").assign(
        script=script, where="stage6_sensitivity_name_groups.csv")
    neighbor = [c for c in groups if c.startswith("records_under_excluded_code_")][0]
    for _, row in groups.iterrows():
        add(s6s, f"{row['name_pattern']}: records in scope; inspections used by stage 6; records under "
                 f"excluded code {neighbor.rsplit('_', 1)[1]}",
            f"{int(row['records_in_scope'])} of {int(row['all_records_in_scope']):,}; "
            f"{int(row['inspections_used_by_stage_6'])} of {int(row['all_inspections_used_by_stage_6']):,}; "
            f"{int(row[neighbor])}", "Derived", row["script"], row["where"])
    empty = table("stage6_no_inspection_share.csv")
    for program in ("federal", "state_plan"):
        part = empty[empty["program"] == program]
        add(s6s, f"{LABEL[program]}: records marked No Inspection as a share of store records, by period",
            "; ".join(f"{v:.1f}%" for v in part["no_inspection_pct"]), "Derived", script,
            "stage6_no_inspection_share.csv")

    # --- Stage 6: one program in one year, and what "State Plans" holds ------------------
    s6p = "Stage 6: one program in one year, and what State Plans holds"
    one = table("stage6_one_program_year.csv")
    detail = table("stage6_one_program_year_detail.csv").set_index("item")["value"]
    year = one.iloc[0]
    add(s6p, f"Puerto Rico, {year['years']}: inspections, of the State Plan inspections that year; "
             "with a citation",
        f"{int(year['in_the_state'])} of {int(year['program_inspections'])}; "
        f"{int(year['in_the_state_with_a_citation'])}", "Derived", "scripts/stage6_findings.py",
        "stage6_one_program_year.csv")
    add(s6p, "Of those: recorded as Planned; under code 447110; private employers",
        f"{detail['inspections_of_that_type']}; {detail['inspections_under_that_code']}; "
        f"{detail['private_employers']}", "Derived", "scripts/stage6_by_type.py",
        "stage6_one_program_year_detail.csv")
    add(s6p, "Puerto Rico's share of State Plan inspections, by period",
        "; ".join(f"{v:.1f}%" for v in one.iloc[1:]["in_the_state_pct"]), "Derived",
        "scripts/stage6_findings.py", "stage6_one_program_year.csv")
    s4note = table("stage4_one_state_year.csv").set_index("item")["value"]
    add(s6p, "Puerto Rico in stage 4 (private employers, FY2014 to FY2025): inspections in FY2019, "
             "of all its inspections",
        f"{s4note['inspections_in_the_state_that_year']} of {s4note['inspections_in_the_state_all_years']}",
        "Derived", "scripts/stage4_rates.py", "stage4_one_state_year.csv")
    states = table("stage6_standards_by_state.csv")
    three = states.head(3)
    add(s6p, "State Plan states with an inspection used by stage 6", f"{int((states['inspections'] > 0).sum())}",
        "Derived", "scripts/stage6_findings.py", "stage6_standards_by_state.csv")
    add(s6p, f"The three with the most inspections ({', '.join(three['site_state'])}): inspections, "
             "and share of all State Plan inspections",
        f"{'; '.join(str(int(n)) for n in three['inspections'])}; "
        f"{100 * three['inspections'].sum() / states['inspections'].sum():.1f}%", "Derived",
        "scripts/stage6_findings.py", "stage6_standards_by_state.csv")
    add(s6p, "Their citations under a state's own numbering",
        f"{int(three['own_state_numbering'].sum()):,} of {int(three['citations'].sum()):,} "
        f"({100 * three['own_state_numbering'].sum() / three['citations'].sum():.1f}%)", "Derived",
        "scripts/stage6_findings.py", "stage6_standards_by_state.csv")
    add(s6p, "State Plans that cover private employers", "22", "Sourced", "pipeline/jurisdiction.py",
        "osha.gov/stateplans")

    # --- Stage 6: check by type of inspection ------------------------------------------
    by_type = table("stage6_by_type.csv")
    split = table("stage6_by_type_decomposition.csv")
    cover = table("stage6_by_type_coverage.csv").set_index("item")["value"]
    s6b = "Stage 6: check by type of inspection"
    script = "scripts/stage6_by_type.py"
    add(s6b, "Inspections used by stage 6 that have a type from the type pull",
        f"{int(cover['with_a_type_from_the_type_pull']):,} of {int(cover['inspections_used_by_stage_6']):,}",
        "Derived", script, "stage6_by_type_coverage.csv")
    for program in ("federal", "state_plan"):
        part = by_type[by_type["program"] == program]
        prompted = part[part["inspection_type"].isin(["Complaints", "Referrals", "Fatality/Catastrophe"])]
        add(s6b, f"{LABEL[program]}: inspections that followed a complaint, a referral or a fatality or "
                 "catastrophe", f"{int(prompted['inspections'].sum()):,} of {int(part['inspections'].sum()):,}",
            "Derived", script, "stage6_by_type.csv")
    add(s6b, "The portal's names for the inspection-type codes", "see table", "Sourced",
        "pipeline/reconcile.py", "portal metadata, listed in docs/sources.md")
    add(s6b, "Recorded codes grouped into OSHA's five published categories", "mapping", "Judgment",
        "pipeline/reconcile.py", "the categories are Sourced (enforcement summaries); the mapping is the choice")
    add(s6b, "Split of a change into a within-type part and a mix part", "Kitagawa's decomposition",
        "Derived", script, "Kitagawa 1955, doi 10.1080/01621459.1955.10501299; citation checked in "
                           "Crossref, paper not read")
    totals = split[split["inspection_type"] == "All types"]
    for _, row in totals.iterrows():
        add(s6b, f"{LABEL[row['program']]}, {row['from_period']} to {row['to_period']}: change in the "
                 "share, the part within types, the part from the mix (points)",
            f"{row['change_points']:+.1f} = {row['within_types_points']:+.1f} and "
            f"{row['mix_of_types_points']:+.1f}", "Derived", script, "stage6_by_type_decomposition.csv")
    ratio = (totals["within_types_points"] / totals["change_points"]).min()
    add(s6b, "Across the eight comparisons: smallest within-type part as a share of the change; "
             "largest part from the mix (points)",
        f"{100 * ratio:.0f}%; {totals['mix_of_types_points'].abs().max():.1f}", "Derived", script,
        "stage6_by_type_decomposition.csv")
    for program in ("federal", "state_plan"):
        part = by_type[by_type["program"] == program]
        add(s6b, f"{LABEL[program]}: type-and-period cells with a share (20 or more inspections)",
            f"{int(part['share_drawn'].sum())} of {len(part)}", "Derived", script, "stage6_by_type.csv")
        for kind in ("Complaints", "Programmed"):
            cells = part[part["inspection_type"] == kind]
            add(s6b, f"{LABEL[program]}, {kind}: share with a citation by period (count of inspections)",
                "; ".join(
                    f"{c['share_pct']:.1f}% ({int(c['inspections'])})" if c["share_drawn"]
                    else f"no share ({int(c['inspections'])})" for _, c in cells.iterrows()),
                "Derived", script, "stage6_by_type.csv")
            add(s6b, f"{LABEL[program]}, {kind}: share of the period's inspections, first and last period",
                f"{cells.iloc[0]['share_of_period_inspections_pct']:.1f}% and "
                f"{cells.iloc[-1]['share_of_period_inspections_pct']:.1f}%", "Derived", script,
                "stage6_by_type.csv")

    # --- Stage 6: the same split by recorded scope ---------------------------------------
    s6c = "Stage 6: the split by recorded scope of inspection (a caveat on the check by type)"
    scope_split = table("stage6_by_scope_decomposition.csv")
    scope_totals = scope_split[scope_split["inspection_scope"] == "All scopes"]
    for _, row in scope_totals.iterrows():
        add(s6c, f"{LABEL[row['program']]}, {row['from_period']} to {row['to_period']}: change in the "
                 "share, the part within scopes, the part from the mix of scopes (points)",
            f"{row['change_points']:+.1f} = {row['within_scopes_points']:+.1f} and "
            f"{row['mix_of_scopes_points']:+.1f}", "Derived", script, "stage6_by_scope_decomposition.csv")
    by_scope = table("stage6_by_scope.csv")
    for program in ("federal", "state_plan"):
        part = by_scope[by_scope["program"] == program].groupby("inspection_scope")[
            ["inspections", "with_a_citation"]].sum()
        add(s6c, f"{LABEL[program]}: share with a citation, complete and partial inspections, all years "
                 "(count of inspections)",
            "; ".join(f"{name} {100 * part.loc[name, 'with_a_citation'] / part.loc[name, 'inspections']:.1f}% "
                      f"({int(part.loc[name, 'inspections']):,})" for name in ("Complete", "Partial")),
            "Derived", script, "stage6_by_scope.csv")
    complete = table("stage6_by_scope_complete_share.csv")
    for state in complete["state"].unique()[:2]:
        part = complete[complete["state"] == state]
        add(s6c, f"{state}: complete inspections as a share of inspections, by period",
            "; ".join(f"{v:.1f}%" for v in part["complete_pct"]), "Derived", script,
            "stage6_by_scope_complete_share.csv")
    add(s6c, "The portal's names for the scope codes", "A Complete, B Partial, C Records", "Sourced",
        script, "portal metadata, listed in docs/sources.md")
    add(s6c, "Reading of the scope split", "a caveat, not a second finding", "Judgment", "docs/results.md",
        "scope can be set by what the inspector finds, so it is partly a result of the inspection")

    # --- Stage 7: the wait for a first citation, and the dashboard's other figures ---------
    s7 = "Stage 7: how long the first citation takes"
    script = "scripts/stage7_store_hours.py"

    def change(row):
        if not row["change_drawn"]:
            return f"no change shown ({row['inspections_first']} and {row['inspections_recent']} inspections)"
        return (f"{row['change_days']:+.1f} days ({row['range_low_days']:+.1f} to {row['range_high_days']:+.1f})"
                f"; {'holds' if row['rise_holds'] else 'does not hold'}")

    for _, row in table("stage7_wait_by_period.csv").iterrows():
        add(s7, f"{LABEL[row['program']]}, {row['period']}"
                f"{' (provisional)' if row['includes_provisional_year'] else ''}: median wait (cited inspections)",
            f"{row['median_wait_days']:g} days ({row['cited_inspections']})", "Derived", script,
            "stage7_wait_by_period.csv")
    for _, row in table("stage7_wait_last_period.csv").iterrows():
        add(s7, f"{LABEL[row['program']]}, {row['period']}: cited inspections opened on or after "
                f"{row['too_recent_from']}; median wait without them (cited inspections)",
            f"{row['too_recent']}; {row['median_wait_days_without_them']:g} days "
            f"({row['cited_inspections_without_them']})", "Derived", script, "stage7_wait_last_period.csv")
    early, late = f"within_{stage7.EARLY_DAYS}_days", f"after_day_{stage7.LATE_DAYS}"
    for _, row in table("stage7_wait_by_length.csv").iterrows():
        add(s7, f"{LABEL[row['program']]}, {row['period']}"
                f"{' (provisional)' if row['includes_provisional_year'] else ''}: all inspections; first cited "
                f"{early.replace('_', ' ')}; first cited {late.replace('_', ' ')}",
            f"{row['inspections']}; {row[f'first_cited_{early}']} ({row[f'first_cited_{early}_pct']:.1f}%); "
            f"{row[f'first_cited_{late}']} ({row[f'first_cited_{late}_pct']:.1f}%)", "Derived", script,
            "stage7_wait_by_length.csv")
    for _, row in table("stage7_wait_range_by_office.csv").iterrows():
        add(s7, f"{LABEL[row['program']]}, every cited inspection: 95% range of the change, {row['recent_period']} "
                f"against {row['first_period']}, drawn by inspection; drawn by office (offices)",
            f"{row['range_low_days']:+.1f} to {row['range_high_days']:+.1f} days; "
            f"{row['range_by_office_low_days']:+.1f} to {row['range_by_office_high_days']:+.1f} days "
            f"({row['offices']})", "Derived", script, "stage7_wait_range_by_office.csv")
    for _, row in table("stage7_wait_cuts.csv").iterrows():
        add(s7, f"{LABEL[row['program']]}, {row['cut']}: change in the median wait, {row['recent_period']} against "
                f"{row['first_period']} (95% range)", change(row), "Derived", script, "stage7_wait_cuts.csv")
    for _, row in table("stage7_wait_fourteen_ways.csv").iterrows():
        add(s7, f"Way {row['check']}, {row['check_label']}: {LABEL[row['program']]}, {row['recent_block']} against "
                f"{row['first_block']}", change(row), "Derived", script, "stage7_wait_fourteen_ways.csv")
    for _, row in table("stage7_wait_fourteen_ways_summary.csv").iterrows():
        add(s7, f"{LABEL[row['program']]}, {row['comparison']} against the first: ways in which the rise holds, of "
                "those that show a change; different sets of inspections, and among the ways that show a change",
            f"{row['ways_where_the_rise_holds']} of {row['ways_with_a_change']}; "
            f"{row['different_sets_of_inspections']}, {row['different_sets_with_a_change']}", "Derived", script,
            "stage7_wait_fourteen_ways_summary.csv")
    windows = table("stage7_wait_near_six_months.csv")
    early, late = (c for c in windows if c.startswith("first_citations_in_days_"))
    for _, row in windows.iterrows():
        add(s7, f"{LABEL[row['program']]}: first citations in days {' to '.join(late.split('_')[-3::2])} after the "
                f"opening; in days {' to '.join(early.split('_')[-3::2])}; all cited inspections",
            f"{row[late]}; {row[early]}; {row['cited_inspections']:,}", "Derived", script,
            "stage7_wait_near_six_months.csv")
    weekdays = table("stage7_weekday.csv")
    for program in ("federal", "state_plan"):
        part = weekdays[weekdays["program"] == program]
        add(s7, f"{LABEL[program]}: inspections by weekday of opening",
            "; ".join(f"{r['weekday']} {r['inspections']}" for _, r in part.iterrows()), "Derived", script,
            "stage7_weekday.csv")
    stores = table("stage7_store_years.csv")
    for _, row in stores[stores["level"] == "program"].iterrows():
        add(s7, f"{LABEL[row['program']]}, {row['years']}: store-years for each inspection of a private employer",
            f"{row['store_years_per_inspection']:,} ({row['establishment_years']:,} / {row['inspections']:,})",
            "Derived", script, "stage7_store_years.csv")
    for program in ("federal", "state_plan"):
        part = stores[(stores["level"] == "state") & (stores["program"] == program)]
        add(s7, f"{LABEL[program]} states with {stats.MIN_CELL} or more inspections: store-years for each inspection",
            "; ".join(f"{r['state']} {r['store_years_per_inspection']:,}" for _, r in part.iterrows()), "Derived",
            script, "stage7_store_years.csv")
    add(s7, "95% range on a change in the median wait", f"percentile bootstrap, {stage7.RESAMPLES:,} resamples",
        "Derived", script, "the script's note; made in Python only")
    add(s7, "The rule for the twelve cuts", "chosen after a first look at the wait", "Judgment", script,
        "the script's note")
    add(s7, "The fourteen ways of counting the wait", "the list fixed earlier for the share", "Judgment", script,
        "scripts/stage6_sensitivity.py")
    add(s7, "The wait keeps the inspections that the 210-day rule leaves out of a share", "kept", "Judgment", script,
        "the medians without them are above")
    return rows


def render(rows) -> str:
    out = [
        "# Figures and grades",
        "",
        "*Written by `scripts/figures.py` from the tables under `data/derived/`. Do not edit by hand.*",
        "",
        "Every figure published in the README, in docs/results.md or on a chart, with its grade and",
        "the script that produces it.",
        "",
        "- **Sourced**: read from a named source as published.",
        "- **Derived**: computed by a script from sourced data.",
        "- **Judgment**: a choice made in this project.",
        "",
    ]
    section = None
    for sec, figure, value, grade, script, where in rows:
        if sec != section:
            section = sec
            out += ["", f"## {sec}", "", "| Figure | Value | Grade | Script | Table or source |",
                    "|---|---|---|---|---|"]
        where_cell = f"`{where}`" if where.endswith(".csv") else where
        out.append(f"| {figure} | {value} | {grade} | `{script}` | {where_cell} |")
    return "\n".join(out) + "\n"


def main() -> None:
    rows = collect()
    (ROOT / "docs" / "figures.md").write_text(render(rows))
    grades = pd.Series([r[3] for r in rows]).value_counts().to_dict()
    print(f"figures: wrote docs/figures.md with {len(rows)} figures: {grades}")


if __name__ == "__main__":
    main()
