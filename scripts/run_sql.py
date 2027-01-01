"""`make sql`: run the SQL in sql/, write each result, and compare it with the published table.

The SQL is a second route from the raw files to tables that the Python pipeline
has already published. This script does no counting of its own. It

1. builds the model in memory from the raw files (sql/00, 10 and 20);
2. runs each result file (sql/30 to 41) and writes what it returns to data/sql/;
3. compares each result with its published table under data/derived/, cell by cell
   and row by row in order, as printed: counts and text must be equal, and so must
   every share and interval at the digits published;
4. runs the quality checks (sql/90 and 91), which must find nothing;
5. runs the six queries of the Store Hours dashboard (sql/store_hours/) as the dashboard
   shows them, and compares what they return with the tables of stage 7.

It stops with every difference listed. A difference is not to be made to fit: it
means one of the two routes is wrong. A published column that a file does not
return is a failure too, unless COMPARED_IN names the file that has it.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
MODEL = ("00_load", "10_staging", "20_model")
# Result file -> the published table it reproduces.
PUBLISHED = {
    "30_share_by_period": "stage6_citation_share_by_period",
    "31_share_differences": "stage6_citation_share_differences",
    "32_share_by_year": "stage6_citation_share_by_year",
    "33_rates_by_state": "stage4_rates_by_state",
    "33_rates_by_program": "stage4_rates_by_program",
    "33_missing_denominators": "stage4_missing_denominators",
    "34_trend": "stage5_trend",
    "35_standards": "stage6_standards",
    "36_citation_types": "stage6_citation_types",
    "37_citation_lag": "stage6_citation_lag",
    "38_reconciliation": "stage3_reconciliation",
    "40_near_six_months": "stage7_wait_near_six_months",
}
# This one gives the rows by program of a table that also has rows by state. The rows by
# state are compared with the dashboard's own query, below.
STORE_YEARS = "41_store_years_by_program"
# One column of the published share tables has a file of its own, which holds it for each
# of these tables: {table: the column that names the row's years}.
SMALL_NUMBERS = "39_small_numbers"
SMALL_NUMBERS_TABLES = {"stage6_citation_share_by_period": "period",
                        "stage6_citation_share_by_year": "fiscal_year"}
COMPARED_IN = {"passes_nchs_proportion_standard": SMALL_NUMBERS}
QUALITY = "90_quality"
QUALITY_WAITS = "91_quality_waits"
# The dashboard's queries, kept word for word as it shows them. They return the numbers in
# the dashboard's own shape, so each is compared with the table (or tables) below after
# that table is put in the same shape; no number is changed by it. The clock returns one
# row for each inspection: its rows are counted, and no result file is written.
CLOCK = "store_hours/0_clock"
CHECKS = "store_hours/5_checks"
STORE_HOURS = {
    "store_hours/1_week": "stage7_weekday",
    "store_hours/2_six_months": "stage6_citation_lag",
    "store_hours/3_years": "stage7_wait_by_period",
    "store_hours/4_centuries": "stage7_store_years",
    CHECKS: "stage7_wait_cuts",
}
# The published tables of which the SQL gives every cell. Of the other tables of stage 7 it
# gives a part: the 95% ranges, for one, are made in Python only.
REBUILT_WHOLE = (*PUBLISHED.values(), STORE_HOURS["store_hours/1_week"])
# The columns that hold a program's numbers, as the dashboard names them.
WIDE = {"federal": "federal", "state_plans": "state_plan"}
# What a line of checks.csv adds to its program -> the kind and recorded value of a cut in
# stage7_wait_cuts.csv.
CUT_CONDITIONS = {
    r"": ("all", ""),
    r" AND is_private_employer": ("employer", "A"),
    r" AND NOT is_pandemic_year": ("years", ""),
    r" AND insp_type = '(\w)'": ("type of inspection", None),
    r" AND state = '(\w\w)'": ("state", None),
}


def as_printed(value) -> str:
    """A value as the published tables print it: 64.7, 119, True, or nothing."""
    return "" if value is None else str(value)


def run_file(db: duckdb.DuckDBPyConnection, name: str, root: Path = ROOT) -> tuple[list, list]:
    """(column names, rows as text) from the last statement of one SQL file."""
    result = db.execute((root / "sql" / f"{name}.sql").read_text())
    columns = [column[0] for column in result.description]
    return columns, [[as_printed(value) for value in row] for row in result.fetchall()]


def read_table(name: str, folder: Path) -> tuple[list, list]:
    with (folder / f"{name}.csv").open(newline="") as handle:
        rows = list(csv.reader(handle))
    return rows[0], rows[1:]


def small_numbers_table(folder: Path) -> tuple[list, list]:
    """The published side of 39: its one column, gathered from the tables that hold it."""
    kept = ["inspections", "with_a_citation", "passes_nchs_proportion_standard"]
    rows = []
    for name, years in sorted(SMALL_NUMBERS_TABLES.items()):
        columns, published = read_table(name, folder)
        for row in published:
            cell = dict(zip(columns, row))
            rows.append([name, cell["program"], cell[years], *(cell[c] for c in kept)])
    return ["published_table", "program", "years", *kept], rows


def store_years_table(folder: Path) -> tuple[list, list]:
    """The published side of 41: the rows by program, without the two columns that only tell
    them from the rows by state."""
    columns, rows = read_table("stage7_store_years", folder)
    kept = [n for n, column in enumerate(columns) if column not in ("level", "state")]
    return [columns[n] for n in kept], [[row[n] for n in kept] for row in rows
                                        if row[columns.index("level")] == "program"]


def compare(name: str, mine: tuple[list, list], published: tuple[list, list]) -> list[str]:
    """One line for every difference between a result and its published table. Empty means equal."""
    (columns, rows), (their_columns, their_rows) = mine, published
    left_out = [c for c in their_columns if c not in columns]
    problems = [f"{name}: the published column {c} is not in the SQL"
                for c in left_out if COMPARED_IN.get(c, name) == name]
    problems += [f"{name}: the column {c} is not in the published table"
                 for c in columns if c not in their_columns]
    if len(rows) != len(their_rows):
        problems.append(f"{name}: {len(rows)} rows from the SQL, {len(their_rows)} published")
    shared = [c for c in columns if c in their_columns]
    for number, (row, their_row) in enumerate(zip(rows, their_rows), start=1):
        ours, theirs = dict(zip(columns, row)), dict(zip(their_columns, their_row))
        problems += [f"{name}, row {number} ({' '.join(their_row[:2])}), {c}: "
                     f"SQL {ours[c]!r}, published {theirs[c]!r}" for c in shared if ours[c] != theirs[c]]
    return problems


def plain(value) -> str:
    """A number as text in one form, so that 45.0 and 45 are equal. Other text is left alone."""
    text = as_printed(value)
    try:
        number = float(text)
    except ValueError:
        return text
    return str(int(number)) if number.is_integer() else str(number)


def with_ties_in_order(rows: list[list]) -> list[list]:
    """The rows of 4_centuries, sorted as the query sorts them, by the last column. The query
    leaves the order of equal values open; here they are in order of the first column, so
    that the file written is always the same."""
    return sorted(rows, key=lambda row: (float(row[-1]), row[0]))


def cut_of(program: str, where: str) -> tuple[str, str, str]:
    """(program, kind, recorded value) of the cut that a line of checks.csv makes."""
    start = f"program = '{program}'"
    for pattern, (kind, value) in CUT_CONDITIONS.items():
        found = re.fullmatch(re.escape(start) + pattern, where)
        if found:
            return program, kind, found.group(1) if value is None else value
    raise ValueError(f"checks.csv: no cut in {STORE_HOURS[CHECKS]} answers to: {where}")


def run_checks(db: duckdb.DuckDBPyConnection, root: Path = ROOT) -> tuple[list, list]:
    """5_checks.sql once for each row of checks.csv, with only its WHERE line changed."""
    lines = (root / "sql" / f"{CHECKS}.sql").read_text().splitlines()
    (place,) = [n for n, line in enumerate(lines) if line.startswith("WHERE ")]
    columns, checks = read_table("checks", root / "sql" / "store_hours")
    rows = []
    for check in checks:
        where = dict(zip(columns, check))["where"]
        result = db.execute("\n".join([*lines[:place], f"WHERE {where};", *lines[place + 1:]]))
        names = [column[0] for column in result.description]
        rows += [[*check, *map(as_printed, row)] for row in result.fetchall()]
    return [*columns, *names], rows


def store_hours_table(name: str, folder: Path, root: Path = ROOT) -> tuple[list, list]:
    """The Python side of one dashboard query: its table, in the query's shape."""
    columns, body = read_table(STORE_HOURS[name], folder)
    rows = [dict(zip(columns, row)) for row in body]
    if name in ("store_hours/1_week", "store_hours/3_years"):          # one row per day or period
        key, number, shown = (("weekday", "inspections", "day") if name.endswith("week")
                              else ("period", "median_wait_days", "period"))
        cells = {(row[key], row["program"]): row[number] for row in rows}
        keys = list(dict.fromkeys(row[key] for row in rows))
        return [shown, *WIDE], [[k, *(cells[k, program] for program in WIDE.values())] for k in keys]
    if name == "store_hours/2_six_months":
        return ["program", "cited", "median_days", "longest"], [
            [row["program"], row["inspections_with_a_citation"], row["median_days"], row["longest_days"]]
            for row in rows]
    if name == "store_hours/4_centuries":
        return ["state", "store_years_per_visit"], with_ties_in_order(
            [[row["state"], row["store_years_per_inspection"]] for row in rows if row["level"] == "state"])
    change = {(row["program"], row["kind"], row["recorded_as"]): row["change_days"] for row in rows}
    header, checks = read_table("checks", root / "sql" / "store_hours")
    expected = [[*check, change.pop(cut_of(cell["program"], cell["where"]), "no such cut")]
                for check in checks for cell in [dict(zip(header, check))]]
    expected += [["", "", program, f"{kind} {value}", "not in checks.csv"] for program, kind, value in change]
    return [*header, "longer_by_days"], expected


