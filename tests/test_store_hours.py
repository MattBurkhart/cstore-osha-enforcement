"""Stage 7 and the Store Hours dashboard: the wait for the first citation, the rule behind the twelve cuts,
the counts beside them, the dashboard's queries, and what docs/results.md says of it all. Every test holds, or is
followed by, a control: a planted error that it must find, with the reason stated."""
import gzip
import hashlib
import importlib.util
import json
import re
import shutil
from collections import Counter, defaultdict
from datetime import date
from statistics import median

import duckdb
import numpy as np
import pandas as pd
import pytest

from pipeline import series, stats
from pipeline.dol_api import ROOT
from pipeline.jurisdiction import FEDERAL, STATE_PLAN

DERIVED = ROOT / "data" / "derived"
RAW = ROOT / "data" / "raw"
FIRST, RECENT = "FY2004-FY2007", "FY2020-FY2023"
TABLES = ("stage7_wait_by_period", "stage7_wait_near_six_months", "stage7_weekday", "stage7_store_years",
          "stage7_wait_cuts", "stage7_wait_fourteen_ways", "stage7_wait_fourteen_ways_summary",
          "stage7_wait_last_period", "stage7_wait_by_length", "stage7_wait_range_by_office")


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def table(name):
    return pd.read_csv(DERIVED / f"{name}.csv", dtype={"check": str}, keep_default_na=False, na_values={
        column: [""] for column in ("median_first_days", "median_recent_days", "change_days", "range_low_days",
                                    "range_high_days")})


@pytest.fixture(scope="module")
def stage7():
    return load_script("stage7_store_hours")


@pytest.fixture(scope="module")
def waits(stage7):
    return stage7.load_waits()


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


