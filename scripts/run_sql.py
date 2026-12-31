"""`make sql`: run the SQL in sql/, write each result, and compare it with the published table.

The SQL is a second route from the raw files to tables that the Python pipeline
has already published. This script does no counting of its own. It

1. builds the model in memory from the raw files (sql/00, 10 and 20);
2. runs each result file (sql/30 to 39) and writes what it returns to data/sql/;
3. compares each result with its published table under data/derived/, cell by cell
   and row by row in order, as printed: counts and text must be equal, and so must
   every share and interval at the digits published;
4. runs the quality checks (sql/90), which must find nothing.

It stops with every difference listed. A difference is not to be made to fit: it
means one of the two routes is wrong. A published column that a file does not
return is a failure too, unless COMPARED_IN names the file that has it.
"""
from __future__ import annotations

import csv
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
}
# One column of the published share tables has a file of its own, which holds it for each
# of these tables: {table: the column that names the row's years}.
SMALL_NUMBERS = "39_small_numbers"
SMALL_NUMBERS_TABLES = {"stage6_citation_share_by_period": "period",
                        "stage6_citation_share_by_year": "fiscal_year"}
COMPARED_IN = {"passes_nchs_proportion_standard": SMALL_NUMBERS}
QUALITY = "90_quality"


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


def run(root: Path = ROOT, derived: Path | None = None, faults: dict[str, str] | None = None
        ) -> tuple[dict[str, tuple[list, list]], list[str]]:
    """Every result, and every problem found. Writes nothing.

    `derived` is the folder of published tables. `faults` is for the tests: SQL to run
    straight after a file of the model, to plant an error that a check must then find.
    """
    derived = derived or root / "data" / "derived"
    known = {*MODEL, *PUBLISHED, SMALL_NUMBERS, QUALITY}
    problems = [f"sql/{path.name} is not run by scripts/run_sql.py, so nothing checks it"
                for path in sorted((root / "sql").glob("*.sql")) if path.stem not in known]
    db = duckdb.connect()
    db.execute(f"SET file_search_path = '{root}'")
    for name in MODEL:
        db.execute((root / "sql" / f"{name}.sql").read_text())
        if faults and name in faults:
            db.execute(faults[name])
    results = {name: run_file(db, name, root) for name in (*PUBLISHED, SMALL_NUMBERS, QUALITY)}
    db.close()
    for name, table in PUBLISHED.items():
        problems += compare(name, results[name], read_table(table, derived))
    problems += compare(SMALL_NUMBERS, results[SMALL_NUMBERS], small_numbers_table(derived))
    problems += [f"{QUALITY}: {check}: {found} (for example {example or 'none to show'})"
                 for check, found, example in results[QUALITY][1] if found != "0"]
    return results, problems


def write(results: dict[str, tuple[list, list]], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, (columns, rows) in results.items():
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
    print(f"sql: {QUALITY}: {len(results[QUALITY][1])} checks, none found a row")


if __name__ == "__main__":
    main()