def run_store_hours(db: duckdb.DuckDBPyConnection, derived: Path, root: Path = ROOT
                    ) -> tuple[dict[str, tuple[list, list]], list[str]]:
    """What the dashboard's queries return, and every difference from the Python tables."""
    results, problems = {}, []
    for name in STORE_HOURS:
        columns, rows = run_checks(db, root) if name == CHECKS else run_file(db, name, root)
        if name == "store_hours/4_centuries":
            rows = with_ties_in_order(rows)
        results[name] = columns, rows
        their_columns, their_rows = store_hours_table(name, derived, root)
        problems += compare(name, (columns, [[plain(v) for v in row] for row in rows]),
                            (their_columns, [[plain(v) for v in row] for row in their_rows]))
    opened = len(run_file(db, CLOCK, root)[1])
    counted = sum(int(row[2]) for row in read_table(STORE_HOURS["store_hours/1_week"], derived)[1])
    if opened != counted:
        problems.append(f"{CLOCK}: {opened} rows from the SQL, {counted} inspections in the table by weekday")
    return results, problems


def run(root: Path = ROOT, derived: Path | None = None, faults: dict[str, str] | None = None
        ) -> tuple[dict[str, tuple[list, list]], list[str]]:
    """Every result, and every problem found. Writes nothing.

    `derived` is the folder of published tables. `faults` is for the tests: SQL to run
    straight after a file of the model, to plant an error that a check must then find.
    """
    derived = derived or root / "data" / "derived"
    known = {*MODEL, *PUBLISHED, SMALL_NUMBERS, STORE_YEARS, QUALITY, QUALITY_WAITS, CLOCK, *STORE_HOURS}
    found = [path.relative_to(root / "sql").with_suffix("").as_posix() for path in (root / "sql").rglob("*.sql")]
    problems = [f"sql/{name}.sql is not run by scripts/run_sql.py, so nothing checks it"
                for name in sorted(found) if name not in known]
    db = duckdb.connect()
    db.execute(f"SET file_search_path = '{root}'")
    for name in MODEL:
        db.execute((root / "sql" / f"{name}.sql").read_text())
        if faults and name in faults:
            db.execute(faults[name])
    results = {name: run_file(db, name, root) for name in (*PUBLISHED, SMALL_NUMBERS, STORE_YEARS, QUALITY, QUALITY_WAITS)}
    dashboard, dashboard_problems = run_store_hours(db, derived, root)
    db.close()
    for name, table in PUBLISHED.items():
        problems += compare(name, results[name], read_table(table, derived))
    problems += compare(SMALL_NUMBERS, results[SMALL_NUMBERS], small_numbers_table(derived))
    problems += compare(STORE_YEARS, results[STORE_YEARS], store_years_table(derived))
    problems += [f"{name}: {check}: {found} (for example {example or 'none to show'})"
                 for name in (QUALITY, QUALITY_WAITS) for check, found, example in results[name][1] if found != "0"]
    return {**results, **dashboard}, problems + dashboard_problems