@pytest.fixture(scope="module")
def raw_inspections():
    """Every inspection once more, from the raw files with the standard library alone: none of the
    script's functions, and none of the pipeline's. `days` is its wait, or None if it has no citation."""
    first = {}
    for path in sorted((RAW / "stage2_cstore_violations").glob("*.json.gz")):
        for row in read(path):
            if row["delete_flag"] != "X":
                day = date.fromisoformat(row["issuance_date"][:10])
                first[row["activity_nr"]] = min(day, first.get(row["activity_nr"], day))
    kind = {row["activity_nr"]: row["insp_type"] for row in read(RAW / "stage6_cstore_types.json.gz")}
    rows = {}
    for row in read(RAW / "stage2_cstore_inspections.json.gz"):
        opened = date.fromisoformat(row["open_date"][:10])
        fy = opened.year + (opened.month >= 10)
        if row["insp_scope"] == "D" or fy > 2026:
            continue
        office = str(row["reporting_id"]).strip().zfill(7)
        start = 2004 + 4 * ((fy - 2004) // 4)
        rows[row["activity_nr"]] = {
            "program": STATE_PLAN if office[2] == "5" else FEDERAL, "fiscal_year": fy,
            "period": f"FY{start}-FY{min(start + 3, 2026)}", "state": row["site_state"],
            "private": row["owner_type"] == "A", "type": kind[row["activity_nr"]], "activity_nr": row["activity_nr"],
            "code": row["naics_code"], "opened": opened, "office": office,
            "days": (first[row["activity_nr"]] - opened).days if row["activity_nr"] in first else None}
    return list(rows.values())


@pytest.fixture(scope="module")
def raw_waits(raw_inspections):
    """The inspections that have a wait."""
    return [row for row in raw_inspections if row["days"] is not None]


# --- The tables ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def computed(stage7, waits):
    frame = stage7.load_waits_for_the_fourteen_ways()
    ways, cuts, inspections = stage7.wait_fourteen_ways(frame), stage7.wait_cuts(waits), stage7.analysis.inspections()
    return dict(zip(TABLES, (
        stage7.wait_by_period(waits), stage7.near_six_months(waits), stage7.by_weekday(inspections),
        stage7.store_years(), cuts, ways, stage7.fourteen_ways_summary(frame, ways), stage7.wait_last_period(waits),
        stage7.wait_by_length(inspections, waits), stage7.wait_range_by_office(waits, cuts))))


def assert_same(frame, on_disk):
    pd.testing.assert_frame_equal(frame.reset_index(drop=True), on_disk, check_dtype=False)


def test_the_tables_on_disk_are_what_the_script_computes(computed):
    assert {p.stem for p in DERIVED.glob("stage7_*.csv")} == set(TABLES)
    for name, frame in computed.items():
        assert_same(frame, table(name))


@pytest.mark.parametrize("name", TABLES)
def test_control_one_changed_cell_of_a_table_is_found(name, computed):
    """The last count in the table's last row is one too high, so it is not what the script computes."""
    changed = table(name)
    column = [c for c in changed if pd.api.types.is_integer_dtype(changed[c])][-1]
    changed.loc[changed.index[-1], column] += 1
    with pytest.raises(AssertionError):
        assert_same(computed[name], changed)


def periods_that_differ(on_disk, rows):
    """The program-periods whose count or median is not what these waits give."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["program"], row["period"]].append(row["days"])
    theirs = {(r.program, r.period): (r.cited_inspections, r.median_wait_days) for r in on_disk.itertuples()}
    mine = {key: (len(days), median(days)) for key, days in groups.items()}
    return sorted(key for key in {*theirs, *mine} if theirs.get(key) != mine.get(key))


def test_control_one_inspection_moved_to_another_period(raw_waits):
    """Both periods change: one has an inspection too few and the other one too many."""
    place = next(n for n, r in enumerate(raw_waits) if (r["program"], r["period"]) == (STATE_PLAN, FIRST))
    moved = [*raw_waits[:place], {**raw_waits[place], "period": RECENT}, *raw_waits[place + 1:]]
    assert periods_that_differ(table("stage7_wait_by_period"), moved) == [(STATE_PLAN, FIRST), (STATE_PLAN, RECENT)]


def test_the_waits_by_period_from_the_raw_files_alone(raw_waits):
    on_disk = table("stage7_wait_by_period")
    assert periods_that_differ(on_disk, raw_waits) == []
    last = on_disk["period"] == f"FY2024-FY{series.provisional_fy()}"
    assert last.sum() == 2 and (on_disk["includes_provisional_year"] == last).all()


def test_the_first_way_of_the_fourteen_is_the_table_by_period(stage7):
    periods, cuts, ways = (table(f"stage7_{name}") for name in ("wait_by_period", "wait_cuts", "wait_fourteen_ways"))
    stage7.check_the_same_waits(periods, cuts, ways)
    moved = periods.copy()
    moved.loc[0, "median_wait_days"] += 0.5          # control: half a day is enough
    with pytest.raises(ValueError, match="not the table of waits by period"):
        stage7.check_the_same_waits(moved, cuts, ways)


def test_the_fourteen_ways_are_the_list_already_fixed():
    """The same checks, labels, blocks and order as the published list, for both comparisons and programs."""
    keys = ["check", "check_label", "block_years", "program", "comparison", "first_block", "recent_block"]
    ways, fixed = table("stage7_wait_fourteen_ways"), table("stage6_sensitivity")
    assert ways["check"].nunique() == 14 and len(ways) == 14 * 2 * 2
    assert_same(ways[keys], fixed[keys])
    with pytest.raises(AssertionError):             # control: a way left out of the list
        assert_same(ways.loc[ways["check"] != "5a", keys], fixed[keys])


def sets_in_the_raw_files(rows):
    """{(program, comparison): {way: the inspections compared}}, built from the raw waits. A way is written
    here as what it keeps, and a block by its first and last year."""
    groups = pd.read_csv(DERIVED / "stage6_name_group_by_record.csv").set_index("activity_nr")["name_group"].to_dict()
    blocks = {4: ((2004, 2007), (2020, 2023), (2024, 2026)), 2: ((2004, 2005), (2024, 2025), (2026, 2026)),
              3: ((2004, 2006), (2022, 2024), (2025, 2026)), 5: ((2004, 2008), (2019, 2023), (2024, 2026)),
              6: ((2004, 2009), (2016, 2021), (2022, 2026))}
    group = lambda r: groups.get(r["activity_nr"], "")          # noqa: E731
    ways = {"0": (4, lambda r: True), "1": (4, lambda r: r["fiscal_year"] not in (2020, 2021)),
            "2": (4, lambda r: r["state"] != "PR"), "3": (4, lambda r: True),    # no such record has a citation
            "4a": (2, lambda r: True), "4b": (3, lambda r: True), "4c": (5, lambda r: True), "4d": (6, lambda r: True),
            "5a": (4, lambda r: r["code"] == "445120"), "5b": (4, lambda r: r["code"] == "447110"),
            "6a": (4, lambda r: group(r) != "truck_stops"), "6b": (4, lambda r: group(r) != "dollar_and_pharmacy"),
            "6c": (4, lambda r: group(r) != "warehouse_and_office"), "6d": (4, lambda r: not group(r))}
    found = defaultdict(dict)
    for program in (FEDERAL, STATE_PLAN):
        for way, (length, keeps) in ways.items():
            kept = [r for r in rows if r["program"] == program and keeps(r)]
            first, before, last = (frozenset(r["activity_nr"] for r in kept if start <= r["fiscal_year"] <= end)
                                   for start, end in blocks[length])
            found[program, "block before the last"][way] = (first, before)
            found[program, "last block"][way] = (first, last)
    return found


def summary_problems(summary, rows):
    sets, problems = sets_in_the_raw_files(rows), []
    for r in summary.itertuples():
        made = sets[r.program, r.comparison]
        enough = {way for way, pair in made.items() if min(map(len, pair)) >= stats.MIN_CELL}
        right = (len(made), len(enough), " ".join(way for way in made if way not in enough), len(set(made.values())),
                 len({made[way] for way in enough}),
                 " ".join(way for way in made if way != "0" and made[way] == made["0"]))
        if right != (r.ways_run, r.ways_with_a_change, r.ways_with_too_few_inspections, r.different_sets_of_inspections,
                     r.different_sets_with_a_change, r.ways_on_the_same_inspections_as_the_first):
            problems.append((r.program, r.comparison))
    return problems


def test_how_many_different_sets_the_fourteen_ways_make(raw_waits):
    """Counted again from the raw files. No record marked No Inspection has a citation, so way 3 is way 0."""
    summary, ways = table("stage7_wait_fourteen_ways_summary"), table("stage7_wait_fourteen_ways")
    assert len(summary) == 4 and summary_problems(summary, raw_waits) == []
    for r in summary.itertuples():
        part = ways[(ways["program"] == r.program) & (ways["comparison"] == r.comparison)]
        assert r.ways_where_the_rise_holds == int(part["rise_holds"].sum())
    # Control: called fourteen separate tests, which is wrong in every row.
    wrong = summary.assign(different_sets_of_inspections=14)
    assert len(summary_problems(wrong, raw_waits)) == 4


def test_the_last_period_without_the_very_recent_inspections(raw_waits):
    """From the raw files: opened on or after the day that stage 6 stops at, 210 days before the pull."""
    def problems(on_disk):
        found = []
        for r in on_disk.itertuples():
            part = [w for w in raw_waits if (w["program"], w["period"]) == (r.program, r.period)]
            older = [w["days"] for w in part if w["opened"] < date.fromisoformat(r.too_recent_from)]
            if (r.cited_inspections, r.median_wait_days, r.too_recent, r.cited_inspections_without_them,
                    r.median_wait_days_without_them) != (len(part), median(w["days"] for w in part),
                                                         len(part) - len(older), len(older), median(older)):
                found.append(r.program)
        return found
    last = table("stage7_wait_last_period")
    assert set(last["too_recent_from"]) == {series.citation_cutoff().strftime("%Y-%m-%d")}
    assert problems(last) == []
    assert problems(last.assign(too_recent_from="2026-05-26")) == [FEDERAL, STATE_PLAN]   # control: a month later


def lengths_that_differ(on_disk, rows):
    """The program-periods whose counts or shares are not what these inspections give. The shares are worked out
    in whole numbers: tenths of a percent, a half rounded up."""
    counts = defaultdict(Counter)
    for row in rows:
        early, late = (row["days"] is not None and row["days"] < 31), (row["days"] or 0) >= 61
        counts[row["program"], row["period"]].update(every=1, early=early, late=late)

    def tenths(k, n):
        return (2000 * k + n) // (2 * n) / 10
    mine = {key: (c["every"], c["early"], tenths(c["early"], c["every"]), c["late"], tenths(c["late"], c["every"]))
            for key, c in counts.items()}
    theirs = {(r.program, r.period): (r.inspections, r.first_cited_within_30_days, r.first_cited_within_30_days_pct,
                                      r.first_cited_after_day_60, r.first_cited_after_day_60_pct)
              for r in on_disk.itertuples()}
    return sorted(key for key in {*theirs, *mine} if theirs.get(key) != mine.get(key))


def test_the_counts_by_length_of_wait_from_the_raw_files_alone(raw_inspections, raw_waits):
    lengths = table("stage7_wait_by_length")
    assert len(lengths) == 12 and lengths_that_differ(lengths, raw_inspections) == []
    provisional = lengths["period"] == f"FY2024-FY{series.provisional_fy()}"
    assert (lengths["includes_provisional_year"] == provisional).all()
    # Control: the shares taken of the cited inspections alone, which is wrong in every row.
    assert len(lengths_that_differ(lengths, raw_waits)) == 12


@pytest.mark.parametrize("day", [30, 60])
def test_control_one_wait_a_day_longer_moves_a_count_by_length(day, raw_inspections):
    """An inspection first cited on day 30 is early and one on day 31 is not; day 60 is not late and day 61 is."""
    place = next(n for n, r in enumerate(raw_inspections) if r["days"] == day)
    row = raw_inspections[place]
    later = [*raw_inspections[:place], {**row, "days": day + 1}, *raw_inspections[place + 1:]]
    assert lengths_that_differ(table("stage7_wait_by_length"), later) == [(row["program"], row["period"])]


# --- The rule behind the twelve cuts --------------------------------------------------------

def cuts_by_the_rule(rows):
    """{(program, kind, recorded value): (waits in the first period, waits in the recent one)} for every
    cut that the rule allows."""
    found = {}
    for program in (FEDERAL, STATE_PLAN):
        both = [r for r in rows if r["program"] == program and r["period"] in (FIRST, RECENT)]

        def keep(kind, value, chosen):
            found[program, kind, value] = tuple(
                [r["days"] for r in chosen if r["period"] == period] for period in (FIRST, RECENT))
        keep("all", "", both)
        if any(not r["private"] for r in both):
            keep("employer", "A", [r for r in both if r["private"]])
        keep("years", "", [r for r in both if r["fiscal_year"] not in (2020, 2021)])
        for kind, column in (("type of inspection", "type"), ("state", "state")):
            counts = Counter((r[column], r["period"]) for r in both)
            for value in {value for value, _ in counts}:
                if min(counts[value, FIRST], counts[value, RECENT]) >= stats.MIN_CELL:
                    keep(kind, value, [r for r in both if r[column] == value])
    return found


def cuts_that_break_the_rule(cut_table, rows):
    allowed = set(cuts_by_the_rule(rows))
    listed = list(zip(cut_table["program"], cut_table["kind"], cut_table["recorded_as"]))
    problems = [f"not allowed by the rule: {cut}" for cut in listed if cut not in allowed]
    problems += [f"left out: {cut}" for cut in sorted(allowed - set(listed))]
    return problems + [f"twice: {cut}" for cut, n in Counter(listed).items() if n > 1]


def test_no_other_type_or_state_qualifies_for_a_cut(raw_waits):
    cut_table = table("stage7_wait_cuts")
    assert len(cut_table) == 12 and cuts_that_break_the_rule(cut_table, raw_waits) == []
    allowed = cuts_by_the_rule(raw_waits)
    for r in cut_table.itertuples():
        first, recent = allowed[r.program, r.kind, r.recorded_as]
        assert (r.inspections_first, r.inspections_recent) == (len(first), len(recent)), r.cut
        assert (r.median_first_days, r.median_recent_days) == (median(first), median(recent)), r.cut
        assert r.change_days == median(recent) - median(first) and r.change_drawn


def test_control_a_cut_that_breaks_the_rule_is_found(raw_waits):
    """Michigan has enough cited inspections in the first period and too few in the recent one."""
    cut_table = table("stage7_wait_cuts")
    planted = cut_table.iloc[[-1]].assign(cut="MI", recorded_as="MI")
    assert cuts_that_break_the_rule(pd.concat([cut_table, planted]), raw_waits) == [
        "not allowed by the rule: ('state_plan', 'state', 'MI')"]
    assert cuts_that_break_the_rule(cut_table.iloc[:-1], raw_waits) == ["left out: ('state_plan', 'state', 'WA')"]


def test_state_plans_with_private_employers_only_is_every_cited_inspection(raw_waits):
    """So it has no row. For federal OSHA it is not the same, so it has one."""
    both = [r for r in raw_waits if r["period"] in (FIRST, RECENT)]
    assert all(r["private"] for r in both if r["program"] == STATE_PLAN)
    assert not all(r["private"] for r in both if r["program"] == FEDERAL)
    # Control: one State Plan inspection at a public employer, and the table would lack a cut.
    public = next(r for r in both if r["program"] == STATE_PLAN)
    planted = [{**r, "private": False} if r is public else r for r in raw_waits]
    assert cuts_that_break_the_rule(table("stage7_wait_cuts"), planted) == ["left out: ('state_plan', 'employer', 'A')"]
    private = table("stage7_wait_cuts").query("cut == 'Private employers'")
    assert list(private["program"]) == [FEDERAL]


# --- The range, and when a rise holds --------------------------------------------------------

def test_the_range_is_the_one_described(stage7):
    """Written out as a loop: one generator from seed 7, the first period's resamples drawn first."""
    first, recent = [9, 3, 4, 4, 30, 12, 7], [20, 41, 8, 15, 15, 60]
    rng = np.random.default_rng(7)
    a = [median(rng.choice(sorted(first), size=len(first))) for _ in range(10_000)]
    b = [median(rng.choice(sorted(recent), size=len(recent))) for _ in range(10_000)]
    expected = np.percentile(np.array(b) - np.array(a), [2.5, 97.5])
    assert stage7.change_range(first, recent) == tuple(expected)
    assert stage7.change_range(first[::-1], recent) == tuple(expected)        # the order given does not matter
    rng = np.random.default_rng(7)                                             # control: the recent period first
    b = [median(rng.choice(sorted(recent), size=len(recent))) for _ in range(10_000)]
    a = [median(rng.choice(sorted(first), size=len(first))) for _ in range(10_000)]
    assert (np.array(b) - np.array(a)).sum() != 0
    assert list(stage7.resampled_medians(np.random.default_rng(7), np.array(sorted(first)))) != a


def office_ranges_that_differ(on_disk, rows, unit="office"):
    """The programs whose range drawn by office, or number of offices, is not what these waits give. Written out
    as a loop over lists: an office that is drawn adds all its waits to the period each belongs to."""
    found = []
    for r in on_disk.itertuples():
        offices = defaultdict(lambda: {FIRST: [], RECENT: []})
        for row in rows:
            if row["program"] == r.program and row["period"] in (FIRST, RECENT):
                offices[row[unit]][row["period"]].append(row["days"])
        names, changes = sorted(offices), []
        for draw in np.random.default_rng(7).integers(0, len(names), size=(10_000, len(names))).tolist():
            first, recent = [], []
            for n in draw:
                first += offices[names[n]][FIRST]
                recent += offices[names[n]][RECENT]
            changes.append(median(recent) - median(first))
        low, high = np.percentile(changes, [2.5, 97.5])
        if (r.offices, r.range_by_office_low_days, r.range_by_office_high_days) != (
                len(names), round(low, 1), round(high, 1)):
            found.append(r.program)
    return found


def test_the_ranges_drawn_by_office_from_the_raw_files_alone(raw_waits):
    ranges, cuts = table("stage7_wait_range_by_office"), table("stage7_wait_cuts")
    assert list(ranges["program"]) == [FEDERAL, STATE_PLAN] and office_ranges_that_differ(ranges, raw_waits) == []
    shared = ["program", "first_period", "recent_period", "change_days", "range_low_days", "range_high_days"]
    assert_same(ranges[shared], cuts.loc[cuts["kind"] == "all", shared].reset_index(drop=True))
    # Controls: whole states drawn in place of offices; and inspections one by one, called offices.
    assert office_ranges_that_differ(ranges, raw_waits, unit="state") == [FEDERAL, STATE_PLAN]
    assert office_ranges_that_differ(ranges, raw_waits, unit="activity_nr") == [FEDERAL, STATE_PLAN]


def test_a_rise_holds_only_if_the_whole_range_is_above_zero(stage7):
    same = stage7.change_columns(np.full(20, 30), np.full(20, 30))
    assert (same["change_days"], same["range_low_days"], same["rise_holds"]) == (0.0, 0.0, False)
    up = stage7.change_columns(np.full(20, 30), np.full(20, 31))
    assert (up["change_days"], up["range_low_days"], up["range_high_days"], up["rise_holds"]) == (1.0, 1.0, 1.0, True)
    down = stage7.change_columns(np.full(20, 31), np.full(20, 30))
    assert down["change_days"] == -1.0 and not down["rise_holds"]
    for name in ("stage7_wait_cuts", "stage7_wait_fourteen_ways"):
        shown = table(name).query("change_drawn")
        assert shown.loc[shown["range_low_days"] > 0, "rise_holds"].all(), name
        assert not shown.loc[shown["range_low_days"] < 0, "rise_holds"].any(), name


def test_control_under_twenty_inspections_has_counts_and_no_change(stage7):
    row = stage7.change_columns(np.full(19, 30), np.full(50, 90))
    assert row == {"inspections_first": 19, "inspections_recent": 50, "change_drawn": False, "rise_holds": False}
    for name in ("stage7_wait_cuts", "stage7_wait_fourteen_ways"):
        rows = table(name)
        small = (rows["inspections_first"] < 20) | (rows["inspections_recent"] < 20)
        assert (rows["change_drawn"] == ~small).all() and rows.loc[small, "change_days"].isna().all()


# --- The wait, and the counts beside it, on cases worked by hand -------------------------------

def test_the_wait_is_to_the_first_citation_that_was_not_deleted(stage7):
    records = pd.DataFrame({"activity_nr": [1, 2, 3], "opened": pd.to_datetime(["2020-01-01"] * 3)})
    citations = pd.DataFrame({"activity_nr": [1, 1, 2], "delete_flag": [None] * 3,
                              "issuance_date": ["2020-02-01T00:00:00", "2020-01-11T00:00:00", "2020-01-02T00:00:00"]})
    found = stage7.add_wait(records, citations)
    assert dict(zip(found["activity_nr"], found["days"])) == {1: 10, 2: 1}       # 3 has no citation: no wait
    with pytest.raises(ValueError, match="deleted citation"):
        stage7.add_wait(records, citations.assign(delete_flag="X"))
    with pytest.raises(ValueError, match="before its inspection"):
        stage7.add_wait(records, citations.assign(issuance_date="2019-12-31"))


def test_a_median_keeps_its_half_day(stage7):
    frame = pd.DataFrame({"program": FEDERAL, "period": FIRST, "days": [10, 11]})
    assert stage7.wait_by_period(frame)["median_wait_days"].tolist() == [10.5]
    assert stage7.wait_by_period(frame.assign(days=[10, 12]))["median_wait_days"].tolist() == [11.0]    # and only then


def test_the_two_windows_near_six_months_are_eighteen_days_each(stage7):
    days = [148, 149, 166, 167, 184, 185]
    row = stage7.near_six_months(pd.DataFrame({"program": FEDERAL, "days": days})).iloc[0]
    assert row["first_citations_in_days_149_to_166"] == 2 and row["first_citations_in_days_167_to_184"] == 2


def test_every_inspection_has_a_weekday(stage7):
    weekdays = table("stage7_weekday")
    inspections = stage7.analysis.inspections()
    assert len(weekdays) == 14 and weekdays["inspections"].sum() == len(inspections)
    with pytest.raises(ValueError, match="do not add up"):         # control: a program that is not one of the two
        stage7.by_weekday(inspections.assign(program=["other", *inspections["program"][1:]]))


def test_store_years_are_stage_4s_counts_divided(stage7):
    """Rounded to a whole number, a half up; every state with 20 or more inspections, and both programs."""
    assert [stage7.whole(n, 2) for n in (4, 5, 7)] == [2, 3, 4] and stage7.whole(10, 4) == 3
    stores = table("stage7_store_years")
    states, programs = table("stage4_rates_by_state"), table("stage4_rates_by_program")
    by_state = stores[stores["level"] == "state"]
    assert set(by_state["state"]) == set(states.loc[states["inspections"].astype(int) >= 20, "state"])
    for rows, published, key in ((by_state, states, "state"),
                                 (stores[stores["level"] == "program"], programs, "program")):
        counts = published.set_index(key)
        for r in rows.itertuples():
            theirs = counts.loc[getattr(r, key)]
            assert (r.inspections, r.establishment_years) == (theirs["inspections"], theirs["establishment_years"])
            assert abs(r.store_years_per_inspection - r.establishment_years / r.inspections) <= 0.5


# --- The dashboard's queries ---------------------------------------------------------------------

run_sql = load_script("run_sql")


@pytest.fixture(scope="module")
def model():
    db = duckdb.connect()
    db.execute(f"SET file_search_path = '{ROOT}'")
    for name in run_sql.MODEL:
        db.execute((ROOT / "sql" / f"{name}.sql").read_text())
    yield db
    db.close()


def test_the_view_of_waits_holds_the_scripts_rows(model, waits):
    """Every column of every cited inspection, against the Python route."""
    rows = model.execute("SELECT activity_nr, program, state, fiscal_year, is_private_employer, insp_type, days "
                         "FROM waits").fetchall()
    assert len(rows) == len(waits) and set(rows) == {
        (int(r.activity_nr), r.program, r.site_state, int(r.fiscal_year), bool(r.private_employer), r.insp_type,
         int(r.days)) for r in waits.itertuples()}
    later = waits.assign(days=[waits["days"].iloc[0] + 1, *waits["days"].iloc[1:]])           # control: one day more
    assert set(rows) != {(int(r.activity_nr), r.program, r.site_state, int(r.fiscal_year), bool(r.private_employer),
                          r.insp_type, int(r.days)) for r in later.itertuples()}


def test_every_dashboard_query_equals_its_python_table(model):
    results, problems = run_sql.run_store_hours(model, DERIVED)
    assert problems == []
    assert {name: len(rows) for name, (_, rows) in results.items()} == {
        "store_hours/1_week": 7, "store_hours/2_six_months": 2, "store_hours/3_years": 6,
        "store_hours/4_centuries": int((table("stage7_store_years")["level"] == "state").sum()),
        "store_hours/5_checks": 12}


def test_states_with_equal_store_years_are_in_the_order_the_query_gives(model):
    """4_centuries.sql orders equal values by state, and `make sql` compares its rows in the order they come."""
    name = "store_hours/4_centuries"
    columns, rows = run_sql.run_file(model, name)
    plain = [[run_sql.plain(v) for v in row] for row in rows]
    assert run_sql.compare(name, (columns, plain), run_sql.store_hours_table(name, DERIVED)) == []
    place = [row[0] for row in plain].index("KY")
    assert plain[place + 1] == ["VA", plain[place][1]]
    plain[place:place + 2] = plain[place + 1], plain[place]                   # control: the equal two change places
    assert len(run_sql.compare(name, (columns, plain), run_sql.store_hours_table(name, DERIVED))) == 2


def test_the_clock_has_one_row_for_each_inspection_and_no_result_file(model, stage7):
    columns, rows = run_sql.run_file(model, run_sql.CLOCK)
    assert columns == ["opened_on", "program"] and len(rows) == len(stage7.analysis.inspections())
    assert not (ROOT / "data" / "sql" / f"{run_sql.CLOCK}.csv").exists()


def test_control_an_inspection_the_clock_does_not_have():
    """One inspection is taken out of the raw files: the clock is a row short, and says so."""
    _, problems = run_sql.run(faults={"00_load": "DELETE FROM raw_inspections WHERE activity_nr = (SELECT "
                                      "min(activity_nr) FROM raw_inspections WHERE insp_scope <> 'D' AND "
                                      "open_date < '2020-01-01')"})
    assert "store_hours/0_clock: 3656 rows from the SQL, 3657 inspections in the table by weekday" in problems


def test_the_twelve_lines_of_checks_are_the_twelve_cuts():
    columns, checks = run_sql.read_table("checks", ROOT / "sql" / "store_hours")
    cells = [dict(zip(columns, check)) for check in checks]
    cuts = table("stage7_wait_cuts")
    assert Counter(run_sql.cut_of(c["program"], c["where"]) for c in cells) == Counter(
        zip(cuts["program"], cuts["kind"], cuts["recorded_as"]))
    # The file as the dashboard shows it is the query of the first line.
    assert (ROOT / "sql" / "store_hours" / "5_checks.sql").read_text().splitlines()[-1] == f"WHERE {cells[0]['where']};"
    with pytest.raises(ValueError, match="no cut in stage7_wait_cuts"):
        run_sql.cut_of("federal", "program = 'federal' AND days > 30")


def test_the_counts_and_medians_under_each_change_are_the_same_in_the_sql(model):
    """5_checks.sql returns only the change. The counts and the two medians beneath each of the twelve, in the
    Python table, are counted again in the SQL's model."""
    def problems(cuts):
        cuts, found = cuts.set_index(["program", "kind", "recorded_as"]), []
        columns, checks = run_sql.read_table("checks", ROOT / "sql" / "store_hours")
        for cell in (dict(zip(columns, check)) for check in checks):
            row = cuts.loc[run_sql.cut_of(cell["program"], cell["where"])]
            if model.execute(f"""
                SELECT count(*) FILTER (WHERE period = '{FIRST}'), count(*) FILTER (WHERE period = '{RECENT}'),
                       median(days) FILTER (WHERE period = '{FIRST}'), median(days) FILTER (WHERE period = '{RECENT}')
                FROM waits JOIN dim_year USING (fiscal_year) WHERE {cell["where"]}""").fetchone() != (
                    row["inspections_first"], row["inspections_recent"], row["median_first_days"],
                    row["median_recent_days"]):
                found.append(cell["label"])
        return found
    cuts = table("stage7_wait_cuts")
    assert problems(cuts) == []
    cuts.loc[cuts["cut"] == "WA", ["median_first_days", "median_recent_days"]] += 1     # control: the same change
    assert problems(cuts) == ["Washington alone"]


def test_store_years_by_program_equal_the_rows_by_program(tmp_path):
    """41 has its own comparison, because its table also has rows by state."""
    results, problems = run_sql.run()
    assert problems == [] and len(results[run_sql.STORE_YEARS][1]) == 2
    columns, rows = run_sql.read_table("stage7_store_years", DERIVED)
    place = columns.index("store_years_per_inspection")
    assert rows[0][:2] == ["program", FEDERAL]
    rows[0][place] = str(int(rows[0][place]) + 1)                    # control: one store-year more
    run_sql.write({"stage7_store_years": (columns, rows)}, tmp_path)
    problems = run_sql.compare(run_sql.STORE_YEARS, results[run_sql.STORE_YEARS], run_sql.store_years_table(tmp_path))
    assert len(problems) == 1 and "store_years_per_inspection" in problems[0]


@pytest.mark.parametrize("fault, check", [
    ("UPDATE raw_citations SET issuance_date = '1990-01-01' WHERE activity_nr = (SELECT min(activity_nr) FROM "
     "raw_citations JOIN raw_inspections USING (activity_nr) WHERE delete_flag IS NULL AND insp_scope <> 'D')",
     "a wait is negative"),
    ("DELETE FROM raw_inspection_types WHERE activity_nr = (SELECT min(activity_nr) FROM raw_citations "
     "JOIN raw_inspections USING (activity_nr) WHERE delete_flag IS NULL AND insp_scope <> 'D')",
     "a wait has no type of inspection"),
])
def test_control_each_quality_check_of_the_waits_finds_its_fault(fault, check):
    results, problems = run_sql.run(faults={"00_load": fault})
    assert {row[0]: row[1] for row in results[run_sql.QUALITY_WAITS][1]}[check] == "1"
    assert any(line.startswith(f"{run_sql.QUALITY_WAITS}: {check}: 1 ") for line in problems)


@pytest.mark.parametrize("name", list(run_sql.STORE_HOURS))
def test_control_one_changed_number_of_a_python_table_is_found(name, model, tmp_path):
    """One number in the table behind each query is raised by one: one problem, and it names that query."""
    column = {"stage7_weekday": "inspections", "stage6_citation_lag": "longest_days",
              "stage7_wait_by_period": "median_wait_days", "stage7_store_years": "store_years_per_inspection",
              "stage7_wait_cuts": "change_days"}[run_sql.STORE_HOURS[name]]
    for source in {*run_sql.STORE_HOURS.values()}:
        columns, rows = run_sql.read_table(source, DERIVED)
        if source == run_sql.STORE_HOURS[name]:
            place = columns.index(column)
            rows[-1][place] = run_sql.plain(float(rows[-1][place]) + 1)
        run_sql.write({source: (columns, rows)}, tmp_path)
    problems = [line for line in run_sql.run_store_hours(model, tmp_path)[1] if not line.startswith(run_sql.CLOCK)]
    assert len(problems) == 1 and problems[0].startswith(f"{name}, row ")


# --- Controls on the raw files: each planted error is seen where its reason says ------------------

FEDERAL_WAITS = """(
    SELECT i.activity_nr, i.open_date, min(c.issuance_date) - i.open_date AS days
    FROM raw_inspections i JOIN raw_citations c USING (activity_nr)
    WHERE c.delete_flag IS NULL AND i.insp_scope <> 'D' AND substr(lpad(i.reporting_id, 7, '0'), 3, 1) <> '5'
    GROUP BY i.activity_nr, i.open_date)"""


def test_control_one_changed_citation_date():
    """One federal inspection was first cited on day 166. Its citations are dated a day later, so its wait leaves
    the 18 days before and enters the window near six months. No median is near it, so nothing else changes."""
    _, problems = run_sql.run(faults={"00_load": f"""
        UPDATE raw_citations SET issuance_date = issuance_date + 1
        WHERE activity_nr = (SELECT min(activity_nr) FROM {FEDERAL_WAITS} WHERE days = 166)"""})
    assert problems == [
        "40_near_six_months, row 1 (federal 499), first_citations_in_days_149_to_166: SQL '17', published '18'",
        "40_near_six_months, row 1 (federal 499), first_citations_in_days_167_to_184: SQL '45', published '44'"]


def test_control_one_inspection_moved_to_another_period_in_the_sql():
    """One federal inspection with a long wait, and its citations, are dated four years later. Its wait is the same,
    but it leaves one period for the next, so the federal median of both periods changes."""
    _, problems = run_sql.run(faults={"00_load": f"""
        CREATE TEMP TABLE moved AS SELECT min(activity_nr) AS activity_nr FROM {FEDERAL_WAITS}
            WHERE days > 100 AND open_date BETWEEN '2019-10-01' AND '2021-09-30';
        UPDATE raw_inspections SET open_date = open_date + 1461 WHERE activity_nr IN (FROM moved);
        UPDATE raw_citations SET issuance_date = issuance_date + 1461 WHERE activity_nr IN (FROM moved)"""})
    medians = [line for line in problems if line.startswith("store_hours/3_years")]
    assert [re.search(r"\((FY\S+) .*\), (\w+):", line).groups() for line in medians] == [
        (RECENT, "federal"), ("FY2024-FY2026", "federal")]
    assert any(line.startswith("store_hours/5_checks, row 1 ") for line in problems)
    assert not any(line.startswith(("40_", "store_hours/2_", "90_", "91_")) for line in problems)


# --- The queries as the dashboard shows them --------------------------------------------------------

# The sha256 of each file as the dashboard shows it. `make sql` finds a query that returns something else; only
# this finds a changed comment or a changed layout. Change a hash only when the dashboard itself has changed.
AS_SHOWN = {
    "0_clock.sql": "b22bd0c7a2ad69266158fc02c4956b5ef068952c9dd607ffe30f3e1205e4d531",
    "1_week.sql": "8ac4f2a63daf917343c7a54e1f08cf169248770d0e8a1d1b67a0022c04a6ad60",
    "2_six_months.sql": "cf7ca99f3784230e46be868fb94c0d49d50c3757f1a2ae1d45f8432b1410a6f4",
    "3_years.sql": "e2ff6d54fbf719a552b39de63b2cccee5cbf802b7208ca3c56d42dd89cdc2b45",
    "4_centuries.sql": "40d89638edde8f004899f542f6078c2c3972bb027bbac31aa02d9d897ce2cd33",
    "5_checks.sql": "edea02909ea036c77a38d8caa575515b24db31392c61b260b053c96b57411d63",
    "checks.csv": "a9638b44f85d35f6db2bb9a27fb28cb7573cb646caf084879518a0f9fa57352c",
}


def queries_not_as_shown(folder):
    found = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.iterdir()}
    return sorted(name for name in {*found, *AS_SHOWN} if found.get(name) != AS_SHOWN.get(name))


