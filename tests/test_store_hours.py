"""Stage 7: the wait for the first citation, the rule behind the twelve cuts, and the counts beside them."""
import gzip
import importlib.util
import json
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
          "stage7_wait_cuts", "stage7_wait_fourteen_ways")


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
def raw_waits():
    """The waits once more, from the raw files with the standard library alone: none of the
    script's functions, and none of the pipeline's."""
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
        if row["insp_scope"] == "D" or fy > 2026 or row["activity_nr"] not in first:
            continue
        office = str(row["reporting_id"]).strip().zfill(7)
        start = 2004 + 4 * ((fy - 2004) // 4)
        rows[row["activity_nr"]] = {
            "program": STATE_PLAN if office[2] == "5" else FEDERAL, "fiscal_year": fy,
            "period": f"FY{start}-FY{min(start + 3, 2026)}", "state": row["site_state"],
            "private": row["owner_type"] == "A", "type": kind[row["activity_nr"]],
            "days": (first[row["activity_nr"]] - opened).days}
    return list(rows.values())


# --- The tables ---------------------------------------------------------------------------

def test_the_tables_on_disk_are_what_the_script_computes(stage7, waits):
    computed = (stage7.wait_by_period(waits), stage7.near_six_months(waits),
                stage7.by_weekday(stage7.analysis.inspections()), stage7.store_years(), stage7.wait_cuts(waits),
                stage7.wait_fourteen_ways(stage7.load_waits_for_the_fourteen_ways()))
    for name, frame in zip(TABLES, computed):
        pd.testing.assert_frame_equal(frame.reset_index(drop=True), table(name), check_dtype=False, obj=name)


def test_the_waits_by_period_from_the_raw_files_alone(raw_waits):
    groups = defaultdict(list)
    for row in raw_waits:
        groups[row["program"], row["period"]].append(row["days"])
    on_disk = table("stage7_wait_by_period")
    assert {(r.program, r.period): (r.cited_inspections, r.median_wait_days) for r in on_disk.itertuples()} == {
        key: (len(days), median(days)) for key, days in groups.items()}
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
    pd.testing.assert_frame_equal(ways[keys], fixed[keys])


# --- The rule behind the twelve cuts --------------------------------------------------------

def cuts_by_the_rule(rows):
    """{(program, kind, recorded value): (waits in the first period, waits in the recent one)} for every
    cut that the rule in the brief allows."""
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


def test_the_two_windows_near_six_months_are_eighteen_days_each(stage7):
    days = [148, 149, 166, 167, 184, 185]
    row = stage7.near_six_months(pd.DataFrame({"program": FEDERAL, "days": days})).iloc[0]
    assert row["first_citations_in_days_149_to_166"] == 2 and row["first_citations_in_days_167_to_184"] == 2


def test_every_inspection_has_a_weekday(stage7):
    weekdays = table("stage7_weekday")
    assert len(weekdays) == 14 and weekdays["inspections"].sum() == len(stage7.analysis.inspections())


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


def about_the_dashboard(problems):
    return [line for line in problems if line.startswith(("store_hours/", run_sql.QUALITY_WAITS))]


def test_the_view_of_waits_holds_the_scripts_rows(model, waits):
    """Every column of every cited inspection, against the Python route."""
    rows = model.execute("SELECT activity_nr, program, state, fiscal_year, is_private_employer, insp_type, days "
                         "FROM waits").fetchall()
    assert len(rows) == len(waits) and set(rows) == {
        (int(r.activity_nr), r.program, r.site_state, int(r.fiscal_year), bool(r.private_employer), r.insp_type,
         int(r.days)) for r in waits.itertuples()}


def test_every_dashboard_query_equals_its_python_table(model):
    results, problems = run_sql.run_store_hours(model, DERIVED)
    assert problems == []
    assert {name: len(rows) for name, (_, rows) in results.items()} == {
        "store_hours/1_week": 7, "store_hours/2_six_months": 2, "store_hours/3_years": 6,
        "store_hours/4_centuries": int((table("stage7_store_years")["level"] == "state").sum()),
        "store_hours/5_checks": 12}


def test_the_clock_has_one_row_for_each_inspection_and_no_result_file(model, stage7):
    columns, rows = run_sql.run_file(model, run_sql.CLOCK)
    assert columns == ["opened_on", "program"] and len(rows) == len(stage7.analysis.inspections())
    assert not (ROOT / "data" / "sql" / f"{run_sql.CLOCK}.csv").exists()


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


def test_what_no_dashboard_query_returns_is_the_same_in_the_sql(model):
    """The two windows near six months, the store-years of each program, and the counts and medians
    under each of the twelve changes: in the Python tables, counted again in the SQL's model."""
    windows = table("stage7_wait_near_six_months")
    assert model.execute("SELECT program, count(*), count(*) FILTER (days BETWEEN 149 AND 166), "
                         "count(*) FILTER (days BETWEEN 167 AND 184) FROM waits GROUP BY program ORDER BY program"
                         ).fetchall() == [tuple(row) for row in windows.itertuples(index=False)]
    programs = table("stage7_store_years").query("level == 'program'")
    assert model.execute("""
        WITH visits AS (SELECT state, fiscal_year, count(*) AS n FROM fact_inspection
                        WHERE is_private_employer GROUP BY ALL)
        SELECT private_sector_program AS program, sum(n)::INTEGER, sum(establishments)::INTEGER,
               round(sum(establishments) / sum(n))::INTEGER
        FROM fact_establishments JOIN dim_state USING (state) LEFT JOIN visits USING (state, fiscal_year)
        GROUP BY program ORDER BY program""").fetchall() == [
            (r.program, r.inspections, r.establishment_years, r.store_years_per_inspection)
            for r in programs.itertuples()]
    cuts = table("stage7_wait_cuts").set_index(["program", "kind", "recorded_as"])
    columns, checks = run_sql.read_table("checks", ROOT / "sql" / "store_hours")
    for cell in (dict(zip(columns, check)) for check in checks):
        row = cuts.loc[run_sql.cut_of(cell["program"], cell["where"])]
        assert model.execute(f"""
            SELECT count(*) FILTER (period = '{FIRST}'), count(*) FILTER (period = '{RECENT}'),
                   median(days) FILTER (period = '{FIRST}'), median(days) FILTER (period = '{RECENT}')
            FROM waits JOIN dim_year USING (fiscal_year) WHERE {cell["where"]}""").fetchone() == (
                row["inspections_first"], row["inspections_recent"], row["median_first_days"],
                row["median_recent_days"]), cell["label"]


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