def write(results: dict[str, tuple[list, list]], folder: Path) -> None:
    for name, (columns, rows) in results.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        with (folder / f"{name}.csv").open("w", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(rows)


def main() -> None:
    results, problems = run()
    write(results, ROOT / "data" / "sql")
    if problems:
        print("sql: the SQL and the published tables do not agree, or a quality check found something:")
        for line in problems:
            print("  " + line)
        sys.exit(1)
    for name, table in PUBLISHED.items():
        columns, rows = results[name]
        print(f"sql: {name}: {len(rows)} rows, {len(rows) * len(columns)} cells, equal to {table}.csv")
    columns, rows = results[SMALL_NUMBERS]
    print(f"sql: {SMALL_NUMBERS}: {len(rows)} rows, equal to the column those tables hold")
    columns, rows = results[STORE_YEARS]
    print(f"sql: {STORE_YEARS}: {len(rows)} rows, {len(rows) * len(columns)} cells, equal to the rows by program "
          "of stage7_store_years.csv")
    for name in (QUALITY, QUALITY_WAITS):
        print(f"sql: {name}: {len(results[name][1])} checks, none found a row")
    for name, table in STORE_HOURS.items():
        columns, rows = results[name]
        print(f"sql: {name}: {len(rows)} rows, equal to {table}.csv")


if __name__ == "__main__":
    main()