def test_the_queries_are_the_ones_the_dashboard_shows():
    assert queries_not_as_shown(ROOT / "sql" / "store_hours") == []


@pytest.mark.parametrize("name, old, new", [
    ("3_years.sql", "one row per cited inspection", "one line per cited inspection"),      # a word of a comment
    ("1_week.sql", "AS federal", "AS Federal"),                                            # the case of a letter
    ("5_checks.sql", "  - median(days)", "- median(days)"),                                # two spaces
    ("checks.csv", "Oregon alone", "Oregon only"),                                         # a label
])
def test_control_one_changed_word_in_a_query_is_found(name, old, new, tmp_path):
    """Each change leaves what the query returns as it was, so only the hash can see it."""
    folder = tmp_path / "store_hours"
    shutil.copytree(ROOT / "sql" / "store_hours", folder)
    text = (folder / name).read_text()
    assert text.count(old) == 1
    (folder / name).write_text(text.replace(old, new))
    assert queries_not_as_shown(folder) == [name]


# --- What docs/results.md says --------------------------------------------------------------------------

RESULTS = (ROOT / "docs" / "results.md").read_text()
HEADING = "### How long the first citation takes\n"
LABEL = {FEDERAL: "Federal OSHA", STATE_PLAN: "State Plans"}
SIDE = {"block before the last": "earlier", "last block": "latest"}
NUMBER = {2: "two", 3: "three", 12: "twelve", 14: "fourteen"}
CUT_LABEL = {"all": "Every cited inspection", "employer": "Private employers only", "years": "Without FY2020 and FY2021",
             "B": "Complaint inspections", "C": "Referral inspections", "H": "Planned inspections",
             "CA": "California", "OR": "Oregon", "WA": "Washington"}


