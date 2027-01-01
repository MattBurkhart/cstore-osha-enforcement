# Figures and grades

*Written by `scripts/figures.py` from the tables under `data/derived/`. Do not edit by hand.*

Every figure published in the README, in docs/results.md or on a chart, with its grade and
the script that produces it.

- **Sourced**: read from a named source as published.
- **Derived**: computed by a script from sourced data.
- **Judgment**: a choice made in this project.


## Stage 1: scope

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Rows under 445120 and 447110 in OSHA's table, all years | 1,427 and 2,732 | Derived | `scripts/stage1_scope.py` | `stage1_scope_by_year.csv` |
| Rows under the 2022 codes 445131 and 457110 | 0 and 0 | Derived | `scripts/stage1_scope.py` | `stage1_scope_by_year.csv` |
| Industry code titles and editions | 445120, 447110 (through 2017); 445131, 457110 (2022) | Sourced | `pipeline/scope.py` | census.gov/naics |
| Rows in the old file, all under 445110 (supermarkets) | 5,807 | Derived | `scripts/stage1_scope.py` | `stage1_first_version_file.csv` |
| First fiscal year in which every inspection has an industry code | FY2004 | Derived | `scripts/stage1_scope.py` | `stage1_sic_era_by_year.csv` |
| OSHA began using NAICS codes on 1 January 2003 | 2003-01-01 | Sourced | `docs/sources.md` | archived enforcedata.dol.gov FAQ |
| In-scope records within the old file's dates: all, federal, State Plan | 2,399; 573; 1,826 | Derived | `scripts/stage1_scope.py` | `stage1_chart_records.csv` |
| Old file's dates, and the first opening date of an in-scope record within them | 1987-11-10 to 2017-01-26; 2001-11-06 | Derived | `scripts/stage1_scope.py` | `stage1_chart_records.csv` |
| Of those records: marked No Inspection; opened before FY2004, scope code not pulled | 228; 146 | Derived | `scripts/stage2_pull.py` | `stage2_stage1_chart_records.csv` |
| The scope follows the industry code the inspector recorded | scope rule | Judgment | `pipeline/scope.py` | no name or address is used to decide what a convenience store is |

## Stage 2: pull

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Federal rows pulled, all industries, FY2018 to FY2025 | 265,290 | Derived | `scripts/stage2_pull.py` | `stage2_row_counts.csv` |
| Convenience-store rows pulled, FY2004 on (the all-rows count) | 4,012 | Derived | `scripts/stage2_pull.py` | `stage2_row_counts.csv` |
| Of those, records marked No Inspection | 335 | Derived | `scripts/stage2_pull.py` | `stage2_row_counts.csv` |
| Convenience-store inspections that took place, FY2004 on | 3,677 | Derived | `scripts/stage2_pull.py` | `stage2_row_counts.csv` |
| Citations not deleted; deleted citations left out | 6,803; 213 | Derived | `scripts/stage2_pull.py` | `stage2_row_counts.csv` |
| A record marked No Inspection is not counted as an inspection | insp_scope = D left out | Judgment | `pipeline/pulls.py` | set before the pull; stage 3 shows the other choice misses |
| Federal or State Plan: third digit of reporting_id is 5 for a State Plan office | rule | Sourced | `pipeline/jurisdiction.py` | archived enforcedata.dol.gov FAQ |
| Any third digit other than 5 is federal; six-digit ids are padded | rule details | Judgment | `pipeline/jurisdiction.py` | decides 1 of 243,087 federal inspections, FY2018 to FY2025 (stage3_rule_details.csv) |
| Private-employer inspections in State Plan states that the rule makes federal, in a sample of the 10,000 most recent inspections of all industries (not checked row by row) | 101 of 5,189 | Derived | `scripts/stage0_sources.py` | `stage0_jurisdiction_summary.csv` |

