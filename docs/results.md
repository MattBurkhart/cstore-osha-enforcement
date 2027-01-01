# Results in detail: OSHA enforcement at U.S. convenience stores

*The [front page](../README.md) has the short version. This page has every result, check and limit.*

**The question.** How has OSHA enforcement at U.S. convenience stores changed over time, in inspections and in what those inspections found?

**The finding.** For federal OSHA, the share of inspections ending in a citation fell from 64.7% (77 of 119) in FY2004 to FY2007 to 41.0% (82 of 200) in FY2020 to FY2023, and the fall holds in all 14 ways of counting that were tried. For State Plans the figures are 64.2% (316 of 492) and 56.5% (270 of 478), but the change is not settled: it holds in 7 of the 14. For FY2024 to FY2026 it is not settled in either program.

**The measure.** The share records how inspections ended. It is not a compliance rate for stores, and an inspection is not a violation. Shares are pooled over four-year periods, for each program separately.

![Share of convenience-store inspections with at least one citation, by fiscal year, federal OSHA and State Plans](../charts/stage6_citation_share.png)

Intervals, the 14 checks and the limits are in sections 3 and 6.

## 1. What this repository shows

One question answered from government data, in eight stages. Each stage is one script, one check and one chart. Tables are written to `data/derived/`, charts to `charts/`.

| # | Stage and script | Skill | Check | Chart |
|---|---|---|---|---|
| 0 | Read the portal's catalog and metadata. `scripts/stage0_sources.py` | Working from the source's own documentation | Every field the pipeline uses is in the portal's metadata and listed in [`docs/sources.md`](sources.md) | none |
| 1 | Define the scope by industry code, tested year by year. `scripts/stage1_scope.py` | Checking a dataset's scope against the official standard | A planted supermarket row is rejected | none |
| 2 | Pull and cache inspections and citations. `scripts/stage2_pull.py` | Reproducible handling of a paged API | Every cached file's sha256 and row count match the manifest | [Row counts, raw to filtered](../charts/stage2_row_counts.png) |
| 3 | Reconcile federal inspections with OSHA's published totals. `scripts/stage3_reconcile.py`, `scripts/stage3_residual.py` | Verifying a dataset against official totals | Within 1% a year, set before the comparison. A miss stops the build | [Computed beside published](../charts/stage3_reconciliation.png) |
| 4 | Normalize by establishments, by state. `scripts/stage4_rates.py` | Joining a denominator from a second agency | Every state-year has a denominator or is listed as missing | [Counts beside rates](../charts/stage4_rates_by_state.png) |
| 5 | The inspection trend. `scripts/stage5_trend.py` | Time series with known breaks | Federal and State Plan series are kept separate | [Counts and rate by fiscal year](../charts/stage5_trend.png) |
| 6 | What inspections found, a check of it by type of inspection, and its sensitivity to the way of counting. `scripts/stage6_findings.py`, `scripts/stage6_by_type.py`, `scripts/stage6_sensitivity.py` | Linking two tables and counting the right thing | Deleted citations excluded; the link key is unique on the inspection side; the counts by type add up to the result; the first row of the sensitivity table is the result | [Share with a citation](../charts/stage6_citation_share.png), [citation types](../charts/stage6_citation_types.png), [standards](../charts/stage6_standards.png), [share by type of inspection](../charts/stage6_by_type.png) |
| 7 | How long the first citation takes, and the other figures of the Store Hours dashboard. `scripts/stage7_store_hours.py` | Resampling, and saying where a change does not hold | The first of the fourteen ways equals the table by period; no cut outside the rule | none |