def in_words(period):
    start, end = period.split("-")
    return start if start == end else f"{start} to {end}"


def change(row):
    if not row["change_drawn"]:
        return f"no change shown ({row['inspections_first']} and {row['inspections_recent']} inspections)"
    return f"{row['change_days']:+.1f} ({row['range_low_days']:+.1f} to {row['range_high_days']:+.1f})"


def sentences(stage7):
    """Every phrase of the section that holds a number, or a claim that a table decides, each built from its table."""
    periods = table("stage7_wait_by_period")
    wait = periods.set_index(["program", "period"])["median_wait_days"]
    lag = table("stage6_citation_lag").set_index("program")["inspections_with_a_citation"].astype(int)
    yield (f"**For federal OSHA the median wait for a first citation was {wait[FEDERAL, FIRST]:g} days in "
           f"{in_words(FIRST)} and {wait[FEDERAL, RECENT]:g} in {in_words(RECENT)}. For State Plans it was "
           f"{wait[STATE_PLAN, FIRST]:g} and {wait[STATE_PLAN, RECENT]:g}, but the rise does not show in every part")
    yield f"{lag[FEDERAL]:,} federal inspections and {lag[STATE_PLAN]:,} State Plan ones"
    yield "| | " + " | ".join(in_words(r.period) + (" (provisional)" if r.includes_provisional_year else "")
                              for r in periods[periods["program"] == FEDERAL].itertuples()) + " |"
    for program, part in periods.groupby("program"):
        yield f"| {LABEL[program]} | " + " | ".join(
            f"{r.median_wait_days:g} ({r.cited_inspections})" for r in part.itertuples()) + " |"
    last = table("stage7_wait_last_period").set_index("program")
    f, p = last.loc[FEDERAL], last.loc[STATE_PLAN]
    day = pd.Timestamp(f["too_recent_from"])
    yield (f"**The last period includes {f['too_recent'] + p['too_recent']} very recent inspections,** "
           f"{f['too_recent']} federal and {p['too_recent']} State Plan. They were opened on or after "
           f"{day.day} {day:%B %Y}.")
    yield (f"Without them the federal median is {f['median_wait_days_without_them']:g} days and not "
           f"{f['median_wait_days']:g}, on {f['cited_inspections_without_them']} inspections, and the State Plan median "
           f"is {p['median_wait_days_without_them']:g} and not {p['median_wait_days']:g}, on "
           f"{p['cited_inspections_without_them']}.")
    yield from sentences_on_length(stage7)
    yield sentence_on_offices(stage7)
    cuts = table("stage7_wait_cuts")
    yield f"**The {NUMBER[len(cuts)]} cuts.** Each one sets {in_words(RECENT)} against {in_words(FIRST)}"
    yield "The cuts were chosen after a first look at the wait, by one rule"
    yield "the years without " + " and ".join(f"FY{fy}" for fy in series.PANDEMIC_FYS)
    yield f"with {stats.MIN_CELL} or more cited inspections in both periods. No other type or state has that many."
    low, high = stage7.RANGE_PERCENTILES
    yield f"The range in brackets is a {high - low:g}% range."
    yield f"drawn again {stage7.RESAMPLES:,} times"
    yield "the ranges are made in Python only"
    label = {r["cut"]: CUT_LABEL.get(r["recorded_as"], CUT_LABEL.get(r["kind"])) for _, r in cuts.iterrows()}
    for _, r in cuts.iterrows():
        yield (f"| {LABEL[r['program']]} | {label[r['cut']]} | {r['inspections_first']} and {r['inspections_recent']} | "
               f"{r['median_first_days']:g} and {r['median_recent_days']:g} | {change(r)} | "
               f"{'yes' if r['rise_holds'] else 'no'} |")
    fails = cuts[~cuts["rise_holds"]]
    assert set(fails["program"]) == {STATE_PLAN}
    yield f"The rise does not hold in {NUMBER[len(fails)]} of the {NUMBER[len(cuts)]}, all of them State Plan cuts:"
    for _, r in fails.iterrows():
        yield f"- **{label[r['cut']]}:** {change(r)}."
    california, washington = (cuts[cuts["cut"] == state].iloc[0] for state in ("CA", "WA"))
    yield f"The first period has {california['inspections_first']} cited inspections."
    assert washington["median_first_days"] == washington["median_recent_days"]
    yield f"The median is {washington['median_first_days']:g} days in both periods."
    ways = table("stage7_wait_fourteen_ways")
    count = NUMBER[ways["check"].nunique()]
    yield f"**The {count} ways of counting.**"
    yield "with the same 95% range"
    yield f"A block with fewer than {stats.MIN_CELL} cited inspections shows its count and no change."
    for check, part in ways.groupby("check", sort=False):
        cell = {(r["program"], r["comparison"]): r for _, r in part.iterrows()}
        row = part.iloc[0]
        name = row["check_label"]
        if row["block_years"] != 4:
            name += (f": {in_words(part['recent_block'].iloc[0])} and {in_words(part['recent_block'].iloc[1])}, "
                     f"against {in_words(row['first_block'])}")
        yield f"| {check} | {name} | " + " | ".join(
            change(cell[program, side]) for program in LABEL for side in SIDE) + " |"
    summary = table("stage7_wait_fourteen_ways_summary")
    for r in summary.itertuples():
        few = r.ways_with_too_few_inspections.split()
        yield (f"| {LABEL[r.program]}, {SIDE[r.comparison]} | {r.ways_where_the_rise_holds} of the "
               f"{r.ways_with_a_change} ways that show a change"
               + (f" (not shown: {', '.join(few)})" if few else "") + f" | {r.different_sets_of_inspections}"
               + (f", and {r.different_sets_with_a_change} among the ways that show a change" if few else "") + " |")
    sets = summary.set_index(["comparison", "program"])["different_sets_of_inspections"]
    (before, latest) = SIDE
    assert sets.max() < ways["check"].nunique()
    yield f"- **They are not {count} separate tests.**"
    yield "so they compare the same waits as way 0."
    yield (f"In the earlier comparison the {count} ways make {sets[before, FEDERAL]} different sets of inspections for "
           f"federal OSHA and {sets[before, STATE_PLAN]} for State Plans. In the latest they make "
           f"{sets[latest, FEDERAL]} and {sets[latest, STATE_PLAN]}.")
    narrow = ways.loc[ways["range_low_days"].where(ways["rise_holds"]).idxmin()]
    assert (narrow["block_years"], narrow["program"], narrow["comparison"]) == (6, FEDERAL, before)
    assert narrow["range_low_days"] == 0.5                                             # "half a day above zero"
    yield ("- **The result with six-year blocks is narrow.** For federal OSHA, earlier, the change is "
           f"{change(narrow)}: the range starts half a day above zero.")
    yield "Way 0 is the table of medians above."
    windows = table("stage7_wait_near_six_months").set_index("program")
    before_it, near = (c for c in windows if c.startswith("first_citations"))
    start, end = stage7.SIX_MONTHS_WINDOW
    assert near.endswith(f"{start}_to_{end}")
    yield (f"For federal OSHA, {windows.loc[FEDERAL, near]} first citations were issued {start} to {end} days after the "
           f"opening, which is about six months, and {windows.loc[FEDERAL, before_it]} in the {end - start + 1} days "
           f"before that. For State Plans the counts are {windows.loc[STATE_PLAN, near]} and "
           f"{windows.loc[STATE_PLAN, before_it]}.")
    stores = table("stage7_store_years").query("level == 'program'").set_index("program")
    yield (f"Over {in_words(stores.loc[FEDERAL, 'years'])} there were "
           f"{stores.loc[FEDERAL, 'store_years_per_inspection']:,} store-years for each inspection of a private employer "
           f"in the states federal OSHA covers, and {stores.loc[STATE_PLAN, 'store_years_per_inspection']:,} in the "
           "State Plan states. This is the stage 4 rate")
    yield f"- {in_words(periods['period'].max())} is provisional."
    yield from LIMITS


