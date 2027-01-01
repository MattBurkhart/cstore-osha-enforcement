"""Write docs/data_model.md: the tables of the SQL layer, how they join, and each query.

Everything on the page is read, not typed. The diagram comes from the database's
own list of columns and keys; a table's grain is the first sentence of the
comment above it in sql/20_model.sql; a query's question is the first line of its
file; row counts and results come from running the SQL. So the page cannot drift
from the SQL. Run by `make sql`, after the results have been compared with the
published tables.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_sql  # noqa: E402

ROOT = run_sql.ROOT
PAGE = ROOT / "docs" / "data_model.md"
PROGRAM = {"federal": "federal OSHA", "state_plan": "State Plans"}


def build() -> duckdb.DuckDBPyConnection:
    db = duckdb.connect()
    db.execute(f"SET file_search_path = '{ROOT}'")
    for name in run_sql.MODEL:
        db.execute((ROOT / "sql" / f"{name}.sql").read_text())
    return db


def keys(db) -> tuple[dict[str, list[str]], list[tuple[str, str, list[str]]]]:
    """({table: its primary key}, [(table, the table it points to, the columns that point)])."""
    rows = db.execute("SELECT table_name, constraint_type, constraint_column_names, referenced_table "
                      "FROM duckdb_constraints() ORDER BY ALL").fetchall()
    primary = {table: columns for table, kind, columns, _ in rows if kind == "PRIMARY KEY"}
    foreign = [(table, to, columns) for table, kind, columns, to in rows if kind == "FOREIGN KEY"]
    return primary, foreign


def diagram(db, with_columns: bool = True) -> str:
    """The model as a Mermaid diagram: which table points to which, and what each holds."""
    primary, foreign = keys(db)
    lines = ["```mermaid", "erDiagram"]
    lines += [f'    {to} ||--o{{ {table} : "{", ".join(columns)}"' for table, to, columns in foreign]
    if with_columns:
        points = {(table, column) for table, _, columns in foreign for column in columns}
        for table in primary:
            lines.append(f"    {table} {{")
            for column, kind in db.execute("SELECT column_name, data_type FROM duckdb_columns() "
                                           "WHERE table_name = ? ORDER BY column_index", [table]).fetchall():
                marks = [mark for mark, holds in (("PK", column in primary[table]),
                                                  ("FK", (table, column) in points)) if holds]
                lines.append(f"        {kind.lower()} {column} {', '.join(marks)}".rstrip())
            lines.append("    }")
    return "\n".join([*lines, "```"])


def grains() -> dict[str, str]:
    """{table or view: the first sentence of the comment above it in 20_model.sql}."""
    source = (ROOT / "sql" / "20_model.sql").read_text()
    found = {}
    for comment, name in re.findall(r"((?:^--.*\n)+)CREATE (?:TABLE|VIEW) (\w+)", source, flags=re.M):
        text = " ".join(line.removeprefix("--").strip() for line in comment.splitlines())
        found[name] = re.split(r"\.\s", text + " ")[0].strip() + "."
    return found


def question(name: str) -> str:
    first = (ROOT / "sql" / f"{name}.sql").read_text().splitlines()[0]
    text = first.removeprefix("-- Question: ")
    return text[0].upper() + text[1:]


def outcomes(results: dict) -> dict[str, str]:
    """One line on what each query returned, built from its rows."""
    rows = {name: [dict(zip(columns, row)) for row in body] for name, (columns, body) in results.items()}

    def by_program(name, words):
        return "; ".join(f"{PROGRAM[r['program']]}: {words(r)}" for r in rows[name])

    share = {(r["program"], r["period"]): r["share_pct"] for r in rows["30_share_by_period"]}
    periods = sorted({period for _, period in share})
    first, recent = periods[0], periods[-2]
    changes = rows["31_share_differences"]
    below = sum(r["interval_high_points"].startswith("-") for r in changes)
    yearly, states, missing = rows["32_share_by_year"], rows["33_rates_by_state"], rows["33_missing_denominators"]
    trend, standards, lag = rows["34_trend"], rows["35_standards"], rows["37_citation_lag"]
    serious = [r for r in rows["36_citation_types"] if r["type"] == "Serious"]
    recon, small = rows["38_reconciliation"], rows["39_small_numbers"]
    largest = max(recon, key=lambda r: abs(int(r["difference_rows"])))
    counts = {p: [int(r["inspections"]) for r in trend if r["program"] == p] for p in PROGRAM}
    leaders = [r for r in standards if r["rank"] == "1"]
    return {
        "30_share_by_period": "; ".join(f"{words}: {share[p, first]}% in {first}, {share[p, recent]}% in {recent}"
                                        for p, words in PROGRAM.items()),
        "31_share_differences": f"{below} of {len(changes)} intervals lie wholly below zero",
        "32_share_by_year": f"{sum(r['share_drawn'] == 'True' for r in yearly)} of {len(yearly)} program-years "
                            "have enough inspections for a share",
        "33_rates_by_state": f"{sum(r['rate_drawn'] == 'True' for r in states)} of {len(states)} states have "
                             "enough inspections for a rate",
        "33_rates_by_program": by_program("33_rates_by_program", lambda r: (
            f"{r['rate_per_1000_establishment_years']} per 1,000 establishment-years")),
        "33_missing_denominators": f"{len(missing)} state-years have no count",
        "34_trend": "; ".join(f"{words}: {min(counts[p])} to {max(counts[p])} a year"
                              for p, words in PROGRAM.items()),
        "35_standards": "; ".join(f"{PROGRAM[r['program']]}: {r['section']}, {r['title']}" for r in leaders),
        "36_citation_types": "; ".join(f"{PROGRAM[r['program']]}: {r['share_of_citations_pct']}% serious"
                                       for r in serious),
        "37_citation_lag": "; ".join(f"{PROGRAM[r['program']]}: a median of {r['median_days']} days, "
                                     f"{r['within_210_days_pct']}% within 210 days" for r in lag),
        "38_reconciliation": f"{sum(r['within_tolerance'] == 'True' for r in recon)} of {len(recon)} years within "
                             f"1%; the largest difference is {float(largest['difference_pct']):+.2f}%, "
                             f"FY{largest['fiscal_year']}",
        "39_small_numbers": f"{sum(r['passes_nchs_proportion_standard'] == 'True' for r in small)} of {len(small)} "
                            "cells would pass",
        "90_quality": f"{len(rows['90_quality'])} checks; "
                      f"{sum(r['rows_found'] != '0' for r in rows['90_quality']) or 'none'} found a row",
        "91_quality_waits": f"{len(rows['91_quality_waits'])} checks; "
                            f"{sum(r['rows_found'] != '0' for r in rows['91_quality_waits']) or 'none'} found a row",
    }


def render(db, results: dict) -> str:
    out = [
        "# The data model and the queries",
        "",
        "*Written by `scripts/data_model.py` from the SQL files and what they return. Do not edit by hand.*",
        "",
        "The SQL in [`sql/`](../sql/) is a second route from the raw files to the published tables. It runs in",
        "DuckDB, inside Python, with no server. `make sql` runs it and stops if one cell differs from the table",
        "the Python pipeline published.",
        "",
        "Equal tables show that the two routes agree. Both read the same raw files and follow the same rules, so",
        "this does not test the rules themselves.",
        "",
        "## The model",
        "",
        diagram(db),
        "",
        "| Table | Grain | Rows |",
        "|---|---|---|",
    ]
    for name, grain in grains().items():
        out.append(f"| `{name}` | {grain} | {db.execute(f'SELECT count(*) FROM {name}').fetchone()[0]:,} |")
    out += [
        "",
        "`fact_inspection.program` is the office that ran the inspection. `dim_state.private_sector_program` is",
        "the program that covers private employers in the state. They differ for a few inspections: federal",
        "OSHA keeps some private-sector work in State Plan states. Those rows were not checked one by one.",
        "",
        "Three files build it: [`00_load.sql`](../sql/00_load.sql) reads the raw files with every type stated,",
        "[`10_staging.sql`](../sql/10_staging.sql) applies the rules, and [`20_model.sql`](../sql/20_model.sql)",
        "makes the tables above.",
        "",
        "## The queries",
        "",
        "Each result is written to `data/sql/` and compared with its published table.",
        "",
        "| Query | Question | Result | Published table |",
        "|---|---|---|---|",
    ]
    published = {name: f"`{table}.csv`" for name, table in run_sql.PUBLISHED.items()}
    published[run_sql.SMALL_NUMBERS] = "one column of " + " and ".join(
        f"`{table}.csv`" for table in sorted(run_sql.SMALL_NUMBERS_TABLES))
    published[run_sql.QUALITY] = published[run_sql.QUALITY_WAITS] = "none: it must find nothing"
    for name, outcome in outcomes(results).items():
        out.append(f"| [`{name}`](../sql/{name}.sql) | {question(name)} | {outcome} | {published[name]} |")
    out += [
        "",
        "**Not in the SQL.** The splits by type and by scope of inspection, the fourteen sensitivity checks and",
        "the second measure are in Python only.",
    ]
    return "\n".join(out) + "\n"


def main() -> None:
    results, problems = run_sql.run()
    if problems:
        sys.exit("data model: the SQL does not match the published tables; run scripts/run_sql.py to see where")
    PAGE.write_text(render(build(), results))
    print(f"data model: wrote {PAGE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