## Stage 3: reconciliation

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| FY2018 federal inspections, published by OSHA | 32,023 | Sourced | `pipeline/reconcile.py` | OSHA enforcement summary |
| FY2018 federal inspections, computed (difference) | 32,257 (+234, +0.73%) | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| FY2019 federal inspections, published by OSHA | 33,393 | Sourced | `pipeline/reconcile.py` | OSHA enforcement summary |
| FY2019 federal inspections, computed (difference) | 33,597 (+204, +0.61%) | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| FY2020 federal inspections, published by OSHA | 21,710 | Sourced | `pipeline/reconcile.py` | OSHA enforcement summary |
| FY2020 federal inspections, computed (difference) | 21,860 (+150, +0.69%) | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| FY2021 federal inspections, published by OSHA | 24,333 | Sourced | `pipeline/reconcile.py` | OSHA enforcement summary |
| FY2021 federal inspections, computed (difference) | 24,421 (+88, +0.36%) | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| FY2022 federal inspections, published by OSHA | 31,820 | Sourced | `pipeline/reconcile.py` | OSHA enforcement summary |
| FY2022 federal inspections, computed (difference) | 31,827 (+7, +0.02%) | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| FY2023 federal inspections, published by OSHA | 34,221 | Sourced | `pipeline/reconcile.py` | OSHA enforcement summary |
| FY2023 federal inspections, computed (difference) | 34,224 (+3, +0.01%) | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| FY2024 federal inspections, published by OSHA | 34,625 | Sourced | `pipeline/reconcile.py` | OSHA enforcement summary |
| FY2024 federal inspections, computed (difference) | 34,626 (+1, +0.00%) | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| FY2025 federal inspections, published by OSHA | 30,273 | Sourced | `pipeline/reconcile.py` | OSHA enforcement summary |
| FY2025 federal inspections, computed (difference) | 30,275 (+2, +0.01%) | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| Tolerance | 1% a year | Judgment | `pipeline/reconcile.py` | set before the comparison |
| Second published FY2024 figure | 34,696 | Sourced | `pipeline/reconcile.py` | osha.gov/data/commonstats |
| Typed-in published figures that equal the figure on the page cited for them, read from the cached excerpt of that page | 19 of 19 | Derived | `scripts/stage3_reconcile.py` | `stage3_published_sources.csv` |
| Totals repeated on another enforcement summary page, and the same there | 16 of 16 | Derived | `scripts/stage3_reconcile.py` | `stage3_published_sources.csv` |
| osha.gov/enforcement/2019-enforcement-summary: retrieved; size of the page as served; sha256 of the page; sha256 of the cached excerpt | 2026-11-22T03:34:28Z; 107,400 bytes; ca6a1ad389af4294...; efd074e8d192eb16... | Sourced | `pipeline/published.py` | data/raw/manifest.json (full hashes) |
| osha.gov/enforcement/2021-enforcement-summary: retrieved; size of the page as served; sha256 of the page; sha256 of the cached excerpt | 2026-11-22T03:34:29Z; 104,877 bytes; 25b10f742999508b...; bc9735305744a054... | Sourced | `pipeline/published.py` | data/raw/manifest.json (full hashes) |
| osha.gov/enforcement/2023-enforcement-summary: retrieved; size of the page as served; sha256 of the page; sha256 of the cached excerpt | 2026-11-22T03:34:29Z; 105,584 bytes; 42fd341970dd8ea7...; 12b0835cbfb1df27... | Sourced | `pipeline/published.py` | data/raw/manifest.json (full hashes) |
| osha.gov/enforcement/2024-enforcement-summary: retrieved; size of the page as served; sha256 of the page; sha256 of the cached excerpt | 2026-11-22T03:34:30Z; 104,842 bytes; 9d83fe8681b6a51d...; 62a33cdfe3cd1234... | Sourced | `pipeline/published.py` | data/raw/manifest.json (full hashes) |
| osha.gov/enforcement/current-enforcement-summary: retrieved; size of the page as served; sha256 of the page; sha256 of the cached excerpt | 2026-11-22T03:34:31Z; 101,435 bytes; b8191755bd9ef8a1...; debf1069b397965f... | Sourced | `pipeline/published.py` | data/raw/manifest.json (full hashes) |
| osha.gov/data/commonstats: retrieved; size of the page as served; sha256 of the page; sha256 of the cached excerpt | 2026-11-22T03:34:32Z; 100,229 bytes; 4ee2595167cb7050...; 6abf52cee2c69598... | Sourced | `pipeline/published.py` | data/raw/manifest.json (full hashes) |
| What is cached of each OSHA page | the statistics table as served, not the whole page | Judgment | `pipeline/published.py` | osha.gov refuses scripted requests; see the module's note |
| Difference if No Inspection records were counted | +6.6% to +11.2% | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv` |
| The federal / State Plan split for FY2004 to FY2017 | not reconciled | Judgment | `pipeline/jurisdiction.py` | no published total was compared for those years |
| FY2018 difference by type of inspection, smallest to largest | +1 to +89 | Derived | `scripts/stage3_residual.py` | `stage3_residual_by_type.csv` |
| FY2023 difference by type of inspection, smallest to largest | -3 to +5 | Derived | `scripts/stage3_residual.py` | `stage3_residual_by_type.csv` |
| Which inspection-type codes make up each published category | mapping | Judgment | `pipeline/reconcile.py` | fits FY2023 within 5 inspections in every category (stage3_residual_by_type.csv) |
| Federal convenience-store records, FY2018 to FY2025, found in the reconciled files with the same scope code and opening date | 407 of 407 | Derived | `scripts/stage3_reconcile.py` | `stage3_store_rows.csv` |
| Federal convenience-store inspections among the federal inspections reconciled | 382 of 243,087 (0.16%) | Derived | `scripts/stage3_reconcile.py` | `stage3_store_rows.csv` |
| Smallest yearly allowance under the 1% tolerance, beside the largest yearly count of federal store inspections | 217 and 74 | Derived | `scripts/stage3_reconcile.py` | `stage3_reconciliation.csv, stage3_store_rows.csv` |
| Offices that appear in FY2018 and FY2019 and not after: 3. Their inspections beside the difference from the published total | FY2018: 178 beside +234; FY2019: 143 beside +204; FY2020 on: 0 | Derived | `scripts/stage3_residual.py` | `stage3_residual_offices.csv` |
| What the reconciliation tests | federal inspection counts, all industries, FY2018 to FY2025 | Judgment | `docs/results.md` | it does not test citations, State Plans, or years before FY2018 |

## Stage 4: rates by state

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Years with a BLS establishment file | 2014 to 2025 | Sourced | `pipeline/bls.py` | `stage4_denominator_files.csv` |
| Private establishments by state and year | see table | Sourced | `pipeline/bls.py` | `stage4_establishments_by_state_year.csv` |
| State-years with no denominator, listed | 629 | Derived | `scripts/stage4_rates.py` | `stage4_missing_denominators.csv` |
| Which program covers private employers in each state | 22 State Plan, the rest federal | Sourced | `pipeline/jurisdiction.py` | osha.gov/stateplans and /approvedstateplans |
| Federal OSHA states: inspections and rate per 1,000 establishment-years, FY2014 to FY2025 | 546 and 0.56 | Derived | `scripts/stage4_rates.py` | `stage4_rates_by_program.csv` |
| State Plan states: inspections and rate per 1,000 establishment-years, FY2014 to FY2025 | 1,414 and 2.39 | Derived | `scripts/stage4_rates.py` | `stage4_rates_by_program.csv` |
| States with a rate (20 or more inspections) | 25 of 53 | Derived | `scripts/stage4_rates.py` | `stage4_rates_by_state.csv` |
| Highest state rates | PR 19.08; OR 17.98 | Derived | `scripts/stage4_rates.py` | `stage4_rates_by_state.csv` |
| Fiscal year matched to the calendar year of the same number | matching rule | Judgment | `pipeline/analysis.py` | nine of the twelve months overlap |

## Stage 5: trend

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Federal OSHA inspections of private employers a year, FY2004 to FY2026 | 18 to 66 | Derived | `scripts/stage5_trend.py` | `stage5_trend.csv` |
| Federal OSHA rate per 1,000 establishments, FY2014 to FY2025 | 0.37 to 0.77 | Derived | `scripts/stage5_trend.py` | `stage5_trend.csv` |
| State Plan inspections of private employers a year, FY2004 to FY2026 | 87 to 160 | Derived | `scripts/stage5_trend.py` | `stage5_trend.csv` |
| State Plan rate per 1,000 establishments, FY2014 to FY2025 | 1.73 to 3.26 | Derived | `scripts/stage5_trend.py` | `stage5_trend.csv` |
| Federal inspections of private employers at sites in State Plan states (not checked row by row) | 9 | Derived | `scripts/stage5_trend.py` | `stage5_trend.csv` |
| Provisional fiscal year | FY2026 | Judgment | `pipeline/series.py` | the latest fiscal year that had ended at the pull |
| Pandemic years marked | FY2020 and FY2021 | Sourced | `pipeline/series.py` | OSHA enforcement summaries mark the same two years |

## Stage 6: what inspections found

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Inspections that took place, FY2004 to FY2026 | 3,657 | Derived | `scripts/stage6_findings.py` | `stage6_checks.csv` |
| Too recent, left out (opened on or after 2026-04-26) | 76 | Derived | `scripts/stage6_findings.py` | `stage6_checks.csv` |
| Cut-off: 210 days before the pull | 180 days to issue plus 30 to appear | Judgment | `pipeline/series.py` | the two periods are Sourced (archived FAQ); adding them is the choice |
| Federal OSHA: inspections with at least one citation | 494 of 894 (55.3%, interval 52.0% to 58.5%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_overall.csv` |
| Federal OSHA, FY2004-FY2007 | 77 of 119 (64.7%, interval 55.8% to 72.7%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| Federal OSHA, FY2008-FY2011 | 83 of 112 (74.1%, interval 65.3% to 81.3%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| Federal OSHA, FY2012-FY2015 | 103 of 176 (58.5%, interval 51.1% to 65.5%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| Federal OSHA, FY2016-FY2019 | 88 of 166 (53.0%, interval 45.4% to 60.5%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| Federal OSHA, FY2020-FY2023 | 82 of 200 (41.0%, interval 34.4% to 47.9%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| Federal OSHA, FY2024-FY2026 | 61 of 121 (50.4%, interval 41.6% to 59.2%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| Federal OSHA: citations, and the share recorded as serious | 1,386; 937 (67.6%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_types.csv` |
| Federal OSHA: most-cited standard | 1910.1200 Hazard Communication: 226 citations on 109 inspections | Derived | `scripts/stage6_findings.py` | `stage6_standards.csv` |
| Federal OSHA: citations under federal numbering | 1,386 of 1,386 (100.0%) | Derived | `scripts/stage6_findings.py` | `stage6_standards_coverage.csv` |
| Federal OSHA: first citation within 210 days of opening | 100.0% of 499 | Derived | `scripts/stage6_findings.py` | `stage6_citation_lag.csv` |
| State Plan: inspections with at least one citation | 1,699 of 2,687 (63.2%, interval 61.4% to 65.0%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_overall.csv` |
| State Plan, FY2004-FY2007 | 316 of 492 (64.2%, interval 59.9% to 68.3%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| State Plan, FY2008-FY2011 | 328 of 469 (69.9%, interval 65.6% to 73.9%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| State Plan, FY2012-FY2015 | 308 of 443 (69.5%, interval 65.1% to 73.6%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| State Plan, FY2016-FY2019 | 278 of 466 (59.7%, interval 55.1% to 64.0%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| State Plan, FY2020-FY2023 | 270 of 478 (56.5%, interval 52.0% to 60.9%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| State Plan, FY2024-FY2026 | 199 of 339 (58.7%, interval 53.4% to 63.8%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| State Plan: citations, and the share recorded as serious | 5,311; 1,852 (34.9%) | Derived | `scripts/stage6_findings.py` | `stage6_citation_types.csv` |
| State Plan: most-cited standard | 1910.1200 Hazard Communication: 551 citations on 278 inspections | Derived | `scripts/stage6_findings.py` | `stage6_standards.csv` |
| State Plan: citations under federal numbering | 2,353 of 5,311 (44.3%) | Derived | `scripts/stage6_findings.py` | `stage6_standards_coverage.csv` |
| State Plan: first citation within 210 days of opening | 99.8% of 1,728 | Derived | `scripts/stage6_findings.py` | `stage6_citation_lag.csv` |
| Titles of the cited standards | see table | Sourced | `pipeline/standards.py` | osha.gov/laws-regs/regulations/standardnumber/1910 and /1904 |
| Words in square brackets after a "General" title | added here | Judgment | `pipeline/standards.py` | name the subject of the section |
| No rate or share for a cell under 20 inspections | 20 | Judgment | `pipeline/stats.py` | the convention is Sourced (CDC WONDER: fewer than 20 is unreliable); adopting it is the choice |
| Federal OSHA inspections a year used by stage 6, every employer, FY2004 to FY2026 | 18 to 74 | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_year.csv` |
| Interval on every share | 95% Wilson score interval | Derived | `pipeline/stats.py` | `stage6_citation_share_by_year.csv` |
| Pooled periods: mechanical four-year blocks from FY2004; the last has three | period rule | Judgment | `scripts/stage6_findings.py` | the length was set once, when the script was written; no other length was tried |
| Federal OSHA, FY2020-FY2023 against FY2004-FY2007 (first period): difference in points (95% interval) | -23.7 (-34.1 to -12.4) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| Federal OSHA, FY2024-FY2026 against FY2004-FY2007 (first period): difference in points (95% interval) | -14.3 (-26.2 to -1.8) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| Federal OSHA, FY2020-FY2023 against FY2008-FY2011 (peak): difference in points (95% interval) | -33.1 (-42.9 to -21.9) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| Federal OSHA, FY2024-FY2026 against FY2008-FY2011 (peak): difference in points (95% interval) | -23.7 (-35.1 to -11.3) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| State Plan, FY2020-FY2023 against FY2004-FY2007 (first period): difference in points (95% interval) | -7.7 (-13.8 to -1.6) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| State Plan, FY2024-FY2026 against FY2004-FY2007 (first period): difference in points (95% interval) | -5.5 (-12.2 to +1.2) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| State Plan, FY2020-FY2023 against FY2008-FY2011 (peak): difference in points (95% interval) | -13.5 (-19.4 to -7.3) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| State Plan, FY2024-FY2026 against FY2008-FY2011 (peak): difference in points (95% interval) | -11.2 (-17.9 to -4.6) | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| Differences whose interval lies wholly below zero | 7 of 8 | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_differences.csv` |
| Interval on every difference | Newcombe's score interval | Derived | `pipeline/stats.py` | Newcombe 1998, Statistics in Medicine 17(8); citation checked in Crossref, paper not read; formula and worked example read in NCSS PASS documentation, chapter 216 |
| Adjustment for making several comparisons | none | Judgment | `docs/results.md` | eight differences, each with its own 95% interval |
| The peak: the period with the highest share, picked by looking at the shares | Federal OSHA FY2008-FY2011; State Plan FY2008-FY2011 | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_period.csv` |
| What the share measures | how inspections ended, not a compliance rate for stores | Judgment | `docs/results.md` | it depends on which stores are inspected and why |
| Federal OSHA: yearly shares drawn that fail the stricter NCHS standard for proportions, by that standard's own Clopper-Pearson interval | 15 of 22 (4 denominator under 30; 11 interval 0.30 wide or wider) | Derived | `pipeline/stats.py` | `stage6_citation_share_by_year.csv` |
| Federal OSHA: yearly shares drawn that rest on fewer than 20 inspections with a citation | 6 of 22 | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_year.csv` |
| State Plan: yearly shares drawn that fail the stricter NCHS standard for proportions, by that standard's own Clopper-Pearson interval | 0 of 23 | Derived | `pipeline/stats.py` | `stage6_citation_share_by_year.csv` |
| State Plan: yearly shares drawn that rest on fewer than 20 inspections with a citation | 0 of 23 | Derived | `scripts/stage6_findings.py` | `stage6_citation_share_by_year.csv` |
| The stricter standard, as read | denominator of 30 or more; Clopper-Pearson interval narrower than 0.30; if wider than 0.05, no more than 130% of the share | Sourced | `pipeline/stats.py` | Parker and others, Vital Health Stat 2(175), 2017 |

## Stage 6: a second measure, inspections with a serious, willful or repeat citation

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Federal OSHA, FY2004-FY2007 | 56 of 119 (47.1%, interval 38.3% to 56.0%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| Federal OSHA, FY2008-FY2011 | 69 of 112 (61.6%, interval 52.4% to 70.1%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| Federal OSHA, FY2012-FY2015 | 85 of 176 (48.3%, interval 41.0% to 55.6%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| Federal OSHA, FY2016-FY2019 | 65 of 166 (39.2%, interval 32.1% to 46.7%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| Federal OSHA, FY2020-FY2023 | 50 of 200 (25.0%, interval 19.5% to 31.4%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| Federal OSHA, FY2024-FY2026 | 38 of 121 (31.4%, interval 23.8% to 40.1%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| State Plan, FY2004-FY2007 | 127 of 492 (25.8%, interval 22.1% to 29.9%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| State Plan, FY2008-FY2011 | 124 of 469 (26.4%, interval 22.7% to 30.6%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| State Plan, FY2012-FY2015 | 130 of 443 (29.3%, interval 25.3% to 33.7%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| State Plan, FY2016-FY2019 | 144 of 466 (30.9%, interval 26.9% to 35.2%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| State Plan, FY2020-FY2023 | 137 of 478 (28.7%, interval 24.8% to 32.9%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| State Plan, FY2024-FY2026 | 92 of 339 (27.1%, interval 22.7% to 32.1%) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_by_period.csv` |
| Federal OSHA, FY2020-FY2023 against FY2004-FY2007 (first period): difference in points (95% interval) | -22.1 (-32.5 to -11.2) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_differences.csv` |
| Federal OSHA, FY2024-FY2026 against FY2004-FY2007 (first period): difference in points (95% interval) | -15.7 (-27.4 to -3.3) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_differences.csv` |
| Federal OSHA, FY2020-FY2023 against FY2008-FY2011 (peak): difference in points (95% interval) | -36.6 (-46.7 to -25.3) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_differences.csv` |
| Federal OSHA, FY2024-FY2026 against FY2008-FY2011 (peak): difference in points (95% interval) | -30.2 (-41.6 to -17.5) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_differences.csv` |
| State Plan, FY2020-FY2023 against FY2004-FY2007 (first period): difference in points (95% interval) | +2.8 (-2.7 to +8.4) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_differences.csv` |
| State Plan, FY2024-FY2026 against FY2004-FY2007 (first period): difference in points (95% interval) | +1.3 (-4.7 to +7.5) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_differences.csv` |
| State Plan, FY2020-FY2023 against FY2008-FY2011 (second period): difference in points (95% interval) | +2.2 (-3.5 to +7.9) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_differences.csv` |
| State Plan, FY2024-FY2026 against FY2008-FY2011 (second period): difference in points (95% interval) | +0.7 (-5.4 to +6.9) | Derived | `scripts/stage6_findings.py` | `stage6_graver_share_differences.csv` |
| Which citation types count | serious, willful, repeat (viol_type S, W, R) | Judgment | `scripts/stage6_findings.py` | the types are Sourced (violation table); grouping them is the choice |

## Stage 6: sensitivity of the headline

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Check 0, As published: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -23.7 (-34.1 to -12.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 0, As published: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -14.3 (-26.2 to -1.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 0, As published: State Plan, FY2020-FY2023 against FY2004-FY2007 | -7.7 (-13.8 to -1.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 0, As published: State Plan, FY2024-FY2026 against FY2004-FY2007 | -5.5 (-12.2 to +1.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 1, Without FY2020 and FY2021: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -20.4 (-31.9 to -8.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 1, Without FY2020 and FY2021: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -14.3 (-26.2 to -1.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 1, Without FY2020 and FY2021: State Plan, FY2020-FY2023 against FY2004-FY2007 | +0.8 (-7.4 to +8.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 1, Without FY2020 and FY2021: State Plan, FY2024-FY2026 against FY2004-FY2007 | -5.5 (-12.2 to +1.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 2, Without Puerto Rico: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -23.7 (-34.1 to -12.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 2, Without Puerto Rico: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -14.3 (-26.2 to -1.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 2, Without Puerto Rico: State Plan, FY2020-FY2023 against FY2004-FY2007 | -4.8 (-11.1 to +1.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 2, Without Puerto Rico: State Plan, FY2024-FY2026 against FY2004-FY2007 | -5.7 (-12.5 to +1.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 3, Counting No Inspection records: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -15.2 (-25.4 to -4.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 3, Counting No Inspection records: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -7.7 (-19.2 to +4.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 3, Counting No Inspection records: State Plan, FY2020-FY2023 against FY2004-FY2007 | -3.6 (-9.5 to +2.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 3, Counting No Inspection records: State Plan, FY2024-FY2026 against FY2004-FY2007 | -0.8 (-7.3 to +5.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4a, 2-year blocks: Federal OSHA, FY2024-FY2025 against FY2004-FY2005 | -20.9 (-34.9 to -4.9) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4a, 2-year blocks: Federal OSHA, FY2026-FY2026 against FY2004-FY2005 | -24.1 (-45.2 to -1.0) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4a, 2-year blocks: State Plan, FY2024-FY2025 against FY2004-FY2005 | -7.3 (-15.6 to +1.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4a, 2-year blocks: State Plan, FY2026-FY2026 against FY2004-FY2005 | -14.7 (-27.6 to -1.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4b, 3-year blocks: Federal OSHA, FY2022-FY2024 against FY2004-FY2006 | -21.8 (-32.9 to -9.5) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4b, 3-year blocks: Federal OSHA, FY2025-FY2026 against FY2004-FY2006 | -24.8 (-38.7 to -9.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4b, 3-year blocks: State Plan, FY2022-FY2024 against FY2004-FY2006 | -1.6 (-8.9 to +5.7) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4b, 3-year blocks: State Plan, FY2025-FY2026 against FY2004-FY2006 | -6.5 (-14.6 to +1.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4c, 5-year blocks: Federal OSHA, FY2019-FY2023 against FY2004-FY2008 | -23.5 (-33.1 to -13.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4c, 5-year blocks: Federal OSHA, FY2024-FY2026 against FY2004-FY2008 | -15.3 (-26.8 to -3.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4c, 5-year blocks: State Plan, FY2019-FY2023 against FY2004-FY2008 | -11.4 (-16.8 to -5.9) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4c, 5-year blocks: State Plan, FY2024-FY2026 against FY2004-FY2008 | -5.9 (-12.4 to +0.5) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4d, 6-year blocks: Federal OSHA, FY2016-FY2021 against FY2004-FY2009 | -19.6 (-28.7 to -9.9) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4d, 6-year blocks: Federal OSHA, FY2022-FY2026 against FY2004-FY2009 | -20.0 (-29.0 to -10.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4d, 6-year blocks: State Plan, FY2016-FY2021 against FY2004-FY2009 | -10.1 (-15.0 to -5.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 4d, 6-year blocks: State Plan, FY2022-FY2026 against FY2004-FY2009 | -5.4 (-10.9 to -0.0) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 5a, Code 445120 alone: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -39.5 (-56.5 to -17.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 5a, Code 445120 alone: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -16.1 (-38.1 to +8.9) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 5a, Code 445120 alone: State Plan, FY2020-FY2023 against FY2004-FY2007 | +5.1 (-6.2 to +16.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 5a, Code 445120 alone: State Plan, FY2024-FY2026 against FY2004-FY2007 | +14.2 (+2.4 to +25.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 5b, Code 447110 alone: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -15.8 (-28.3 to -2.5) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 5b, Code 447110 alone: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -14.0 (-27.6 to +0.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 5b, Code 447110 alone: State Plan, FY2020-FY2023 against FY2004-FY2007 | -13.9 (-21.0 to -6.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 5b, Code 447110 alone: State Plan, FY2024-FY2026 against FY2004-FY2007 | -15.4 (-23.5 to -7.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6a, Without truck stops and travel centers: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -23.5 (-34.3 to -11.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6a, Without truck stops and travel centers: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -14.7 (-27.0 to -1.7) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6a, Without truck stops and travel centers: State Plan, FY2020-FY2023 against FY2004-FY2007 | -6.1 (-12.4 to +0.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6a, Without truck stops and travel centers: State Plan, FY2024-FY2026 against FY2004-FY2007 | -0.4 (-7.4 to +6.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6b, Without dollar stores and pharmacies: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -23.8 (-34.4 to -12.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6b, Without dollar stores and pharmacies: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -13.4 (-25.4 to -0.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6b, Without dollar stores and pharmacies: State Plan, FY2020-FY2023 against FY2004-FY2007 | -7.9 (-14.0 to -1.7) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6b, Without dollar stores and pharmacies: State Plan, FY2024-FY2026 against FY2004-FY2007 | -5.0 (-11.7 to +1.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6c, Without warehouses, distribution centers and corporate offices: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -23.5 (-33.9 to -12.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6c, Without warehouses, distribution centers and corporate offices: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -14.3 (-26.2 to -1.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6c, Without warehouses, distribution centers and corporate offices: State Plan, FY2020-FY2023 against FY2004-FY2007 | -7.8 (-13.9 to -1.7) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6c, Without warehouses, distribution centers and corporate offices: State Plan, FY2024-FY2026 against FY2004-FY2007 | -5.6 (-12.4 to +1.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6d, Without all three groups of names: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -23.2 (-34.2 to -11.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6d, Without all three groups of names: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -13.7 (-26.2 to -0.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6d, Without all three groups of names: State Plan, FY2020-FY2023 against FY2004-FY2007 | -6.4 (-12.6 to -0.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Check 6d, Without all three groups of names: State Plan, FY2024-FY2026 against FY2004-FY2007 | +0.2 (-6.8 to +7.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity.csv` |
| Federal OSHA, block before the last against the first: checks in which the interval lies wholly below zero | 14 of 14 | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity_summary.csv` |
| Federal OSHA, last block against the first: checks in which the interval lies wholly below zero | 11 of 14 (not in 3, 5a, 5b) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity_summary.csv` |
| State Plan, block before the last against the first: checks in which the interval lies wholly below zero | 7 of 14 (not in 1, 2, 3, 4a, 4b, 5a, 6a) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity_summary.csv` |
| State Plan, last block against the first: checks in which the interval lies wholly below zero | 3 of 14 (not in 0, 1, 2, 3, 4b, 4c, 5a, 6a, 6b, 6c, 6d) | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity_summary.csv` |

## Stage 6: sensitivity of the second measure

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Check 0, As published: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -22.1 (-32.5 to -11.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 0, As published: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -15.7 (-27.4 to -3.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 0, As published: State Plan, FY2020-FY2023 against FY2004-FY2007 | +2.8 (-2.7 to +8.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 0, As published: State Plan, FY2024-FY2026 against FY2004-FY2007 | +1.3 (-4.7 to +7.5) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 1, Without FY2020 and FY2021: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -17.3 (-28.7 to -5.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 1, Without FY2020 and FY2021: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -15.7 (-27.4 to -3.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 1, Without FY2020 and FY2021: State Plan, FY2020-FY2023 against FY2004-FY2007 | +1.6 (-5.6 to +9.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 1, Without FY2020 and FY2021: State Plan, FY2024-FY2026 against FY2004-FY2007 | +1.3 (-4.7 to +7.5) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 2, Without Puerto Rico: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -22.1 (-32.5 to -11.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 2, Without Puerto Rico: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -15.7 (-27.4 to -3.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 2, Without Puerto Rico: State Plan, FY2020-FY2023 against FY2004-FY2007 | +3.8 (-2.0 to +9.7) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 2, Without Puerto Rico: State Plan, FY2024-FY2026 against FY2004-FY2007 | +1.0 (-5.1 to +7.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 3, Counting No Inspection records: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -15.6 (-25.4 to -5.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 3, Counting No Inspection records: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -10.4 (-21.3 to +0.9) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 3, Counting No Inspection records: State Plan, FY2020-FY2023 against FY2004-FY2007 | +4.1 (-1.0 to +9.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 3, Counting No Inspection records: State Plan, FY2024-FY2026 against FY2004-FY2007 | +3.0 (-2.5 to +8.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4a, 2-year blocks: Federal OSHA, FY2024-FY2025 against FY2004-FY2005 | -15.7 (-31.0 to +0.0) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4a, 2-year blocks: Federal OSHA, FY2026-FY2026 against FY2004-FY2005 | -16.9 (-36.5 to +7.0) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4a, 2-year blocks: State Plan, FY2024-FY2025 against FY2004-FY2005 | -3.2 (-11.2 to +4.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4a, 2-year blocks: State Plan, FY2026-FY2026 against FY2004-FY2005 | -5.0 (-15.8 to +7.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4b, 3-year blocks: Federal OSHA, FY2022-FY2024 against FY2004-FY2006 | -19.6 (-31.4 to -7.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4b, 3-year blocks: Federal OSHA, FY2025-FY2026 against FY2004-FY2006 | -21.0 (-34.6 to -5.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4b, 3-year blocks: State Plan, FY2022-FY2024 against FY2004-FY2006 | -2.4 (-9.1 to +4.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4b, 3-year blocks: State Plan, FY2025-FY2026 against FY2004-FY2006 | +2.7 (-4.8 to +10.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4c, 5-year blocks: Federal OSHA, FY2019-FY2023 against FY2004-FY2008 | -21.4 (-31.2 to -11.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4c, 5-year blocks: Federal OSHA, FY2024-FY2026 against FY2004-FY2008 | -16.0 (-27.3 to -4.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4c, 5-year blocks: State Plan, FY2019-FY2023 against FY2004-FY2008 | +2.6 (-2.4 to +7.5) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4c, 5-year blocks: State Plan, FY2024-FY2026 against FY2004-FY2008 | +1.2 (-4.6 to +7.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4d, 6-year blocks: Federal OSHA, FY2016-FY2021 against FY2004-FY2009 | -18.5 (-27.8 to -8.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4d, 6-year blocks: Federal OSHA, FY2022-FY2026 against FY2004-FY2009 | -20.3 (-29.5 to -10.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4d, 6-year blocks: State Plan, FY2016-FY2021 against FY2004-FY2009 | +3.3 (-1.3 to +7.9) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 4d, 6-year blocks: State Plan, FY2022-FY2026 against FY2004-FY2009 | +0.2 (-4.7 to +5.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 5a, Code 445120 alone: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -18.2 (-38.7 to +1.0) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 5a, Code 445120 alone: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -10.3 (-33.1 to +13.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 5a, Code 445120 alone: State Plan, FY2020-FY2023 against FY2004-FY2007 | +14.3 (+4.9 to +23.7) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 5a, Code 445120 alone: State Plan, FY2024-FY2026 against FY2004-FY2007 | +11.9 (+2.3 to +21.8) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 5b, Code 447110 alone: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -21.7 (-33.9 to -8.7) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 5b, Code 447110 alone: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -16.9 (-30.2 to -2.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 5b, Code 447110 alone: State Plan, FY2020-FY2023 against FY2004-FY2007 | -2.7 (-9.6 to +4.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 5b, Code 447110 alone: State Plan, FY2024-FY2026 against FY2004-FY2007 | -3.9 (-11.4 to +4.0) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6a, Without truck stops and travel centers: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -20.6 (-31.6 to -9.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6a, Without truck stops and travel centers: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -14.4 (-26.8 to -1.5) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6a, Without truck stops and travel centers: State Plan, FY2020-FY2023 against FY2004-FY2007 | +5.0 (-0.6 to +10.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6a, Without truck stops and travel centers: State Plan, FY2024-FY2026 against FY2004-FY2007 | +5.0 (-1.3 to +11.4) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6b, Without dollar stores and pharmacies: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -23.3 (-33.8 to -12.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6b, Without dollar stores and pharmacies: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -15.4 (-27.2 to -3.0) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6b, Without dollar stores and pharmacies: State Plan, FY2020-FY2023 against FY2004-FY2007 | +2.5 (-3.1 to +8.0) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6b, Without dollar stores and pharmacies: State Plan, FY2024-FY2026 against FY2004-FY2007 | +1.8 (-4.2 to +8.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6c, Without warehouses, distribution centers and corporate offices: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -21.9 (-32.4 to -11.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6c, Without warehouses, distribution centers and corporate offices: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -15.7 (-27.4 to -3.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6c, Without warehouses, distribution centers and corporate offices: State Plan, FY2020-FY2023 against FY2004-FY2007 | +2.7 (-2.9 to +8.3) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6c, Without warehouses, distribution centers and corporate offices: State Plan, FY2024-FY2026 against FY2004-FY2007 | +1.4 (-4.6 to +7.6) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6d, Without all three groups of names: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | -21.6 (-32.8 to -9.9) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6d, Without all three groups of names: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | -14.1 (-26.6 to -1.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6d, Without all three groups of names: State Plan, FY2020-FY2023 against FY2004-FY2007 | +4.5 (-1.2 to +10.1) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Check 6d, Without all three groups of names: State Plan, FY2024-FY2026 against FY2004-FY2007 | +5.7 (-0.6 to +12.2) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity.csv` |
| Federal OSHA, block before the last against the first: checks in which the interval lies wholly below zero | 12 of 14 (not in 4a, 5a) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity_summary.csv` |
| Federal OSHA, last block against the first: checks in which the interval lies wholly below zero | 11 of 14 (not in 3, 4a, 5a) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity_summary.csv` |
| State Plan, block before the last against the first: checks in which the interval lies wholly below zero | 0 of 14 (not in 0, 1, 2, 3, 4a, 4b, 4c, 4d, 5a, 5b, 6a, 6b, 6c, 6d) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity_summary.csv` |
| State Plan, last block against the first: checks in which the interval lies wholly below zero | 0 of 14 (not in 0, 1, 2, 3, 4a, 4b, 4c, 4d, 5a, 5b, 6a, 6b, 6c, 6d) | Derived | `scripts/stage6_sensitivity.py` | `stage6_graver_sensitivity_summary.csv` |
| When these checks were run | after the first table was read; same list and rule | Judgment | `scripts/stage6_sensitivity.py` | the script's note |

## Stage 6: sensitivity of the headline

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| The list of checks and the reading rule | written and committed before any was run | Judgment | `scripts/stage6_sensitivity.py` | the script's note |
| Name patterns for truck stops, dollar stores and pharmacies, warehouses and offices | patterns | Judgment | `pipeline/name_groups.py` | written from names only; not checked by hand; not published |
| Truck stops and travel centers: records in scope; inspections used by stage 6; records under excluded code 447190 | 199 of 3,991; 181 of 3,581; 102 | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity_name_groups.csv` |
| Dollar stores and pharmacies: records in scope; inspections used by stage 6; records under excluded code 447190 | 51 of 3,991; 48 of 3,581; 0 | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity_name_groups.csv` |
| Warehouses, distribution centers and corporate offices: records in scope; inspections used by stage 6; records under excluded code 447190 | 10 of 3,991; 8 of 3,581; 0 | Derived | `scripts/stage6_sensitivity.py` | `stage6_sensitivity_name_groups.csv` |
| Federal OSHA: records marked No Inspection as a share of store records, by period | 16.2%; 24.3%; 9.7%; 6.7%; 4.8%; 7.6% | Derived | `scripts/stage6_sensitivity.py` | `stage6_no_inspection_share.csv` |
| State Plan: records marked No Inspection as a share of store records, by period | 12.8%; 6.2%; 7.1%; 5.1%; 7.2%; 5.8% | Derived | `scripts/stage6_sensitivity.py` | `stage6_no_inspection_share.csv` |

## Stage 6: one program in one year, and what State Plans holds

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Puerto Rico, FY2019: inspections, of the State Plan inspections that year; with a citation | 82 of 161; 24 | Derived | `scripts/stage6_findings.py` | `stage6_one_program_year.csv` |
| Of those: recorded as Planned; under code 447110; private employers | 78; 82; 81 | Derived | `scripts/stage6_by_type.py` | `stage6_one_program_year_detail.csv` |
| Puerto Rico's share of State Plan inspections, by period | 0.8%; 3.4%; 2.5%; 21.0%; 14.0%; 3.5% | Derived | `scripts/stage6_findings.py` | `stage6_one_program_year.csv` |
| Puerto Rico in stage 4 (private employers, FY2014 to FY2025): inspections in FY2019, of all its inspections | 81 of 179 | Derived | `scripts/stage4_rates.py` | `stage4_one_state_year.csv` |
| State Plan states with an inspection used by stage 6 | 23 | Derived | `scripts/stage6_findings.py` | `stage6_standards_by_state.csv` |
| The three with the most inspections (OR, WA, CA): inspections, and share of all State Plan inspections | 643; 541; 267; 54.0% | Derived | `scripts/stage6_findings.py` | `stage6_standards_by_state.csv` |
| Their citations under a state's own numbering | 2,610 of 3,147 (82.9%) | Derived | `scripts/stage6_findings.py` | `stage6_standards_by_state.csv` |
| State Plans that cover private employers | 22 | Sourced | `pipeline/jurisdiction.py` | osha.gov/stateplans |

## Stage 6: check by type of inspection

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Inspections used by stage 6 that have a type from the type pull | 3,581 of 3,581 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_coverage.csv` |
| Federal OSHA: inspections that followed a complaint, a referral or a fatality or catastrophe | 689 of 894 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| State Plan: inspections that followed a complaint, a referral or a fatality or catastrophe | 1,629 of 2,687 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| The portal's names for the inspection-type codes | see table | Sourced | `pipeline/reconcile.py` | portal metadata, listed in docs/sources.md |
| Recorded codes grouped into OSHA's five published categories | mapping | Judgment | `pipeline/reconcile.py` | the categories are Sourced (enforcement summaries); the mapping is the choice |
| Split of a change into a within-type part and a mix part | Kitagawa's decomposition | Derived | `scripts/stage6_by_type.py` | Kitagawa 1955, doi 10.1080/01621459.1955.10501299; citation checked in Crossref, paper not read |
| Federal OSHA, FY2004-FY2007 to FY2020-FY2023: change in the share, the part within types, the part from the mix (points) | -23.7 = -24.0 and +0.3 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| Federal OSHA, FY2004-FY2007 to FY2024-FY2026: change in the share, the part within types, the part from the mix (points) | -14.3 = -17.5 and +3.2 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| Federal OSHA, FY2008-FY2011 to FY2020-FY2023: change in the share, the part within types, the part from the mix (points) | -33.1 = -30.0 and -3.1 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| Federal OSHA, FY2008-FY2011 to FY2024-FY2026: change in the share, the part within types, the part from the mix (points) | -23.7 = -26.3 and +2.6 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| State Plan, FY2004-FY2007 to FY2020-FY2023: change in the share, the part within types, the part from the mix (points) | -7.7 = -7.6 and -0.1 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| State Plan, FY2004-FY2007 to FY2024-FY2026: change in the share, the part within types, the part from the mix (points) | -5.5 = -5.0 and -0.5 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| State Plan, FY2008-FY2011 to FY2020-FY2023: change in the share, the part within types, the part from the mix (points) | -13.5 = -12.4 and -1.1 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| State Plan, FY2008-FY2011 to FY2024-FY2026: change in the share, the part within types, the part from the mix (points) | -11.2 = -7.9 and -3.3 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| Across the eight comparisons: smallest within-type part as a share of the change; largest part from the mix (points) | 71%; 3.3 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type_decomposition.csv` |
| Federal OSHA: type-and-period cells with a share (20 or more inspections) | 16 of 30 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| Federal OSHA, Complaints: share with a citation by period (count of inspections) | 63.3% (79); 70.2% (57); 65.5% (87); 53.5% (71); 44.7% (94); 45.5% (66) | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| Federal OSHA, Complaints: share of the period's inspections, first and last period | 66.4% and 54.5% | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| Federal OSHA, Programmed: share with a citation by period (count of inspections) | no share (8); 89.7% (29); 67.9% (28); no share (18); no share (19); no share (6) | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| Federal OSHA, Programmed: share of the period's inspections, first and last period | 6.7% and 5.0% | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| State Plan: type-and-period cells with a share (20 or more inspections) | 26 of 30 | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| State Plan, Complaints: share with a citation by period (count of inspections) | 67.5% (166); 62.0% (171); 67.3% (153); 72.8% (162); 57.0% (230); 55.9% (195) | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| State Plan, Complaints: share of the period's inspections, first and last period | 33.7% and 57.5% | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| State Plan, Programmed: share with a citation by period (count of inspections) | 71.0% (210); 83.2% (185); 80.0% (175); 53.5% (185); 59.3% (86); 64.3% (42) | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |
| State Plan, Programmed: share of the period's inspections, first and last period | 42.7% and 12.4% | Derived | `scripts/stage6_by_type.py` | `stage6_by_type.csv` |

## Stage 6: the split by recorded scope of inspection (a caveat on the check by type)

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Federal OSHA, FY2004-FY2007 to FY2020-FY2023: change in the share, the part within scopes, the part from the mix of scopes (points) | -23.7 = -23.8 and +0.1 | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_decomposition.csv` |
| Federal OSHA, FY2004-FY2007 to FY2024-FY2026: change in the share, the part within scopes, the part from the mix of scopes (points) | -14.3 = -14.4 and +0.1 | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_decomposition.csv` |
| Federal OSHA, FY2008-FY2011 to FY2020-FY2023: change in the share, the part within scopes, the part from the mix of scopes (points) | -33.1 = -32.9 and -0.2 | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_decomposition.csv` |
| Federal OSHA, FY2008-FY2011 to FY2024-FY2026: change in the share, the part within scopes, the part from the mix of scopes (points) | -23.7 = -23.8 and +0.1 | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_decomposition.csv` |
| State Plan, FY2004-FY2007 to FY2020-FY2023: change in the share, the part within scopes, the part from the mix of scopes (points) | -7.7 = -2.4 and -5.4 | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_decomposition.csv` |
| State Plan, FY2004-FY2007 to FY2024-FY2026: change in the share, the part within scopes, the part from the mix of scopes (points) | -5.5 = -2.7 and -2.8 | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_decomposition.csv` |
| State Plan, FY2008-FY2011 to FY2020-FY2023: change in the share, the part within scopes, the part from the mix of scopes (points) | -13.5 = -8.0 and -5.4 | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_decomposition.csv` |
| State Plan, FY2008-FY2011 to FY2024-FY2026: change in the share, the part within scopes, the part from the mix of scopes (points) | -11.2 = -7.8 and -3.4 | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_decomposition.csv` |
| Federal OSHA: share with a citation, complete and partial inspections, all years (count of inspections) | Complete 59.1% (110); Partial 54.6% (782) | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope.csv` |
| State Plan: share with a citation, complete and partial inspections, all years (count of inspections) | Complete 72.4% (920); Partial 58.7% (1,758) | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope.csv` |
| All State Plans: complete inspections as a share of inspections, by period | 48.6%; 41.4%; 42.4%; 38.4%; 16.5%; 12.1% | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_complete_share.csv` |
| OR: complete inspections as a share of inspections, by period | 68.5%; 57.8%; 73.2%; 53.6%; 1.5%; 28.4% | Derived | `scripts/stage6_by_type.py` | `stage6_by_scope_complete_share.csv` |
| The portal's names for the scope codes | A Complete, B Partial, C Records | Sourced | `scripts/stage6_by_type.py` | portal metadata, listed in docs/sources.md |
| Reading of the scope split | a caveat, not a second finding | Judgment | `docs/results.md` | scope can be set by what the inspector finds, so it is partly a result of the inspection |

## Stage 7: how long the first citation takes

| Figure | Value | Grade | Script | Table or source |
|---|---|---|---|---|
| Federal OSHA, FY2004-FY2007: median wait (cited inspections) | 30 days (77) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| Federal OSHA, FY2008-FY2011: median wait (cited inspections) | 33 days (83) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| Federal OSHA, FY2012-FY2015: median wait (cited inspections) | 37 days (103) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| Federal OSHA, FY2016-FY2019: median wait (cited inspections) | 50 days (88) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| Federal OSHA, FY2020-FY2023: median wait (cited inspections) | 63.5 days (82) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| Federal OSHA, FY2024-FY2026 (provisional): median wait (cited inspections) | 84.5 days (66) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| State Plan, FY2004-FY2007: median wait (cited inspections) | 33 days (316) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| State Plan, FY2008-FY2011: median wait (cited inspections) | 24 days (328) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| State Plan, FY2012-FY2015: median wait (cited inspections) | 30 days (308) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| State Plan, FY2016-FY2019: median wait (cited inspections) | 49 days (278) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| State Plan, FY2020-FY2023: median wait (cited inspections) | 57 days (270) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| State Plan, FY2024-FY2026 (provisional): median wait (cited inspections) | 59 days (228) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_period.csv` |
| Federal OSHA, FY2024-FY2026: cited inspections opened on or after 2026-04-26; median wait without them (cited inspections) | 5; 85 days (61) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_last_period.csv` |
| State Plan, FY2024-FY2026: cited inspections opened on or after 2026-04-26; median wait without them (cited inspections) | 29; 62 days (199) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_last_period.csv` |
| Federal OSHA, FY2004-FY2007: all inspections; first cited within 30 days; first cited after day 60 | 119; 39 (32.8%); 17 (14.3%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| Federal OSHA, FY2008-FY2011: all inspections; first cited within 30 days; first cited after day 60 | 112; 40 (35.7%); 26 (23.2%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| Federal OSHA, FY2012-FY2015: all inspections; first cited within 30 days; first cited after day 60 | 176; 42 (23.9%); 38 (21.6%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| Federal OSHA, FY2016-FY2019: all inspections; first cited within 30 days; first cited after day 60 | 166; 36 (21.7%); 40 (24.1%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| Federal OSHA, FY2020-FY2023: all inspections; first cited within 30 days; first cited after day 60 | 200; 13 (6.5%); 44 (22.0%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| Federal OSHA, FY2024-FY2026 (provisional): all inspections; first cited within 30 days; first cited after day 60 | 137; 8 (5.8%); 46 (33.6%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| State Plan, FY2004-FY2007: all inspections; first cited within 30 days; first cited after day 60 | 492; 151 (30.7%); 75 (15.2%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| State Plan, FY2008-FY2011: all inspections; first cited within 30 days; first cited after day 60 | 469; 212 (45.2%); 50 (10.7%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| State Plan, FY2012-FY2015: all inspections; first cited within 30 days; first cited after day 60 | 443; 155 (35.0%); 74 (16.7%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| State Plan, FY2016-FY2019: all inspections; first cited within 30 days; first cited after day 60 | 466; 76 (16.3%); 111 (23.8%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| State Plan, FY2020-FY2023: all inspections; first cited within 30 days; first cited after day 60 | 478; 53 (11.1%); 130 (27.2%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| State Plan, FY2024-FY2026 (provisional): all inspections; first cited within 30 days; first cited after day 60 | 399; 44 (11.0%); 112 (28.1%) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_by_length.csv` |
| Federal OSHA, every cited inspection: 95% range of the change, FY2020-FY2023 against FY2004-FY2007, drawn by inspection; drawn by office (offices) | +17.5 to +67.0 days; +9.0 to +82.0 days (61) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_range_by_office.csv` |
| State Plan, every cited inspection: 95% range of the change, FY2020-FY2023 against FY2004-FY2007, drawn by inspection; drawn by office (offices) | +17.5 to +34.0 days; +12.0 to +43.5 days (76) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_range_by_office.csv` |
| Federal OSHA, Every cited inspection: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +33.5 days (+17.5 to +67.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| Federal OSHA, Private employers: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +38.0 days (+23.0 to +76.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| Federal OSHA, Without FY2020 and FY2021: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +34.5 days (+18.0 to +69.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| Federal OSHA, Complaint: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +40.5 days (+20.0 to +93.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| State Plan, Every cited inspection: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +24.0 days (+17.5 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| State Plan, Without FY2020 and FY2021: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +22.0 days (+15.0 to +32.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| State Plan, Complaint: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +22.0 days (+13.5 to +32.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| State Plan, Referral: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +1.5 days (-26.5 to +23.0); does not hold | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| State Plan, Planned: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +16.5 days (+7.0 to +56.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| State Plan, CA: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +37.0 days (-43.0 to +92.0); does not hold | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| State Plan, OR: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +34.0 days (+25.0 to +50.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| State Plan, WA: change in the median wait, FY2020-FY2023 against FY2004-FY2007 (95% range) | +0.0 days (-6.0 to +7.0); does not hold | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_cuts.csv` |
| Way 0, As published: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +33.5 days (+17.5 to +67.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 0, As published: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +54.5 days (+34.0 to +86.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 0, As published: State Plan, FY2020-FY2023 against FY2004-FY2007 | +24.0 days (+17.5 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 0, As published: State Plan, FY2024-FY2026 against FY2004-FY2007 | +26.0 days (+18.5 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 1, Without FY2020 and FY2021: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +34.5 days (+18.0 to +69.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 1, Without FY2020 and FY2021: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +54.5 days (+34.0 to +86.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 1, Without FY2020 and FY2021: State Plan, FY2020-FY2023 against FY2004-FY2007 | +22.0 days (+15.0 to +32.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 1, Without FY2020 and FY2021: State Plan, FY2024-FY2026 against FY2004-FY2007 | +26.0 days (+18.5 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 2, Without Puerto Rico: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +33.5 days (+17.5 to +67.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 2, Without Puerto Rico: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +54.5 days (+34.0 to +86.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 2, Without Puerto Rico: State Plan, FY2020-FY2023 against FY2004-FY2007 | +20.5 days (+15.0 to +30.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 2, Without Puerto Rico: State Plan, FY2024-FY2026 against FY2004-FY2007 | +23.0 days (+17.0 to +33.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 3, Counting No Inspection records: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +33.5 days (+17.5 to +67.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 3, Counting No Inspection records: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +54.5 days (+34.0 to +86.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 3, Counting No Inspection records: State Plan, FY2020-FY2023 against FY2004-FY2007 | +24.0 days (+17.5 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 3, Counting No Inspection records: State Plan, FY2024-FY2026 against FY2004-FY2007 | +26.0 days (+18.5 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4a, 2-year blocks: Federal OSHA, FY2024-FY2025 against FY2004-FY2005 | +47.5 days (+23.5 to +76.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4a, 2-year blocks: Federal OSHA, FY2026-FY2026 against FY2004-FY2005 | no change shown (41 and 16 inspections) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4a, 2-year blocks: State Plan, FY2024-FY2025 against FY2004-FY2005 | +31.5 days (+20.5 to +39.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4a, 2-year blocks: State Plan, FY2026-FY2026 against FY2004-FY2005 | +25.0 days (+14.5 to +37.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4b, 3-year blocks: Federal OSHA, FY2022-FY2024 against FY2004-FY2006 | +40.0 days (+26.0 to +64.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4b, 3-year blocks: Federal OSHA, FY2025-FY2026 against FY2004-FY2006 | +57.0 days (+23.0 to +100.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4b, 3-year blocks: State Plan, FY2022-FY2024 against FY2004-FY2006 | +25.0 days (+17.0 to +35.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4b, 3-year blocks: State Plan, FY2025-FY2026 against FY2004-FY2006 | +26.0 days (+19.0 to +36.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4c, 5-year blocks: Federal OSHA, FY2019-FY2023 against FY2004-FY2008 | +32.0 days (+14.5 to +46.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4c, 5-year blocks: Federal OSHA, FY2024-FY2026 against FY2004-FY2008 | +55.5 days (+36.0 to +87.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4c, 5-year blocks: State Plan, FY2019-FY2023 against FY2004-FY2008 | +27.0 days (+20.0 to +35.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4c, 5-year blocks: State Plan, FY2024-FY2026 against FY2004-FY2008 | +29.0 days (+21.0 to +36.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4d, 6-year blocks: Federal OSHA, FY2016-FY2021 against FY2004-FY2009 | +24.5 days (+0.5 to +42.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4d, 6-year blocks: Federal OSHA, FY2022-FY2026 against FY2004-FY2009 | +46.5 days (+32.0 to +67.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4d, 6-year blocks: State Plan, FY2016-FY2021 against FY2004-FY2009 | +23.0 days (+15.5 to +28.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 4d, 6-year blocks: State Plan, FY2022-FY2026 against FY2004-FY2009 | +29.0 days (+23.0 to +35.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 5a, Code 445120 alone: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | no change shown (18 and 22 inspections) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 5a, Code 445120 alone: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | no change shown (18 and 21 inspections) | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 5a, Code 445120 alone: State Plan, FY2020-FY2023 against FY2004-FY2007 | +24.0 days (+5.5 to +35.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 5a, Code 445120 alone: State Plan, FY2024-FY2026 against FY2004-FY2007 | +24.0 days (+10.0 to +43.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 5b, Code 447110 alone: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +28.5 days (+4.5 to +42.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 5b, Code 447110 alone: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +58.0 days (+33.0 to +101.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 5b, Code 447110 alone: State Plan, FY2020-FY2023 against FY2004-FY2007 | +25.5 days (+17.0 to +38.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 5b, Code 447110 alone: State Plan, FY2024-FY2026 against FY2004-FY2007 | +26.5 days (+16.0 to +36.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6a, Without truck stops and travel centers: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +36.5 days (+16.0 to +63.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6a, Without truck stops and travel centers: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +57.5 days (+34.5 to +87.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6a, Without truck stops and travel centers: State Plan, FY2020-FY2023 against FY2004-FY2007 | +22.0 days (+17.0 to +33.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6a, Without truck stops and travel centers: State Plan, FY2024-FY2026 against FY2004-FY2007 | +25.0 days (+18.0 to +33.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6b, Without dollar stores and pharmacies: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +30.5 days (+7.5 to +48.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6b, Without dollar stores and pharmacies: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +54.0 days (+34.0 to +85.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6b, Without dollar stores and pharmacies: State Plan, FY2020-FY2023 against FY2004-FY2007 | +24.0 days (+17.0 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6b, Without dollar stores and pharmacies: State Plan, FY2024-FY2026 against FY2004-FY2007 | +26.0 days (+18.0 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6c, Without warehouses, distribution centers and corporate offices: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +33.5 days (+17.5 to +67.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6c, Without warehouses, distribution centers and corporate offices: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +54.5 days (+34.0 to +86.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6c, Without warehouses, distribution centers and corporate offices: State Plan, FY2020-FY2023 against FY2004-FY2007 | +24.0 days (+17.0 to +33.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6c, Without warehouses, distribution centers and corporate offices: State Plan, FY2024-FY2026 against FY2004-FY2007 | +25.0 days (+18.5 to +34.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6d, Without all three groups of names: Federal OSHA, FY2020-FY2023 against FY2004-FY2007 | +33.0 days (+6.5 to +46.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6d, Without all three groups of names: Federal OSHA, FY2024-FY2026 against FY2004-FY2007 | +56.0 days (+34.0 to +81.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6d, Without all three groups of names: State Plan, FY2020-FY2023 against FY2004-FY2007 | +22.0 days (+16.0 to +32.5); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Way 6d, Without all three groups of names: State Plan, FY2024-FY2026 against FY2004-FY2007 | +24.0 days (+17.0 to +33.0); holds | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways.csv` |
| Federal OSHA, block before the last against the first: ways in which the rise holds, of those that show a change; different sets of inspections, and among the ways that show a change | 13 of 13; 11, 10 | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways_summary.csv` |
| Federal OSHA, last block against the first: ways in which the rise holds, of those that show a change; different sets of inspections, and among the ways that show a change | 12 of 12; 10, 8 | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways_summary.csv` |
| State Plan, block before the last against the first: ways in which the rise holds, of those that show a change; different sets of inspections, and among the ways that show a change | 14 of 14; 13, 13 | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways_summary.csv` |
| State Plan, last block against the first: ways in which the rise holds, of those that show a change; different sets of inspections, and among the ways that show a change | 14 of 14; 12, 12 | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_fourteen_ways_summary.csv` |
| Federal OSHA: first citations in days 167 to 184 after the opening; in days 149 to 166; all cited inspections | 44; 18; 499 | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_near_six_months.csv` |
| State Plan: first citations in days 167 to 184 after the opening; in days 149 to 166; all cited inspections | 65; 43; 1,728 | Derived | `scripts/stage7_store_hours.py` | `stage7_wait_near_six_months.csv` |
| Federal OSHA: inspections by weekday of opening | Monday 104; Tuesday 205; Wednesday 218; Thursday 226; Friday 150; Saturday 5; Sunday 2 | Derived | `scripts/stage7_store_hours.py` | `stage7_weekday.csv` |
| State Plan: inspections by weekday of opening | Monday 414; Tuesday 628; Wednesday 625; Thursday 623; Friday 451; Saturday 3; Sunday 3 | Derived | `scripts/stage7_store_hours.py` | `stage7_weekday.csv` |
| Federal OSHA, FY2014-FY2025: store-years for each inspection of a private employer | 1,781 (972,557 / 546) | Derived | `scripts/stage7_store_hours.py` | `stage7_store_years.csv` |
| State Plan, FY2014-FY2025: store-years for each inspection of a private employer | 419 (592,231 / 1,414) | Derived | `scripts/stage7_store_hours.py` | `stage7_store_years.csv` |
| Federal OSHA states with 20 or more inspections: store-years for each inspection | AL 1,879; FL 1,927; GA 3,322; IL 1,983; MA 1,824; MS 991; NJ 944; NY 1,854; OH 2,953; PA 1,193; TX 2,207 | Derived | `scripts/stage7_store_hours.py` | `stage7_store_years.csv` |
| State Plan states with 20 or more inspections: store-years for each inspection | CA 715; HI 200; KY 1,107; MI 754; MN 909; NC 1,508; NV 241; OR 56; PR 52; SC 1,296; TN 1,241; UT 344; VA 1,107; WA 116 | Derived | `scripts/stage7_store_hours.py` | `stage7_store_years.csv` |
| 95% range on a change in the median wait | percentile bootstrap, 10,000 resamples | Derived | `scripts/stage7_store_hours.py` | the script's note; made in Python only |
| The rule for the twelve cuts | chosen after a first look at the wait | Judgment | `scripts/stage7_store_hours.py` | the script's note |
| The fourteen ways of counting the wait | the list fixed earlier for the share | Judgment | `scripts/stage7_store_hours.py` | scripts/stage6_sensitivity.py |
| The wait keeps the inspections that the 210-day rule leaves out of a share | kept | Judgment | `scripts/stage7_store_hours.py` | the medians without them are above |