def sentences_on_length(stage7):
    lengths = table("stage7_wait_by_length").set_index(["program", "period"])
    early, late = f"first_cited_within_{stage7.EARLY_DAYS}_days", f"first_cited_after_day_{stage7.LATE_DAYS}"
    yield (f'"Within {stage7.EARLY_DAYS} days" is on day {stage7.EARLY_DAYS} after the opening or before it, and '
           f'"after day {stage7.LATE_DAYS}" is day {stage7.LATE_DAYS + 1} or later.')
    yield "The very recent inspections are counted here too, so the shares in the last column can still change."
    for program in LABEL:
        part = lengths.loc[program]
        yield f"| {LABEL[program]}: all inspections | " + " | ".join(str(n) for n in part["inspections"]) + " |"
        for column, name in ((early, f"within {stage7.EARLY_DAYS} days"), (late, f"after day {stage7.LATE_DAYS}")):
            yield f"| {LABEL[program]}: first citation {name} | " + " | ".join(
                f"{n} ({share:.1f}%)" for n, share in zip(part[column], part[f"{column}_pct"])) + " |"
    share = {(program, period, column): lengths.loc[(program, period), f"{column}_pct"]
             for program, period in lengths.index for column in (early, late)}

    def moved(program, column):
        return f"from {share[program, FIRST, column]:.1f}% to {share[program, RECENT, column]:.1f}%"
    second = "FY2008-FY2011"
    for program in LABEL:                                       # "rose by less", and "mainly"
        fall = share[program, FIRST, early] - share[program, RECENT, early]
        assert fall > share[program, RECENT, late] - share[program, FIRST, late] > 0
    assert share[FEDERAL, second, late] >= share[FEDERAL, RECENT, late]                     # "already"
    yield (f"Between {in_words(FIRST)} and {in_words(RECENT)}, the share of all inspections with a first citation "
           f"within {stage7.EARLY_DAYS} days fell {moved(FEDERAL, early)} for federal OSHA and "
           f"{moved(STATE_PLAN, early)} for State Plans.")
    yield (f"The share with one after day {stage7.LATE_DAYS} rose by less: {moved(FEDERAL, late)} for federal OSHA, "
           f"where it was already {share[FEDERAL, second, late]:.1f}% in {in_words(second)}, and "
           f"{moved(STATE_PLAN, late)} for State Plans.")
    yield ("So the median moved mainly because early first citations became rarer, and less because late ones became "
           "more common; the table does not test what caused either.")


