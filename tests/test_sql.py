"""The SQL layer: it equals the published tables, it follows the same rules as the Python,
and each check fails when the thing it looks for is planted."""
import csv
import importlib.util
import re
import shutil

import duckdb
import pandas as pd
import pytest

from pipeline import analysis, bls, jurisdiction, pulls, series, standards, stats
from pipeline.dol_api import ROOT
from pipeline.reconcile import TOLERANCE


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


run_sql = load_script("run_sql")
stage6 = load_script("stage6_findings")
QUALITY_CHECKS = re.findall(r"SELECT '((?:[^']|'')+)'(?: AS check_name)?,",
                            (ROOT / "sql" / "90_quality.sql").read_text())


@pytest.fixture(scope="module")
def clean():
    return run_sql.run()


@pytest.fixture(scope="module")
def model():
    db = duckdb.connect()
    db.execute(f"SET file_search_path = '{ROOT}'")
    for name in run_sql.MODEL:
        db.execute((ROOT / "sql" / f"{name}.sql").read_text())
    yield lambda query: db.execute(query).fetchall()
    db.close()


def files_named(problems):
    """The SQL files that the problems name."""
    return {re.match(r"\w+", line).group(0) for line in problems}


# --- The results ------------------------------------------------------------------------

def test_every_result_equals_its_published_table(clean):
    results, problems = clean
    assert problems == []
    files = {p.relative_to(ROOT / "sql").with_suffix("").as_posix() for p in (ROOT / "sql").rglob("*.sql")}
    assert set(results) == files - set(run_sql.MODEL) - {run_sql.CLOCK}


def test_the_results_on_disk_are_what_the_sql_returns(clean):
    results, _ = clean
    folder = ROOT / "data" / "sql"
    on_disk = {p.relative_to(folder).with_suffix("").as_posix() for p in folder.rglob("*.csv")}
    assert on_disk == set(results)
    for name, (columns, rows) in results.items():
        with (ROOT / "data" / "sql" / f"{name}.csv").open(newline="") as handle:
            assert list(csv.reader(handle)) == [columns, *rows], name


def test_every_sql_file_opens_with_the_question_it_answers():
    for path in sorted((ROOT / "sql").glob("*.sql")):
        assert re.match(r"-- Question: .+\?\n", path.read_text()), path.name


# --- The same rules in both routes --------------------------------------------------------

def test_the_settings_are_the_pipelines(model):
    (row,) = model("SELECT * FROM settings")
    assert row[:5] == (series.SERIES_START_FY, stage6.PERIOD_YEARS, stats.MIN_CELL, series.CITATION_DAYS, stats.Z_95)
    assert float(row[5]) == TOLERANCE
    assert row[6:] == (series.last_full_fy(), series.citation_cutoff().date())


def test_the_model_holds_the_pipelines_rows(model):
    """Every column of every inspection and citation, against the Python route."""
    inspections = analysis.inspections()
    _, _, every = pulls.load_cstore()
    citations, _ = pulls.load_violations(every["activity_nr"])
    citations = citations[citations["activity_nr"].isin(set(inspections["activity_nr"]))]
    cutoff = series.citation_cutoff()
    assert set(model("SELECT * FROM fact_inspection")) == {
        (int(r.activity_nr), int(r.fiscal_year), r.site_state, r.program, r.naics_code,
         bool(r.private_employer), r.opened.date(), bool(r.opened < cutoff)) for r in inspections.itertuples()}
    assert set(model("SELECT * FROM fact_citation")) == {
        (int(r.activity_nr), r.citation_id, r.standard.strip().upper(),
         stage6.TYPE_LABEL.get(r.viol_type, "Not recorded"), pd.Timestamp(r.issuance_date[:10]).date())
        for r in citations.itertuples()}
    published = pd.read_csv(ROOT / "data" / "derived" / "stage4_establishments_by_state_year.csv")
    assert set(model("SELECT * FROM fact_establishments")) == {
        (r.state, r.fiscal_year, r.establishments, r.codes) for r in published.itertuples()}


def test_the_small_tables_follow_the_pipelines_rules(model):
    last = series.provisional_fy()
    assert set(model("SELECT * FROM dim_year")) == {
        (fy, stage6.period_of(fy), fy == last, stage6.period_of(fy).endswith(f"FY{last}"), fy in series.PANDEMIC_FYS)
        for fy in range(series.SERIES_START_FY, last + 1)}
    fips = {state: code for code, state in bls.STATE_FIPS.items()}
    states = model("SELECT state, fips, private_sector_program FROM dim_state")
    assert set(fips) <= {state for state, _, _ in states}
    for state, code, program in states:
        assert (code, program) == (fips.get(state), jurisdiction.private_sector_program(state)), state
    cited = model("SELECT standard, section, title FROM dim_standard")
    for standard, section, title in cited:
        assert section == standards.section(standard), standard
        assert title == standards.TITLES.get(section), standard
    assert {title for _, _, title in cited if title} == set(standards.TITLES.values())


