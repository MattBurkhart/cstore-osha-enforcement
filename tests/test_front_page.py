"""The short README: every number comes from a table, the SQL shown is the file, the diagram is
the model, and every link opens. Each rule has a control that fails."""
import importlib.util
import math
import re

import pandas as pd
import pytest

from pipeline import jurisdiction, series, stats
from pipeline.dol_api import ROOT
from pipeline.reconcile import TOLERANCE


def load(folder, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


figures = load("tests", "test_figures")
run_sql = load("scripts", "run_sql")
data_model = load("scripts", "data_model")
README = (ROOT / "README.md").read_text()
table = figures.table
HOW = (ROOT / "docs" / "how_it_was_built.md").read_text()
LINKED = ["README.md", "docs/how_it_was_built.md", "docs/results.md", "docs/data_model.md", "docs/figures.md", "docs/sources.md"]


# --- Every number -------------------------------------------------------------------------

def phrases_with_a_number() -> list[str]:
    """Every phrase of the README that holds a number, each built from where the number lives."""
    checks = int(table("stage6_sensitivity_summary.csv")["checks_run"].iloc[0])
    totals = table("stage3_reconciliation.csv")
    assert totals["within_tolerance"].all()
    quality = run_sql.read_table(run_sql.QUALITY, ROOT / "data" / "sql")[1]
    percent = round(100 * math.erf(stats.Z_95 / math.sqrt(2)))
    python = re.search(r'python-version: "([\d.]+)"', (ROOT / ".github/workflows/verify.yml").read_text()).group(1)
    return [
        figures.finding_from_the_tables(),
        f"the {checks} checks and the limits",
        f'"State Plans" is {len(jurisdiction.STATE_PLANS_ALL_SECTORS)} programs counted as one',
        f"FY{series.provisional_fy()} is provisional",
        f"{len(run_sql.PUBLISHED)} published tables rebuilt from the raw files",
        f"{len(quality)} checks that must find nothing",
        f"within {TOLERANCE:.0%} of OSHA's published total in each of the {len(totals)} years compared",
        f"A {percent}% interval on each period's share and each difference, and the finding counted {checks} ways",
        f"with a {percent}% Wilson interval",
        f"You need Python {python}",
    ]


def numbers_with_no_source(page: str) -> list[str]:
    """What is wrong with the page's numbers: a phrase that is not there, or a digit left over
    once every known phrase, code block, file name and link target is taken out."""
    text = re.sub(r"```.*?```", "", page, flags=re.S)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    problems = []
    for phrase in phrases_with_a_number():
        if phrase not in text:
            problems.append(f"not on the page: {phrase}")
        text = text.replace(phrase, "")
    text = re.sub(r"`[^`]*`", "", text)
    return problems + [f"no source: {found}" for found in re.findall(r"\S*\d\S*", text)]


def test_every_number_on_the_front_page_comes_from_a_table():
    assert numbers_with_no_source(README) == []


@pytest.mark.parametrize("old, new", [
    ("41.0% (82 of 200)", "41.1% (82 of 200)"),
    ("11 published tables", "12 published tables"),
    ("8 years compared", "9 years compared"),
    ("No other cause was tested.", "No other cause was tested in 3,657 inspections."),
])
def test_control_a_wrong_or_new_number_is_found(old, new):
    assert README.count(old) == 1
    assert numbers_with_no_source(README.replace(old, new))


def test_what_the_front_page_says_of_the_reasons_is_in_the_tables():
    """"Most of these inspections followed a complaint, a referral, or a fatality or catastrophe",
    and the two sentences on why the share fell."""
    results = (ROOT / "docs" / "results.md").read_text()
    assert "followed a complaint, a referral, or a fatality or catastrophe" in README
    assert "most inspections here followed a complaint, a referral, or a fatality or catastrophe" in results
    assert "A change in the recorded types of inspection does not explain it. For State Plans, a change in the " \
           "scope of inspections may account for much of it." in README
    assert "For State Plans, a change in the mix of inspection scopes may account for much of it." in results


# --- Who built it, and with what ------------------------------------------------------------

def test_the_tools_named_on_the_front_page_are_the_pinned_ones():
    pinned = (ROOT / "requirements.txt").read_text()
    assert "| SQL (DuckDB) |" in README and "| Python (pandas, Matplotlib) |" in README
    for tool in ("duckdb==", "pandas==", "matplotlib=="):
        assert tool in pinned


def test_the_front_page_says_who_did_what_in_the_owners_words():
    """The owner's sentences, as given."""
    assert ("I'm Matt Burkhart. I chose the question, set the rules and made every decision. AI coding agents wrote "
            "the code to my briefs, and a separate model reviewed the result blind: it overturned a headline that "
            "had already been approved.") in README
    assert README.index("## How it was built") > README.index("## How to check it")
    assert "(docs/how_it_was_built.md)" in README


def how_it_was_built_problems(page: str) -> list[str]:
    """The page's claims that rest on a table, and any number on it that is not in one of them."""
    summary = table("stage6_sensitivity_summary.csv").set_index(["program", "comparison"])
    federal, plans = summary.loc[("federal", "block before the last")], summary.loc[("state_plan", "block before the last")]
    checks = int(federal["checks_run"])
    assert federal["fall_holds_in_every_check"] and not plans["fall_holds_in_every_check"]
    phrases = [f"The allowed difference, {TOLERANCE:.0%} a year", f"A list of {checks} ways of counting",
               f"For federal OSHA the fall held in all {checks}. For State Plans it held in "
               f"{int(plans['checks_where_the_fall_holds'])}."]
    problems = [f"not on the page: {phrase}" for phrase in phrases if phrase not in page]
    text = re.sub(r"^\d+\. ", "", page, flags=re.M)
    for phrase in phrases:
        text = text.replace(phrase, "")
    return problems + [f"no source: {found}" for found in re.findall(r"\S*\d\S*", text)]


def test_the_numbers_on_the_page_about_the_work_come_from_the_tables():
    assert how_it_was_built_problems(HOW) == []


def test_control_a_wrong_number_on_the_page_about_the_work_is_found():
    assert how_it_was_built_problems(HOW.replace("it held in 7", "it held in 8"))
    assert how_it_was_built_problems(HOW + "\nIt took 3 weeks.\n")


# --- The SQL and the diagram ----------------------------------------------------------------

def sql_shown(page: str) -> str:
    (shown,) = re.findall(r"```sql\n(.*?)\n```", page, flags=re.S)
    return shown


def sql_in_the_file() -> str:
    """The query, without the comments above it."""
    lines = (ROOT / "sql" / "30_share_by_period.sql").read_text().rstrip("\n").splitlines()
    first = next(i for i, line in enumerate(lines) if line and not line.startswith("--"))
    return "\n".join(lines[first:])


def test_the_sql_on_the_front_page_is_the_file_line_for_line():
    assert sql_shown(README) == sql_in_the_file()


def test_control_one_changed_line_of_sql_is_found():
    changed = README.replace("WHERE i.citations_had_time", "WHERE true")
    assert changed != README and sql_shown(changed) != sql_in_the_file()


def test_the_diagram_on_the_front_page_is_the_model():
    assert data_model.diagram(data_model.build(), with_columns=False) in README


# --- Links ----------------------------------------------------------------------------------

def headings(text: str) -> set[str]:
    """The anchors GitHub gives a page's headings."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    titles = re.findall(r"^#+ (.+)$", text, flags=re.M)
    return {re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-") for title in titles}


def broken_links(page: str, text: str) -> list[str]:
    folder, broken = (ROOT / page).parent, []
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if target.startswith(("http://", "https://")):
            continue
        path, _, anchor = target.partition("#")
        there = (folder / path).resolve() if path else ROOT / page
        inside = there == ROOT or ROOT in there.parents
        if not inside or not there.exists() or (anchor and anchor not in headings(there.read_text())):
            broken.append(target)
    return broken


@pytest.mark.parametrize("page", LINKED)
def test_every_link_opens(page):
    assert broken_links(page, (ROOT / page).read_text()) == []


def test_control_a_broken_link_is_found():
    planted = "[a](docs/nothing.md) [b](docs/results.md#not-a-heading) [c](docs/results.md#6-limits) [d](sql/)"
    assert broken_links("README.md", planted) == ["docs/nothing.md", "docs/results.md#not-a-heading"]