def sentence_on_offices(stage7):
    ranges = table("stage7_wait_range_by_office").set_index("program")

    def days(program, drawn):
        return f"{ranges.loc[program, f'{drawn}_low_days']:+.1f} to {ranges.loc[program, f'{drawn}_high_days']:+.1f}"
    one, whole = "range", "range_by_office"
    assert (ranges[f"{whole}_low_days"] > 0).all()                                          # "still above zero"
    assert (ranges[f"{whole}_high_days"] - ranges[f"{whole}_low_days"]                      # "wider"
            > ranges[f"{one}_high_days"] - ranges[f"{one}_low_days"]).all()
    return ("These ranges draw inspections one by one, and so assume that inspections are independent; with whole "
            f"offices (`reporting_id`) drawn again in their place, {stage7.RESAMPLES:,} times, the range for every "
            f"cited inspection is wider and still above zero: {days(FEDERAL, whole)} days for federal OSHA, against "
            f"{days(FEDERAL, one)} one by one, and {days(STATE_PLAN, whole)} for State Plans, against "
            f"{days(STATE_PLAN, one)}.")


LIMITS = ("It covers cited inspections only.", "It does not say why the wait grew. No cause was tested.",
          "More of its inspections may still be cited", "The two programs are not compared.",
          "Store-years are a way to picture a rate, not a forecast.",
          "The federal six-month limit runs from the violation, not from the visit.")