# --- Controls that must fail, each for the reason stated -----------------------------------

ONE_COUNTED = ("(SELECT min(activity_nr) FROM raw_inspections WHERE insp_scope <> 'D' AND naics_code = '447110' "
               "AND length(reporting_id) = 7 AND substr(reporting_id, 3, 1) <> '5' "
               "AND open_date BETWEEN '2009-10-01' AND '2010-09-30')")


def test_control_a_changed_citation_type():
    """Fails in the table of citation types, and nowhere else: no other result reads the type."""
    _, problems = run_sql.run(faults={"00_load": """
        UPDATE raw_citations SET viol_type = 'O' WHERE (activity_nr, citation_id) IN
            (SELECT (activity_nr, citation_id) FROM raw_citations
             WHERE viol_type = 'S' AND delete_flag IS NULL ORDER BY ALL LIMIT 1)"""})
    assert files_named(problems) == {"36_citation_types"}


def test_control_a_repeated_inspection():
    """Found by the quality checks alone. Staging removes the repeat, so every table is still
    right, which is why the check reads the raw rows."""
    _, problems = run_sql.run(faults={"00_load":
        "INSERT INTO raw_inspections SELECT * FROM raw_inspections ORDER BY activity_nr LIMIT 1"})
    assert files_named(problems) == {"90_quality"}
    assert any("an inspection number appears twice: 1" in line for line in problems)


def test_control_an_inspection_with_its_office_digit_changed():
    """Moves one inspection from the federal rows to the State Plan rows of its period."""
    _, problems = run_sql.run(faults={"00_load": f"""
        UPDATE raw_inspections SET reporting_id = substr(reporting_id, 1, 2) || '5' || substr(reporting_id, 4)
        WHERE activity_nr = {ONE_COUNTED}"""})
    moved = [line for line in problems if line.startswith("30_share_by_period") and ", inspections:" in line]
    assert moved == ["30_share_by_period, row 2 (federal FY2008-FY2011), inspections: SQL '111', published '112'",
                     "30_share_by_period, row 8 (state_plan FY2008-FY2011), inspections: SQL '470', published '469'"]
    assert {"30_share_by_period", "32_share_by_year", "34_trend"} <= files_named(problems)
    assert "90_quality" not in files_named(problems)


def test_control_an_orphan_citation():
    """Found by the quality checks alone: the model leaves out a citation with no inspection."""
    _, problems = run_sql.run(faults={"00_load": """
        INSERT INTO raw_citations SELECT * REPLACE (1 AS activity_nr) FROM raw_citations
        WHERE delete_flag IS NULL ORDER BY ALL LIMIT 1"""})
    assert files_named(problems) == {"90_quality"}
    assert any("a citation belongs to no inspection: 1 (for example 1)" in line for line in problems)


@pytest.mark.parametrize("name", [*run_sql.PUBLISHED, run_sql.SMALL_NUMBERS])
def test_control_one_changed_cell_of_a_published_table(name, clean, tmp_path):
    """The last cell of the table's last row is altered; the one problem names that file."""
    table = run_sql.PUBLISHED.get(name, "stage6_citation_share_by_year")
    folder = tmp_path / "derived"
    shutil.copytree(ROOT / "data" / "derived", folder)
    columns, rows = run_sql.read_table(table, folder)
    column = columns.index("passes_nchs_proportion_standard") if name == run_sql.SMALL_NUMBERS else len(columns) - 1
    rows[-1][column] += "1"
    run_sql.write({table: (columns, rows)}, folder)
    results, _ = clean
    published = (run_sql.small_numbers_table(folder) if name == run_sql.SMALL_NUMBERS
                 else run_sql.read_table(table, folder))
    problems = run_sql.compare(name, results[name], published)
    assert len(problems) == 1 and problems[0].startswith(f"{name}, row {len(published[1])} ")
    assert columns[column] in problems[0]


# --- Controls that must fail: every quality check finds its own fault ------------------------