Stage 6 is the result. Stage 7 adds [the wait for a first citation](#how-long-the-first-citation-takes). Stages 1 to 5 each test one thing it rests on: the scope, the pull, the federal count, the denominator and the separation of the two programs. Section 3 says what each test supports and what it cannot see.

**The correction.** The first version of this project, which is not published here, filtered on the industry code for supermarkets. All 5,807 rows of its data file carry that code, 445110. It also called inspections violations. Stage 1 sets the scope by the convenience-store codes and tests it; section 4 lists all six corrections.

What the corrected filter finds over that file's dates:
- The corrected side has 2,399 inspection records, and 228 of them are records marked No Inspection, which every later stage leaves out. Stage 1 does not pull the field that marks them.
- They are 573 federal records and 1,826 State Plan records.
- The old file's dates run from 1987-11-10 to 2017-01-26. The corrected side uses the same window, but its earliest record there was opened in November 2001, so the two sides do not cover the same years.

## 2. How to run it

You need Python 3.12 and `make`. No API key and no network are needed: the raw pulls are committed, compressed, under `data/raw/`.

```bash
make all
```

That builds the environment from the pinned `requirements.txt`, rebuilds the tables and charts from the cache, reproduces the main tables a second time in SQL ([the data model and the queries](data_model.md)), and runs the tests. To confirm the rebuilt files match the committed ones:

```bash
make verify
```

`make verify` compares every output with the list of hashes in [`docs/output_hashes.csv`](output_hashes.csv). Tables, cached files and generated documents must match byte for byte. Charts must match pixel for pixel: two machines can compress the same picture into different PNG bytes, so the bytes of a chart are not compared. It does not need git. No difference is tolerated. When a chart does differ, the check prints how many pixels differ, the largest difference in a color channel and the box that holds them.

On the author's machine the check passes, from a copy with no git and no key. The test on a second machine is continuous integration: [`.github/workflows/verify.yml`](../.github/workflows/verify.yml) runs `make verify` on Linux with Python 3.12 on every push and pull request, with no key and no secrets. Its first run failed, which is what it was for: every table matched and two charts did not. One line on those two charts was drawn another way, and the next run passed. Those runs were in the private repository this copy was made from. The result of each later run is on the repository's Actions page; this file does not say whether the latest one passed, because it is written before the run.

To pull everything again from the sources, put a Department of Labor API key in a local `.env` file as `DOL_API_KEY` and run:

```bash
make refresh
```

A refresh takes about two hours, because the portal allows 10 requests every 10 minutes. The data changes daily, so a refresh will not reproduce the committed numbers exactly. A refresh does not fetch OSHA's published-total pages again: osha.gov refuses scripted requests, so the cached excerpts of those pages stay as they are (section 6). The key is read from the environment only; it is never written to a file, a URL or a log, and a test scans the tree for anything shaped like one.

If `python3.12` is not on your path, name it: `make all PYTHON=/path/to/python3.12`.

## 3. Results in detail

Two programs inspect workplaces: federal OSHA, and 22 State Plans that cover private employers in their own states. They are different programs, so every result here is given for each one separately.

### Inspections

Inspections are few, and their number has not moved in one direction.

| | Inspections of private employers a year, FY2004 to FY2026 | Per 1,000 establishments, FY2014 to FY2025 |
|---|---|---|
| Federal OSHA | 18 to 66 | 0.37 to 0.77 |
| State Plans | 87 to 160 | 1.73 to 3.26 |

### The share of inspections with a citation

For federal OSHA, the share of inspections ending in a citation fell between the first period, FY2004 to FY2007, and FY2020 to FY2023. For State Plans the published figures also show a fall, but it does not survive the checks further down, so it is not settled. This section gives the published figures first and the checks after.

The measure is the share of inspections with at least one citation, pooled over four-year periods. The range after each share is its 95% interval.

| | FY2004 to FY2007 (first period) | FY2008 to FY2011 (peak) | FY2020 to FY2023 | FY2024 to FY2026 (provisional) |
|---|---|---|---|---|
| Federal OSHA | 64.7% (77 of 119), 55.8 to 72.7 | 74.1% (83 of 112), 65.3 to 81.3 | 41.0% (82 of 200), 34.4 to 47.9 | 50.4% (61 of 121), 41.6 to 59.2 |
| State Plans | 64.2% (316 of 492), 59.9 to 68.3 | 69.9% (328 of 469), 65.6 to 73.9 | 56.5% (270 of 478), 52.0 to 60.9 | 58.7% (199 of 339), 53.4 to 63.8 |

Over all years the share is 55.3% (494 of 894) for federal OSHA and 63.2% (1,699 of 2,687) for State Plans.

The share measures how inspections ended. It is not a compliance rate for stores. OSHA does not inspect a sample of stores: most inspections here followed a complaint, a referral, or a fatality or catastrophe, so the share depends on which stores are inspected and why.

On the chart at the top of this page, the wide bands are the pooled periods. Read them first. A band's thickness means nothing; the interval on each pooled share is in the table above. The points are single years, shown as supporting detail: each rests on few inspections and has a wide interval. In the State Plan panel FY2019 is marked: 82 of that year's 161 State Plan inspections were in Puerto Rico.

### How much lower, as published

Each recent period is set against the first period and against the peak. The difference is in percentage points. The range in brackets is its 95% interval, by Newcombe's score method for the difference of two shares.

| Program | Recent period | Against the first period, FY2004 to FY2007 | Against the peak, FY2008 to FY2011 |
|---|---|---|---|
| Federal OSHA | FY2020 to FY2023 | -23.7 (-34.1 to -12.4) | -33.1 (-42.9 to -21.9) |
| Federal OSHA | FY2024 to FY2026 (provisional) | -14.3 (-26.2 to -1.8) | -23.7 (-35.1 to -11.3) |
| State Plans | FY2020 to FY2023 | -7.7 (-13.8 to -1.6) | -13.5 (-19.4 to -7.3) |
| State Plans | FY2024 to FY2026 (provisional) | -5.5 (-12.2 to +1.2) | -11.2 (-17.9 to -4.6) |

- **Counted this one way, seven of the eight intervals lie wholly below zero.** The exception is State Plans in FY2024 to FY2026 against the first period: a fall of 5.5 points with an interval from -12.2 to +1.2, so that fall is not shown. The next section counts thirteen other ways.
- **The peak is picked by looking at the shares.** It is the highest of the six periods, so a comparison with it is bound to show a fall. The comparison with the first period is not picked that way.
- **Two intervals that overlap can still differ.** The two periods' own intervals overlap in three of the comparisons with the first period (federal FY2024 to FY2026 and both State Plan periods), and two of those three differences still have an interval wholly below zero. An overlap of two intervals means "not shown", not "no change". The interval on the difference is the direct test.

### Does the fall hold under other ways of counting?

**For federal OSHA, to FY2020 to FY2023: yes, in every check. For State Plans: no. For the latest period: no, in either program.**

`scripts/stage6_sensitivity.py` repeats the comparison with the first period fourteen ways. Each check changes one thing and leaves the rest as published. The list of checks, the two comparisons and the rule for reading them were written down and committed before any check was run. A fall "holds" in a check if the 95% interval on the difference lies wholly below zero.

Differences are in percentage points against the first block of years, with Newcombe's 95% interval. "Earlier" is the block before the last (as published, FY2020 to FY2023). "Latest" is the last block (as published, FY2024 to FY2026).

| # | Check | Federal OSHA, earlier | Federal OSHA, latest | State Plans, earlier | State Plans, latest |
|---|---|---|---|---|---|
| 0 | As published | -23.7 (-34.1 to -12.4) | -14.3 (-26.2 to -1.8) | -7.7 (-13.8 to -1.6) | -5.5 (-12.2 to +1.2) |
| 1 | Without FY2020 and FY2021 | -20.4 (-31.9 to -8.1) | -14.3 (-26.2 to -1.8) | +0.8 (-7.4 to +8.6) | -5.5 (-12.2 to +1.2) |
| 2 | Without Puerto Rico | -23.7 (-34.1 to -12.4) | -14.3 (-26.2 to -1.8) | -4.8 (-11.1 to +1.6) | -5.7 (-12.5 to +1.1) |
| 3 | Counting No Inspection records | -15.2 (-25.4 to -4.6) | -7.7 (-19.2 to +4.2) | -3.6 (-9.5 to +2.3) | -0.8 (-7.3 to +5.8) |
| 4a | 2-year blocks: FY2024 to FY2025 and FY2026, against FY2004 to FY2005 | -20.9 (-34.9 to -4.9) | -24.1 (-45.2 to -1.0) | -7.3 (-15.6 to +1.2) | -14.7 (-27.6 to -1.8) |
| 4b | 3-year blocks: FY2022 to FY2024 and FY2025 to FY2026, against FY2004 to FY2006 | -21.8 (-32.9 to -9.5) | -24.8 (-38.7 to -9.6) | -1.6 (-8.9 to +5.7) | -6.5 (-14.6 to +1.6) |
| 4c | 5-year blocks: FY2019 to FY2023 and FY2024 to FY2026, against FY2004 to FY2008 | -23.5 (-33.1 to -13.1) | -15.3 (-26.8 to -3.2) | -11.4 (-16.8 to -5.9) | -5.9 (-12.4 to +0.5) |
| 4d | 6-year blocks: FY2016 to FY2021 and FY2022 to FY2026, against FY2004 to FY2009 | -19.6 (-28.7 to -9.9) | -20.0 (-29.0 to -10.4) | -10.1 (-15.0 to -5.1) | -5.4 (-10.9 to -0.0) |
| 5a | Code 445120 alone | -39.5 (-56.5 to -17.3) | -16.1 (-38.1 to +8.9) | +5.1 (-6.2 to +16.2) | +14.2 (+2.4 to +25.1) |
| 5b | Code 447110 alone | -15.8 (-28.3 to -2.5) | -14.0 (-27.6 to +0.4) | -13.9 (-21.0 to -6.6) | -15.4 (-23.5 to -7.2) |
| 6a | Without truck stops and travel centers | -23.5 (-34.3 to -11.6) | -14.7 (-27.0 to -1.7) | -6.1 (-12.4 to +0.2) | -0.4 (-7.4 to +6.4) |
| 6b | Without dollar stores and pharmacies | -23.8 (-34.4 to -12.3) | -13.4 (-25.4 to -0.8) | -7.9 (-14.0 to -1.7) | -5.0 (-11.7 to +1.8) |
| 6c | Without warehouses, distribution centers and corporate offices | -23.5 (-33.9 to -12.2) | -14.3 (-26.2 to -1.8) | -7.8 (-13.9 to -1.7) | -5.6 (-12.4 to +1.1) |
| 6d | Without all three groups of names | -23.2 (-34.2 to -11.1) | -13.7 (-26.2 to -0.6) | -6.4 (-12.6 to -0.1) | +0.2 (-6.8 to +7.1) |

| | The fall holds in |
|---|---|
| Federal OSHA, earlier | 14 of 14 checks |
| Federal OSHA, latest | 11 of 14 checks (not in 3, 5a, 5b) |
| State Plans, earlier | 7 of 14 checks (not in 1, 2, 3, 4a, 4b, 5a, 6a) |
| State Plans, latest | 3 of 14 checks (not in 0, 1, 2, 3, 4b, 4c, 5a, 6a, 6b, 6c, 6d) |

- **Federal OSHA, earlier.** The fall is between 15.2 and 39.5 points in every check, and every interval lies below zero. This is the finding.
- **Federal OSHA, latest.** The published interval only just clears zero (-1.8). The fall does not hold if No Inspection records are counted, or for either industry code alone. The latest block includes FY2026, which is provisional and part of a year.
- **State Plans.** Without FY2020 and FY2021 the earlier fall becomes +0.8. Without Puerto Rico its interval crosses zero. The two industry codes move in opposite directions: under code 447110 alone (gasoline stations with convenience stores) the share fell by 13.9 and 15.4 points, and under code 445120 alone (convenience stores) it rose by 5.1 and 14.2. The published State Plan figure is an average of the two.
- **Other block lengths compare other years.** The table names the blocks. With two-year blocks the latest block is FY2026 alone.
- **56 differences, no adjustment.** They test one published result. They are not 56 findings.
- **The name patterns are this project's own** and are not published, because they hold store names. They were written from establishment names only and were not checked by hand. `data/derived/stage6_name_group_by_record.csv` holds the number and the group of every record they matched.

### A second measure: serious, willful or repeat citations

The first measure counts an inspection that ended in any citation. This one counts an inspection that ended in at least one citation recorded as serious, willful or repeat. It uses the same inspections, periods, threshold and intervals.

| | FY2004 to FY2007 | FY2008 to FY2011 | FY2012 to FY2015 | FY2016 to FY2019 | FY2020 to FY2023 | FY2024 to FY2026 (provisional) |
|---|---|---|---|---|---|---|
| Federal OSHA | 47.1% (56 of 119) | 61.6% (69 of 112) | 48.3% (85 of 176) | 39.2% (65 of 166) | 25.0% (50 of 200) | 31.4% (38 of 121) |
| State Plans | 25.8% (127 of 492) | 26.4% (124 of 469) | 29.3% (130 of 443) | 30.9% (144 of 466) | 28.7% (137 of 478) | 27.1% (92 of 339) |

| Program | Recent period | Against the first period, FY2004 to FY2007 |
|---|---|---|
| Federal OSHA | FY2020 to FY2023 | -22.1 (-32.5 to -11.2) |
| Federal OSHA | FY2024 to FY2026 (provisional) | -15.7 (-27.4 to -3.3) |
| State Plans | FY2020 to FY2023 | +2.8 (-2.7 to +8.4) |
| State Plans | FY2024 to FY2026 (provisional) | +1.3 (-4.7 to +7.5) |

- For federal OSHA this measure fell by about as much as the first.
- For State Plans it shows no fall. The share is between 25.8% and 30.9% in all six periods.
- The two programs classify citations under their own rules, and a program's practice can change over time, so this is not a comparison of stores.

**The same fourteen checks, on this measure.** They were run by the same rule: a fall holds in a check if the 95% interval on the difference lies wholly below zero. They were run after the first table had been read and after this measure's figures above were known, so for this measure the list was not written in advance. Nothing was added to the list or taken from it.

| # | Check | Federal OSHA, earlier | Federal OSHA, latest | State Plans, earlier | State Plans, latest |
|---|---|---|---|---|---|
| 0 | As published | -22.1 (-32.5 to -11.2) | -15.7 (-27.4 to -3.3) | +2.8 (-2.7 to +8.4) | +1.3 (-4.7 to +7.5) |
| 1 | Without FY2020 and FY2021 | -17.3 (-28.7 to -5.2) | -15.7 (-27.4 to -3.3) | +1.6 (-5.6 to +9.3) | +1.3 (-4.7 to +7.5) |
| 2 | Without Puerto Rico | -22.1 (-32.5 to -11.2) | -15.7 (-27.4 to -3.3) | +3.8 (-2.0 to +9.7) | +1.0 (-5.1 to +7.2) |
| 3 | Counting No Inspection records | -15.6 (-25.4 to -5.8) | -10.4 (-21.3 to +0.9) | +4.1 (-1.0 to +9.2) | +3.0 (-2.5 to +8.8) |
| 4a | 2-year blocks: FY2024 to FY2025 and FY2026, against FY2004 to FY2005 | -15.7 (-31.0 to +0.0) | -16.9 (-36.5 to +7.0) | -3.2 (-11.2 to +4.8) | -5.0 (-15.8 to +7.6) |
| 4b | 3-year blocks: FY2022 to FY2024 and FY2025 to FY2026, against FY2004 to FY2006 | -19.6 (-31.4 to -7.4) | -21.0 (-34.6 to -5.8) | -2.4 (-9.1 to +4.3) | +2.7 (-4.8 to +10.4) |
| 4c | 5-year blocks: FY2019 to FY2023 and FY2024 to FY2026, against FY2004 to FY2008 | -21.4 (-31.2 to -11.3) | -16.0 (-27.3 to -4.1) | +2.6 (-2.4 to +7.5) | +1.2 (-4.6 to +7.2) |
| 4d | 6-year blocks: FY2016 to FY2021 and FY2022 to FY2026, against FY2004 to FY2009 | -18.5 (-27.8 to -8.8) | -20.3 (-29.5 to -10.8) | +3.3 (-1.3 to +7.9) | +0.2 (-4.7 to +5.3) |
| 5a | Code 445120 alone | -18.2 (-38.7 to +1.0) | -10.3 (-33.1 to +13.2) | +14.3 (+4.9 to +23.7) | +11.9 (+2.3 to +21.8) |
| 5b | Code 447110 alone | -21.7 (-33.9 to -8.7) | -16.9 (-30.2 to -2.6) | -2.7 (-9.6 to +4.2) | -3.9 (-11.4 to +4.0) |
| 6a | Without truck stops and travel centers | -20.6 (-31.6 to -9.1) | -14.4 (-26.8 to -1.5) | +5.0 (-0.6 to +10.6) | +5.0 (-1.3 to +11.4) |
| 6b | Without dollar stores and pharmacies | -23.3 (-33.8 to -12.3) | -15.4 (-27.2 to -3.0) | +2.5 (-3.1 to +8.0) | +1.8 (-4.2 to +8.1) |
| 6c | Without warehouses, distribution centers and corporate offices | -21.9 (-32.4 to -11.1) | -15.7 (-27.4 to -3.3) | +2.7 (-2.9 to +8.3) | +1.4 (-4.6 to +7.6) |
| 6d | Without all three groups of names | -21.6 (-32.8 to -9.9) | -14.1 (-26.6 to -1.1) | +4.5 (-1.2 to +10.1) | +5.7 (-0.6 to +12.2) |

| | The fall in the second measure holds in |
|---|---|
| Federal OSHA, earlier | 12 of 14 checks (not in 4a, 5a) |
| Federal OSHA, latest | 11 of 14 checks (not in 3, 4a, 5a) |
| State Plans, earlier | 0 of 14 checks |
| State Plans, latest | 0 of 14 checks |

- **Federal OSHA.** The fall to the earlier block is between 15.6 and 23.3 points in every check, but two intervals reach or cross zero: two-year blocks, -15.7 (-31.0 to +0.0), and code 445120 alone, -18.2 (-38.7 to +1.0). By the rule used for the first measure, the federal fall in this measure is therefore less settled than the fall in the first.
- **State Plans.** No check shows a fall whose interval lies below zero. The differences run from -5.0 to +14.3 points. Under code 445120 alone the share rose, and both intervals lie wholly above zero: +14.3 (+4.9 to +23.7) and +11.9 (+2.3 to +21.8).
- **56 more differences, no adjustment.** They test the second measure's four published differences. They are not 56 findings.

### Is the fall a change in the mix of inspection types?

**Not of types. The fall appears within types of inspection. For State Plans, a change in the mix of inspection scopes may account for much of it.**

An inspection is opened for a reason: a complaint, a referral, a planned program, a fatality. Each type ends in a citation at its own rate, so a move toward types that are cited less often could lower the overall share with no change inside any type. `scripts/stage6_by_type.py` pulls the type of every inspection and splits each change into the two parts (Kitagawa's decomposition; section 5 says how the method was checked). It changes none of the figures above.

| Program | From | To | Change in the share, points | Within types | From the mix |
|---|---|---|---|---|---|
| Federal OSHA | FY2004 to FY2007 | FY2020 to FY2023 | -23.7 | -24.0 | +0.3 |
| Federal OSHA | FY2004 to FY2007 | FY2024 to FY2026 | -14.3 | -17.5 | +3.2 |
| Federal OSHA | FY2008 to FY2011 | FY2020 to FY2023 | -33.1 | -30.0 | -3.1 |
| Federal OSHA | FY2008 to FY2011 | FY2024 to FY2026 | -23.7 | -26.3 | +2.6 |
| State Plans | FY2004 to FY2007 | FY2020 to FY2023 | -7.7 | -7.6 | -0.1 |
| State Plans | FY2004 to FY2007 | FY2024 to FY2026 | -5.5 | -5.0 | -0.5 |
| State Plans | FY2008 to FY2011 | FY2020 to FY2023 | -13.5 | -12.4 | -1.1 |
| State Plans | FY2008 to FY2011 | FY2024 to FY2026 | -11.2 | -7.9 | -3.3 |

- In all eight comparisons the part within types is at least 70% of the change, and the mix accounts for 3.3 points at most.
- The mix did change. In State Plans, programmed (planned) inspections went from 42.7% of inspections in the first period to 12.4% in the latest, and complaint inspections from 33.7% to 57.5%. The two types end in a citation at broadly similar rates, so the move between them changed the overall share little.
- The cells are small. 16 of 30 federal type-and-period cells have the 20 inspections needed for a share, and 26 of 30 State Plan cells. Complaint inspections are the one federal type with a share in every period: 63.3% (50 of 79) in the first period, 44.7% (42 of 94) in FY2020 to FY2023 and 45.5% (30 of 66) in FY2024 to FY2026. The split is arithmetic on every cell. It says where the change sits, not how certain the change in any one type is.
- The federal result leans on one type. Of the 24.0 points within types in the first federal row, 10.6 come from complaint inspections. The rest comes from types with 5, 8, 13 and 14 inspections in the first period.
- One type moved the other way in State Plans: fatality and catastrophe inspections ended in a citation in 35.0% of cases (7 of 20) in FY2004 to FY2007 and in 57.8% (26 of 45) in FY2020 to FY2023, but both cells are small, the first is exactly at the threshold of 20, and their 95% intervals overlap (18.1% to 56.7%, and 43.3% to 71.0%), so it is a direction in one type and not a settled rise.
- This rules out one mix, the recorded type. It does not rule out others, and it does not say why. The type is the recorded reason for the visit. Which stores are inspected within a type can still change.

![Share of inspections with at least one citation by type of inspection and four-year period, federal OSHA and State Plans](../charts/stage6_by_type.png)

**The same split by the recorded scope of the inspection.** Each inspection is recorded as complete, partial or records only. Split by that field, the State Plan change looks different.

| Program | From | To | Change in the share, points | Within scopes | From the mix of scopes |
|---|---|---|---|---|---|
| Federal OSHA | FY2004 to FY2007 | FY2020 to FY2023 | -23.7 | -23.8 | +0.1 |
| Federal OSHA | FY2004 to FY2007 | FY2024 to FY2026 | -14.3 | -14.4 | +0.1 |
| Federal OSHA | FY2008 to FY2011 | FY2020 to FY2023 | -33.1 | -32.9 | -0.2 |
| Federal OSHA | FY2008 to FY2011 | FY2024 to FY2026 | -23.7 | -23.8 | +0.1 |
| State Plans | FY2004 to FY2007 | FY2020 to FY2023 | -7.7 | -2.4 | -5.4 |
| State Plans | FY2004 to FY2007 | FY2024 to FY2026 | -5.5 | -2.7 | -2.8 |
| State Plans | FY2008 to FY2011 | FY2020 to FY2023 | -13.5 | -8.0 | -5.4 |
| State Plans | FY2008 to FY2011 | FY2024 to FY2026 | -11.2 | -7.8 | -3.4 |

- For State Plans the mix of scopes accounts for 70% and 51% of the two changes against the first period. Complete inspections went from 48.6% of State Plan inspections in the first period to 12.1% in the latest; in Oregon, from 68.5% to 1.5% in FY2020 to FY2023 and 28.4% in the latest. Complete inspections end in a citation more often than partial ones: 72.4% of 920 against 58.7% of 1,758.
- For federal OSHA the mix of scopes accounts for 0.2 points at most.
- **This is a caveat, not a second finding.** An inspection's scope can be set or changed by what the inspector finds, so scope is partly a result of the inspection. The split by scope cannot say whether fewer complete inspections caused fewer citations or followed from them.

### What was cited

- For federal OSHA the most-cited standard is 29 CFR 1910.1200, Hazard Communication: 226 citations on 109 inspections. Electrical, exit-route and fire-extinguisher standards follow ([chart](../charts/stage6_standards.png)).
- For State Plans the same standard leads among the citations that use the federal numbering: 551 citations on 278 inspections. That ranking leaves most of three programs out. Oregon, Washington and California ran 54.0% of State Plan inspections, and 82.9% of their citations use the state's own numbering, which cannot be ranked on one scale.
- Federal OSHA recorded 67.6% of its 1,386 citations as serious. State Plans recorded 34.9% of their 5,311 as serious ([chart](../charts/stage6_citation_types.png)). The programs classify under their own rules, so this is not a comparison of stores.

### How long the first citation takes

**For federal OSHA the median wait for a first citation was 30 days in FY2004 to FY2007 and 63.5 in FY2020 to FY2023. For State Plans it was 33 and 57, but the rise does not show in every part of the State Plan figures.**

An inspection's wait is the number of days from its opening to the issue date of its first citation that was not deleted. Only an inspection with a citation has one: 499 federal inspections and 1,728 State Plan ones. `scripts/stage7_store_hours.py` makes every figure in this section, and the [Store Hours dashboard](https://public.tableau.com/app/profile/matt.burkhart/viz/StoreHours/StoreHours) shows some of them.

The median wait in days, with the number of cited inspections in brackets:

| | FY2004 to FY2007 | FY2008 to FY2011 | FY2012 to FY2015 | FY2016 to FY2019 | FY2020 to FY2023 | FY2024 to FY2026 (provisional) |
|---|---|---|---|---|---|---|
| Federal OSHA | 30 (77) | 33 (83) | 37 (103) | 50 (88) | 63.5 (82) | 84.5 (66) |
| State Plans | 33 (316) | 24 (328) | 30 (308) | 49 (278) | 57 (270) | 59 (228) |

**The last period includes 34 very recent inspections,** 5 federal and 29 State Plan. They were opened on or after 26 April 2026. The shares above leave such inspections out, because their citations may not have been issued yet, and the wait does not. Without them the federal median is 85 days and not 84.5, on 61 inspections, and the State Plan median is 62 and not 59, on 199.

**How soon the first citation came.** The same periods, with every inspection counted, cited or not. The share in brackets is of all inspections in the period. "Within 30 days" is on day 30 after the opening or before it, and "after day 60" is day 61 or later. The very recent inspections are counted here too, so the shares in the last column can still change.

| | FY2004 to FY2007 | FY2008 to FY2011 | FY2012 to FY2015 | FY2016 to FY2019 | FY2020 to FY2023 | FY2024 to FY2026 (provisional) |
|---|---|---|---|---|---|---|
| Federal OSHA: all inspections | 119 | 112 | 176 | 166 | 200 | 137 |
| Federal OSHA: first citation within 30 days | 39 (32.8%) | 40 (35.7%) | 42 (23.9%) | 36 (21.7%) | 13 (6.5%) | 8 (5.8%) |
| Federal OSHA: first citation after day 60 | 17 (14.3%) | 26 (23.2%) | 38 (21.6%) | 40 (24.1%) | 44 (22.0%) | 46 (33.6%) |
| State Plans: all inspections | 492 | 469 | 443 | 466 | 478 | 399 |
| State Plans: first citation within 30 days | 151 (30.7%) | 212 (45.2%) | 155 (35.0%) | 76 (16.3%) | 53 (11.1%) | 44 (11.0%) |
| State Plans: first citation after day 60 | 75 (15.2%) | 50 (10.7%) | 74 (16.7%) | 111 (23.8%) | 130 (27.2%) | 112 (28.1%) |

Between FY2004 to FY2007 and FY2020 to FY2023, the share of all inspections with a first citation within 30 days fell from 32.8% to 6.5% for federal OSHA and from 30.7% to 11.1% for State Plans. The share with one after day 60 rose by less: from 14.3% to 22.0% for federal OSHA, where it was already 23.2% in FY2008 to FY2011, and from 15.2% to 27.2% for State Plans. So the median moved mainly because early first citations became rarer, and less because late ones became more common; the table does not test what caused either.

**The twelve cuts.** Each one sets FY2020 to FY2023 against FY2004 to FY2007 for part of the cited inspections. The cuts were chosen after a first look at the wait, by one rule: every cited inspection; private employers only; the years without FY2020 and FY2021; and each recorded type of inspection and each state with 20 or more cited inspections in both periods. No other type or state has that many. State Plans have no row for private employers, because all their cited inspections in those two periods were at private employers.

The range in brackets is a 95% range. Each period's waits are drawn again 10,000 times, at random and with repeats, and the two medians are compared each time. The SQL gives the medians and the changes; the ranges are made in Python only. A rise "holds" if its whole range is above zero.

| Program | Cut | Cited inspections, first and recent | Median days, first and recent | Change in days | Holds |
|---|---|---|---|---|---|
| Federal OSHA | Every cited inspection | 77 and 82 | 30 and 63.5 | +33.5 (+17.5 to +67.0) | yes |
| Federal OSHA | Private employers only | 77 and 75 | 30 and 68 | +38.0 (+23.0 to +76.0) | yes |
| Federal OSHA | Without FY2020 and FY2021 | 77 and 58 | 30 and 64.5 | +34.5 (+18.0 to +69.5) | yes |
| Federal OSHA | Complaint inspections | 50 and 42 | 24 and 64.5 | +40.5 (+20.0 to +93.0) | yes |
| State Plans | Every cited inspection | 316 and 270 | 33 and 57 | +24.0 (+17.5 to +34.0) | yes |
| State Plans | Without FY2020 and FY2021 | 316 and 121 | 33 and 55 | +22.0 (+15.0 to +32.5) | yes |
| State Plans | Complaint inspections | 112 and 131 | 35 and 57 | +22.0 (+13.5 to +32.0) | yes |
| State Plans | Referral inspections | 24 and 56 | 46 and 47.5 | +1.5 (-26.5 to +23.0) | no |
| State Plans | Planned inspections | 144 and 48 | 25 and 41.5 | +16.5 (+7.0 to +56.5) | yes |
| State Plans | California | 23 and 37 | 71 and 108 | +37.0 (-43.0 to +92.0) | no |
| State Plans | Oregon | 58 and 43 | 25 and 59 | +34.0 (+25.0 to +50.0) | yes |
| State Plans | Washington | 68 and 91 | 43 and 43 | +0.0 (-6.0 to +7.0) | no |

The rise does not hold in three of the twelve, all of them State Plan cuts:
- **Referral inspections:** +1.5 (-26.5 to +23.0).
- **California:** +37.0 (-43.0 to +92.0). The first period has 23 cited inspections.
- **Washington:** +0.0 (-6.0 to +7.0). The median is 43 days in both periods.

These ranges draw inspections one by one, and so assume that inspections are independent; with whole offices (`reporting_id`) drawn again in their place, 10,000 times, the range for every cited inspection is wider and still above zero: +9.0 to +82.0 days for federal OSHA, against +17.5 to +67.0 one by one, and +12.0 to +43.5 for State Plans, against +17.5 to +34.0.

**The fourteen ways of counting.** The list is [the one used for the share](#does-the-fall-hold-under-other-ways-of-counting), fixed earlier for that measure, with the same two comparisons. Way 0 is the table of medians above. Changes are in days against the first block of years, with the same 95% range. A block with fewer than 20 cited inspections shows its count and no change.

| # | Way of counting | Federal OSHA, earlier | Federal OSHA, latest | State Plans, earlier | State Plans, latest |
|---|---|---|---|---|---|
| 0 | As published | +33.5 (+17.5 to +67.0) | +54.5 (+34.0 to +86.5) | +24.0 (+17.5 to +34.0) | +26.0 (+18.5 to +34.0) |
| 1 | Without FY2020 and FY2021 | +34.5 (+18.0 to +69.5) | +54.5 (+34.0 to +86.5) | +22.0 (+15.0 to +32.5) | +26.0 (+18.5 to +34.0) |
| 2 | Without Puerto Rico | +33.5 (+17.5 to +67.0) | +54.5 (+34.0 to +86.5) | +20.5 (+15.0 to +30.0) | +23.0 (+17.0 to +33.0) |
| 3 | Counting No Inspection records | +33.5 (+17.5 to +67.0) | +54.5 (+34.0 to +86.5) | +24.0 (+17.5 to +34.0) | +26.0 (+18.5 to +34.0) |
| 4a | 2-year blocks: FY2024 to FY2025 and FY2026, against FY2004 to FY2005 | +47.5 (+23.5 to +76.5) | no change shown (41 and 16 inspections) | +31.5 (+20.5 to +39.0) | +25.0 (+14.5 to +37.0) |
| 4b | 3-year blocks: FY2022 to FY2024 and FY2025 to FY2026, against FY2004 to FY2006 | +40.0 (+26.0 to +64.0) | +57.0 (+23.0 to +100.0) | +25.0 (+17.0 to +35.0) | +26.0 (+19.0 to +36.0) |
| 4c | 5-year blocks: FY2019 to FY2023 and FY2024 to FY2026, against FY2004 to FY2008 | +32.0 (+14.5 to +46.5) | +55.5 (+36.0 to +87.0) | +27.0 (+20.0 to +35.0) | +29.0 (+21.0 to +36.0) |
| 4d | 6-year blocks: FY2016 to FY2021 and FY2022 to FY2026, against FY2004 to FY2009 | +24.5 (+0.5 to +42.0) | +46.5 (+32.0 to +67.0) | +23.0 (+15.5 to +28.0) | +29.0 (+23.0 to +35.0) |
| 5a | Code 445120 alone | no change shown (18 and 22 inspections) | no change shown (18 and 21 inspections) | +24.0 (+5.5 to +35.0) | +24.0 (+10.0 to +43.0) |
| 5b | Code 447110 alone | +28.5 (+4.5 to +42.0) | +58.0 (+33.0 to +101.0) | +25.5 (+17.0 to +38.0) | +26.5 (+16.0 to +36.5) |
| 6a | Without truck stops and travel centers | +36.5 (+16.0 to +63.0) | +57.5 (+34.5 to +87.0) | +22.0 (+17.0 to +33.0) | +25.0 (+18.0 to +33.5) |
| 6b | Without dollar stores and pharmacies | +30.5 (+7.5 to +48.0) | +54.0 (+34.0 to +85.0) | +24.0 (+17.0 to +34.0) | +26.0 (+18.0 to +34.0) |
| 6c | Without warehouses, distribution centers and corporate offices | +33.5 (+17.5 to +67.0) | +54.5 (+34.0 to +86.5) | +24.0 (+17.0 to +33.5) | +25.0 (+18.5 to +34.0) |
| 6d | Without all three groups of names | +33.0 (+6.5 to +46.5) | +56.0 (+34.0 to +81.0) | +22.0 (+16.0 to +32.5) | +24.0 (+17.0 to +33.0) |

| | The rise holds in | Different sets of inspections |
|---|---|---|
| Federal OSHA, earlier | 13 of the 13 ways that show a change (not shown: 5a) | 11, and 10 among the ways that show a change |
| Federal OSHA, latest | 12 of the 12 ways that show a change (not shown: 4a, 5a) | 10, and 8 among the ways that show a change |
| State Plans, earlier | 14 of the 14 ways that show a change | 13 |
| State Plans, latest | 14 of the 14 ways that show a change | 12 |

- **They are not fourteen separate tests.** Some ways change nothing among the cited inspections of the years compared, so they compare the same waits as way 0. In the earlier comparison the fourteen ways make 11 different sets of inspections for federal OSHA and 13 for State Plans. In the latest they make 10 and 12. The different sets overlap as well.
- **The result with six-year blocks is narrow.** For federal OSHA, earlier, the change is +24.5 (+0.5 to +42.0): the range starts half a day above zero.
- **No adjustment is made** for making this many comparisons, here or in the twelve cuts.

**Two more figures on the dashboard.**
- **Near six months.** For federal OSHA, 44 first citations were issued 167 to 184 days after the opening, which is about six months, and 18 in the 18 days before that. For State Plans the counts are 65 and 43.
- **Store-years.** A store-year is one private establishment in one year. Over FY2014 to FY2025 there were 1,781 store-years for each inspection of a private employer in the states federal OSHA covers, and 419 in the State Plan states. This is the stage 4 rate turned upside down.

**What the wait does not say.**
- It covers cited inspections only. An inspection that ended with no citation has no wait.
- It does not say why the wait grew. No cause was tested.
- FY2024 to FY2026 is provisional. More of its inspections may still be cited, and its median can change.
- The two programs are not compared. Each figure is about one program's own change.
- Store-years are a way to picture a rate, not a forecast. They do not say when a store will be inspected.
- The federal six-month limit runs from the violation, not from the visit. The wait is counted from the visit, so it does not show how near a citation came to the limit.

### The checks behind the result

- **Stage 3 passed in all eight years.** Computed federal inspections are within 1% of OSHA's published total for every fiscal year from FY2018 to FY2025. The largest difference is +234 inspections (+0.73%) in FY2018; the smallest is +1 in FY2024.
- **The published figures are checked against OSHA's pages.** The statistics table of each of the six OSHA pages is cached as served. Stage 3 reads every typed-in figure from the cached page it cites and stops the build if one differs: 19 of 19 are the same, and so are 16 of 16 totals that a second page repeats.
- **What stage 3 supports.** Three things, in aggregate, for federal inspections in all industries, FY2018 to FY2025: the pull is complete, the office rule picks out federal offices, and leaving out records marked No Inspection matches how OSHA counts. Counting those records would overshoot the published totals by 6.6% to 11.2%.
- **What stage 3 cannot see.** It cannot see the store series: federal convenience-store inspections are 382 of the 243,087 federal inspections reconciled (0.16%), and the 1% allowance is never less than 217 inspections a year, against 74 federal store inspections in the largest year. It does not test citations: the violation table is reconciled against nothing. It says nothing about State Plans or about years before FY2018, so the FY2004 to FY2007 baseline is unreconciled in both programs.
- **One direct check on the store rows.** All 407 federal convenience-store records for FY2018 to FY2025 are in the reconciled files, with the same scope code and opening date. A record that is not stops the build.
- **The residual.** Every difference is positive, and the older four years are further out than the recent four. `scripts/stage3_residual.py` ran three tests. By type of inspection, the extra inspections in FY2018 are spread across every type. Late-entered records are too few to account for them. By office, three offices appear in FY2018 and FY2019 and not after: they hold 178 inspections in FY2018, beside a difference of +234, and 143 in FY2019, beside +204. That would account for most of the difference in those two years if OSHA's totals leave those offices out, which is not confirmed. It does not account for FY2020 and FY2021 (+150 and +88), when those offices have no inspections.
- **Stage 4 shows why raw counts by state mislead.** Federal-OSHA states average 0.56 inspections per 1,000 establishment-years and State Plan states 2.39. Puerto Rico (19.08) and Oregon (17.98) are far above every other state. Puerto Rico's rate rests on one year: 81 of its 179 inspections were in FY2019. A map of raw counts mostly shows which states run their own program.
- **Controls that must fail** are in the tests: a planted wrong-code row, a code added to the scope, an altered cached file, a dropped year in the reconciliation, a reconciliation miss, a mistyped published figure, an altered excerpt of an OSHA page, a store record missing from the reconciled files, a planted fake key, a state-year with its denominator removed, a deleted citation, a repeated inspection, a series that holds the two programs' sum, counts by type that do not add up to the result, a sensitivity table whose first row is not the result, a changed table and a changed chart.

### Three things to keep in mind

- **An inspection is not a violation.** An inspection is a visit. A citation is what an inspection may produce, and 45% of federal inspections here produced none.
- **The numbers are small.** Counting every employer, federal OSHA made 18 to 74 convenience-store inspections a year; 18 to 66 of them a year were at private employers, the count used for rates. Every share is given with its interval, and every chart of shares shows its counts.
- **The data says what happened, not why.** The check by type rules out one explanation, a change in the mix of inspection types. The split by scope points to another mix that may matter for State Plans. Nothing here says why the federal share fell within types.

## 4. What changed and why

The first version of this project is not published here. Six things were wrong with it.

1. **It analyzed supermarkets.** It filtered on industry code 445110, which is supermarkets and other grocery stores. All 5,807 rows of its data file carry that code. Convenience stores are 445120 and 447110 (gasoline stations with convenience stores).
2. **It called inspections violations.** It counted inspection rows, named the result `violation_count`, and described the most-inspected businesses in words that implied wrongdoing. An inspection is a visit, and many end with no citation.
3. **Its "sharp rise in the early 2000s" was a coding change.** OSHA began recording NAICS industry codes on 1 January 2003. Before that the code is blank, so a filter on the code finds almost nothing. The series here starts at FY2004, the first fully coded year.
4. **Its state map showed raw counts.** Oregon had seven times as many rows as Texas. Stage 4 divides by establishments and separates the two programs.
5. **Its data was an archive copy ending in 2017.** The pipeline now pulls from the Department of Labor's Open Data Portal, which is updated daily.
6. **Nothing ran outside one hosted notebook.** There was no dependency file and there were no tests, and a 4.5 MB chart file was committed. Now one command rebuilds everything from pinned versions, and the chart files are small images written by the scripts.

One thing the first version could not have known: OSHA's table never adopted the 2022 edition of the industry codes. The 2022 codes for convenience stores, 445131 and 457110, have no rows in any year. BLS did adopt them, so the denominator join uses both code sets.

## 5. Sources and grades

Every figure is graded: **Sourced** (read from a named source as published), **Derived** (computed by a script from sourced data) or **Judgment** (a choice made here). [`docs/figures.md`](figures.md) lists every published figure with its grade and script. [`docs/sources.md`](sources.md) lists the endpoints, fields and pages.

| Source | Used for |
|---|---|
| Department of Labor Open Data Portal, OSHA inspection and violation tables | Inspections and citations |
| OSHA enforcement summary pages | Published federal totals for the reconciliation |
| OSHA State Plan pages | Which program covers private employers in each state |
| The archived FAQ of the retired enforcedata.dol.gov (Internet Archive) | The rule that separates federal from State Plan offices; the delay before citations appear |
| BLS Quarterly Census of Employment and Wages | Private establishments by state and year |
| U.S. Census Bureau NAICS pages | Industry code titles and editions |
| OSHA's standards listing | Titles of the cited standards |
| CDC WONDER documentation; NCHS data presentation standards | The small-cell convention |
| Newcombe, Statistics in Medicine, 1998; NCSS, PASS documentation, chapter 216 | The interval on a difference between two shares |
| Kitagawa, Journal of the American Statistical Association, 1955 | The split of a change into the part within types and the part from the mix |

The two method papers were not read. Their citations were checked in Crossref. Newcombe's formula and a worked example were read in the NCSS documentation, which attributes both to his paper, and a test reproduces that example. Kitagawa's formula is the standard two-part form; tests check that its parts add up and that it gives the right answer on cases worked by hand.

The choices that matter most, all Judgment:
- A record marked No Inspection is not counted as an inspection. This was fixed before the pull. The reconciliation justifies it for federal inspections in FY2018 to FY2025 and for no other program or years. The choice is not neutral, because the share of store records so marked fell over time: for federal OSHA from 16.2% in the first period to 4.8% in FY2020 to FY2023, and for State Plans from 12.8% to 7.2%. Leaving them out removes more records from the early periods, which raises the early share. Check 3 in section 3 gives the result with them counted.
- A store is in scope if the inspector recorded one of the two industry codes. The rule follows the recorded code and uses nothing else. Section 6 says how it errs in both directions.
- No rate or share is drawn for a cell with fewer than 20 inspections. The convention is a statistical agency's; adopting it here is the choice.
- Inspections opened less than 210 days before the pull are left out of stage 6.
- Shares are pooled over periods of four fiscal years counted from FY2004, the start of the series. The last period has three years.
- The recorded inspection types are grouped into the five categories OSHA publishes. OSHA does not publish the mapping; the one used here fits its FY2023 breakdown within 5 inspections in every category.

**Store names are not in this repository, but a store can still be looked up.** Two raw files were pulled with the establishment's name, and that field was taken out; `data/raw/manifest.json` gives the hash of each file before and after. Every inspection keeps its number, `activity_nr`, because the tables cannot be rebuilt without it, and anyone can look an inspection up by that number on OSHA's site.

How the work was directed and checked is in [How it was built](how_it_was_built.md).

## 6. Limits

**The periods and the comparisons.**
- The pooled periods are mechanical four-year blocks counted from FY2004, fixed without regard to the result. The block length was set once, when the stage 6 script was written. The last block has three years. Blocks of two, three, five and six years were tried afterwards, as checks listed in advance, and are in the sensitivity table.
- Eight differences are reported, each with its own 95% interval and with no adjustment for making several comparisons. Two of the intervals only just clear zero (federal FY2024 to FY2026 and State Plans FY2020 to FY2023, both against the first period), and neither of those two falls holds in every check.
- The split by type of inspection adds eight more comparisons, the split by scope eight, the second measure eight and the two sensitivity tables 56 each, all with no adjustment. The wait for a first citation adds twelve cuts and another 56, also with none.

**What the result measures.**
- The share of inspections with a citation records how inspections ended. It is not a compliance rate for stores, and it depends on which stores are inspected and why. The check by type holds the recorded reason for the visit fixed; it does not make the inspected stores a sample of all stores.
- It measures enforcement, not stores, and it has no measure of severity beyond the type of citation. Penalty amounts, gravity and the establishment key are in the source and are not used.
- **A record may not mean the same thing across twenty years.** Three recorded things shift over the series. The share of records marked No Inspection fell. Complete inspections went from 48.6% of State Plan inspections to 12.1%. Inspection-type code M (Fat/Cat) is not used in FY2004 to FY2007 in either program. Federal OSHA has 5 inspections under code A (Accident) in that period and none in FY2020 to FY2023, when it has 31 under M. State Plans use A throughout and add M from FY2016 to FY2019. A change in the share can therefore be a change in how inspections are recorded as well as a change in how they ended.

**The reconciliation.**
- It passes, but the differences are not fully explained. Every year's computed count is above OSHA's published one: by 88 to 234 inspections in FY2018 to FY2021 and by 1 to 7 in FY2022 to FY2025. Three offices that stop after FY2019 may account for most of FY2018 and FY2019; nothing found accounts for FY2020 and FY2021.
- It covers federal inspections in all industries. It cannot see the convenience-store series, which is 0.16% of what it counts, and it does not test citations.
- The published totals in `pipeline/reconcile.py` were typed in from OSHA's pages, and are now compared with a cached copy of the part of each page that carries them. That copy is an excerpt, the statistics table as served (about 3,000 bytes of a page of about 100,000), not the whole page. osha.gov answers scripted requests with HTTP 403, so each page was fetched in a browser, which hashed the page and cut the excerpt; each excerpt was then checked against the hash the browser computed. The manifest records the address, the time, the size and sha256 of the whole page and the position and sha256 of the excerpt, so the excerpt can be checked against the page by anyone who fetches it, but the page itself is not in this repository and `make refresh` does not fetch it again.

**State Plan coverage.**
- Only the federal series is reconciled with a published total, and only for FY2018 to FY2025. The State Plan series is not reconciled in any year. The split between the two before FY2018 rests on the office-numbering rule alone.
- **"State Plans" is 22 programs counted as one.** Three of them supply 54.0% of the State Plan inspections used here: Oregon 643, Washington 541 and California 267. One territory's program moves the result: Puerto Rico is 0.8% of State Plan inspections in the first period, 21.0% in FY2016 to FY2019 and 14.0% in FY2020 to FY2023, after 82 inspections in FY2019 (78 recorded as planned, all 82 under code 447110, 24 with a citation). A State Plan figure here describes that changing mix of programs. It does not describe a typical State Plan.
- The rule makes some inspections of private employers in State Plan states federal: 101 of 5,189 in a sample of the 10,000 most recent inspections of all industries, and 9 of the federal convenience-store inspections used here. Federal OSHA keeps some private-sector work in those states, so such rows are expected, but they were not checked row by row.
- 55.7% of State Plan citations cite a state's own code (Washington, Oregon and California most of all). They are counted everywhere, but the most-cited-standards chart can rank only the 44.3% under federal numbering.
- The two programs differ in how often they inspect and how they classify citations. A gap between them is not a gap between stores.

**The denominator's basis.**
- Establishment counts are BLS calendar-year averages, matched to the fiscal year of the same number. Every rate is therefore Derived.
- BLS has files at the address this project uses for 2014 to 2025 only. Older counts are in BLS's large yearly archive files, which this project does not download. Rates therefore cover FY2014 to FY2025, and earlier years show counts only. The 629 state-years with no denominator are listed in `data/derived/stage4_missing_denominators.csv`.
- BLS changes code edition in 2022 and OSHA does not. The counts run smoothly across the change (132,688 establishments in 2021, 135,275 in 2022).
- Rates count inspections of private employers only; 30 inspections of government-owned sites are left out of them.

**The provisional latest year.**
- FY2026 is marked provisional on the stage 5 chart and on all four stage 6 charts, the charts that show it. Its records can still change.
- Stage 6 leaves out the 76 inspections opened on or after 26 April 2026, because their citations may not have been issued or shown yet. Its FY2026 share covers part of the year.

**Small numbers.**
- With 18 to 74 federal inspections a year (all employers; 18 to 66 a year at private employers, the count used for rates), a yearly federal share can move 15 points by chance. Read the pooled four-year periods first. The threshold stays at 20 inspections, with the interval shown on every share.
- The threshold is borrowed from a rule about counts of events, and it is applied here to the number of inspections under a share. 6 of the 22 federal yearly shares drawn rest on fewer than 20 inspections with a citation.
- 15 of the 22 federal yearly shares drawn would not pass the stricter standard that the National Center for Health Statistics applies to proportions, measured with that standard's own Clopper-Pearson interval: 4 rest on fewer than 30 inspections and 11 have an interval 0.30 wide or wider. Every State Plan yearly share passes. An earlier version of this page said eight; it had used the narrower Wilson interval.
- By type of inspection the cells are smaller still: 14 of 30 federal type-and-period cells have fewer than 20 inspections and show a count with no share.
- Only 25 of 53 states and territories have 20 or more inspections in twelve years and so get a rate.

**What a row is.**
- The portal returned 4,012 rows for these codes from FY2004 on. 335 are records of an inspection that did not take place, which leaves 3,677 inspections; 20 of those fall in the unfinished FY2027 and are not used.
- A store is in scope if the inspector recorded one of the two industry codes. The rule follows the recorded code and errs in both directions. The counts below come from name patterns written here and not checked by hand.
- Included but not convenience stores: 199 of the 3,991 in-scope records have names that look like truck stops and travel centers, 51 like dollar stores and pharmacies, and 10 like warehouses, distribution centers or corporate offices.
- Missed: a convenience store recorded under another code is not here. The same chains appear under the neighboring code 447190 (other gasoline stations), which is out of scope: 102 of its 599 records in these years have names that look like truck stops and travel centers.
- Citations are shown as the table holds them today. Deleted citations are excluded; later changes to a citation are not tracked.

**The tests.**
- The test that looks for the real API key in the tree is skipped where no key is present, as in a fresh clone and in continuous integration. The scan for anything shaped like a key always runs.
- Charts must match pixel for pixel on a second machine, and in the first continuous-integration run two did not. The line that both drew, and that one machine can show to be sensitive to the last bits of its coordinates, was replaced with a plain two-point line. Whether the charts now match on the second machine is known only from the run that follows that change, not from this file.