def section_problems(page, stage7):
    """A phrase that is not in the section, or a digit left over once every known phrase is taken out."""
    start = page.index(HEADING)
    text = page[start:page.index("\n### ", start + 1)]
    problems = []
    for phrase in sentences(stage7):
        if phrase not in text:
            problems.append(f"not in the section: {phrase}")
        text = text.replace(phrase, "")
    text = re.sub(r"`[^`]*`|\]\([^)]*\)", "", text)
    return problems + [f"no source: {found}" for found in re.findall(r"\S*\d\S*", text)]


def test_every_number_in_the_section_comes_from_a_table(stage7):
    assert section_problems(RESULTS, stage7) == []
    assert "The wait for a first citation adds twelve cuts and another 56, also with none." in RESULTS
    assert len(table("stage7_wait_fourteen_ways")) == 56


@pytest.mark.parametrize("old, new", [
    ("the State Plan median is 62 and not 59", "the State Plan median is 61 and not 59"),      # a wrong median
    ("make 11 different sets", "make 14 different sets"),                                     # the ways called separate
    ("+24.5 (+0.5 to +42.0): the range", "+24.5 (+5.0 to +42.0): the range"),                 # the narrow one made wide
    ("| +37.0 (-43.0 to +92.0) | no |", "| +37.0 (-43.0 to +92.0) | yes |"),                  # a cut said to hold
    ("- **Washington:** +0.0 (-6.0 to +7.0).", "- **Washington:** not shown."),               # a cut not named
    ("fell from 32.8% to 6.5%", "fell from 32.8% to 16.5%"),                                  # a wrong share
    ("| 13 (6.5%) |", "| 31 (6.5%) |"),                                                       # a wrong count
    ("where it was already 23.2%", "where it was still 14.3%"),                               # the early rise hidden
    ("above zero: +9.0 to +82.0", "above zero: +19.0 to +82.0"),                              # a range by office
    ("so assume that inspections are independent", "so need no assumption"),                  # the assumption gone
    ("not a forecast", "and a forecast"),                                                     # a limit turned round
    ("No cause was tested.", "No cause was tested in 2,227 inspections."),                    # a number with no source
])
def test_control_a_wrong_word_or_number_in_the_section_is_found(old, new, stage7):
    assert RESULTS.count(old) == 1
    assert section_problems(RESULTS.replace(old, new), stage7)