FAULTS = {
    "an inspection number appears twice": ("00_load",
        "INSERT INTO raw_inspections SELECT * FROM raw_inspections LIMIT 1"),
    "a citation appears twice": ("00_load",
        "INSERT INTO raw_citations SELECT * FROM raw_citations LIMIT 1"),
    "a federal inspection number appears twice": ("00_load",
        "INSERT INTO raw_federal_inspections SELECT * FROM raw_federal_inspections LIMIT 1"),
    "a citation belongs to no inspection": ("00_load",
        "INSERT INTO raw_citations SELECT * REPLACE (1 AS activity_nr) FROM raw_citations LIMIT 1"),
    "no citation is marked deleted": ("00_load", "UPDATE raw_citations SET delete_flag = NULL"),
    "a deletion mark is not one that is known": ("00_load",
        "UPDATE raw_citations SET delete_flag = 'D' WHERE delete_flag = 'X'"),
    "a deleted citation is in the model": ("20_model", """
        INSERT INTO fact_citation
        SELECT activity_nr, citation_id, (SELECT min(standard) FROM dim_standard), 'Serious', issuance_date
        FROM raw_citations SEMI JOIN fact_inspection USING (activity_nr) WHERE delete_flag = 'X' LIMIT 1"""),
    "an industry code is out of scope": ("00_load",
        f"UPDATE raw_inspections SET naics_code = '445110' WHERE activity_nr = {ONE_COUNTED}"),
    "a citation type is not one that is known": ("00_load",
        "UPDATE raw_citations SET viol_type = 'Z' WHERE viol_type = 'U'"),
    "establishments are counted under the wrong codes": ("00_load",
        "UPDATE raw_establishments SET industry_code = '445131' WHERE industry_code = '445120' AND year = 2021"),
    "two of OSHA''s pages give different totals for a year": ("00_load", """
        UPDATE raw_osha_pages SET excerpt = replace(excerpt, '34,221', '34,222')
        WHERE url LIKE '%2024-enforcement-summary'"""),
    "inspection records that are not accounted for": ("20_model", """
        DELETE FROM fact_inspection WHERE activity_nr =
            (SELECT min(activity_nr) FROM inspections_in_share WHERE NOT has_citation)"""),
    "citations that are not accounted for": ("20_model",
        "DELETE FROM fact_citation WHERE activity_nr = (SELECT min(activity_nr) FROM fact_citation)"),
    "establishments that are not accounted for": ("20_model",
        "DELETE FROM fact_establishments WHERE state = 'AL' AND fiscal_year = 2014"),
}


def test_every_quality_check_has_a_control(clean):
    results, _ = clean
    listed = [check for check, _, _ in results[run_sql.QUALITY][1]]
    assert QUALITY_CHECKS == list(FAULTS) and [c.replace("''", "'") for c in FAULTS] == listed


@pytest.mark.parametrize("check", list(FAULTS))
def test_control_each_quality_check_finds_its_fault(check):
    after, fault = FAULTS[check]
    results, problems = run_sql.run(faults={after: fault})
    name = check.replace("''", "'")
    found = {row[0]: int(row[1]) for row in results[run_sql.QUALITY][1]}
    assert found[name] > 0
    assert any(line.startswith(f"90_quality: {name}: ") for line in problems)


# --- Controls that must fail: the model refuses what it cannot place, and nothing is skipped --

@pytest.mark.parametrize("fault, error, reason", [
    (f"UPDATE raw_inspections SET site_state = NULL WHERE activity_nr = {ONE_COUNTED}",
     duckdb.ConstraintException, "NOT NULL constraint failed"),
    (f"UPDATE raw_inspections SET reporting_id = '12345' WHERE activity_nr = {ONE_COUNTED}",
     duckdb.InvalidInputException, "unexpected reporting_id: 12345"),
    ("UPDATE raw_establishments SET area_fips = '99000' WHERE area_fips = '01000'",
     duckdb.ConstraintException, "NOT NULL constraint failed: fact_establishments.state"),
])
def test_control_the_model_refuses_a_row_it_cannot_place(fault, error, reason):
    with pytest.raises(error, match=reason):
        run_sql.run(faults={"00_load": fault})


def test_control_a_missing_row_column_or_order_is_a_difference():
    published = (["program", "inspections"], [["federal", "2"], ["state_plan", "3"]])
    columns, rows = published
    assert run_sql.compare("x", published, published) == []
    assert run_sql.compare("x", (columns, rows[:1]), published) == ["x: 1 rows from the SQL, 2 published"]
    assert len(run_sql.compare("x", (columns, rows[::-1]), published)) == 4
    assert run_sql.compare("x", (["program"], [["federal"], ["state_plan"]]), published) == [
        "x: the published column inspections is not in the SQL"]


def test_control_a_sql_file_that_nothing_runs_is_reported(tmp_path):
    shutil.copytree(ROOT / "sql", tmp_path / "sql")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "raw").symlink_to(ROOT / "data" / "raw")
    (tmp_path / "sql" / "40_forgotten.sql").write_text("-- Question: who runs this?\nSELECT 1;\n")
    _, problems = run_sql.run(root=tmp_path, derived=ROOT / "data" / "derived")
    assert problems == ["sql/40_forgotten.sql is not run by scripts/run_sql.py, so nothing checks it"]
