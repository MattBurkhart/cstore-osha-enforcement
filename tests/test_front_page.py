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
    quality = [row for name in (run_sql.QUALITY, run_sql.QUALITY_WAITS)
               for row in run_sql.read_table(name, ROOT / "data" / "sql")[1]]
    percent = round(100 * math.erf(stats.Z_95 / math.sqrt(2)))
    python = re.search(r'python-version: "([\d.]+)"', (ROOT / ".github/workflows/verify.yml").read_text()).group(1)
    return [
        figures.finding_from_the_tables(),
        f"the {checks} checks and the limits",
        f'"State Plans" is {len(jurisdiction.STATE_PLANS_ALL_SECTORS)} programs counted as one',
        f"FY{series.provisional_fy()} is provisional",
        f"{len(set(run_sql.REBUILT_WHOLE))} published tables rebuilt from the raw files",
        *dashboard_sentences(),
        f"{len(quality)} checks that must find nothing",
        f"within {TOLERANCE:.0%} of OSHA's published total in each of the {len(totals)} years compared",
        f"A {percent}% interval on each period's share and each difference, and the finding counted {checks} ways",
        f"with a {percent}% Wilson interval",
        f"You need Python {python}",
    ]


WORDS = {1: "one", 2: "two", 3: "three", 6: "six", 12: "twelve", 14: "fourteen"}
CUT_IN_WORDS = {"Referral": "State Plan referrals", "CA": "California", "WA": "Washington"}


def dashboard_sentences() -> list[str]:
    """What the front page says of the dashboard: how many queries it shows, the median waits,
    and every cut in which the rise does not hold."""
    waits = table("stage7_wait_by_period.csv").set_index(["program", "period"])["median_wait_days"]
    first, recent = figures.FIRST, figures.RECENT[0]
    cuts = table("stage7_wait_cuts.csv")
    fails = [CUT_IN_WORDS[cut] for cut in cuts.loc[~cuts["rise_holds"], "cut"]]
    shown = len(list((ROOT / "sql" / "store_hours").glob("*.sql")))
    return [
        f"shows {WORDS[shown]} SQL queries and what each one returns",
        f'"Store Hours": {WORDS[shown]} SQL queries',
        f"its first citation: {waits['federal', first]:g} days in {figures.words(first)} and "
        f"{waits['federal', recent]:g} in {figures.words(recent)} for federal OSHA, "
        f"{waits['state_plan', first]:g} and {waits['state_plan', recent]:g} for State Plans",
        f"The rise does not hold for {', '.join(fails[:-1])} or {fails[-1]}.",
        "The wait covers cited inspections only, and it does not say why it grew.",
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
    ("13 published tables", "14 published tables"),
    ("16 checks that must find nothing", "14 checks that must find nothing"),
    ("63.5 in FY2020 to FY2023", "63 in FY2020 to FY2023"),
    ("referrals, California or Washington", "referrals or California"),
    ("shows six SQL queries", "shows five SQL queries"),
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


DASHBOARD = "https://public.tableau.com/app/profile/matt.burkhart/viz/StoreHours/StoreHours"


def dashboard_link_problems(page: str) -> list[str]:
    """The row and the section must each link the dashboard and the folder of its queries."""
    row = next((line for line in page.splitlines() if line.startswith("| Dashboard (Tableau) |")), "")
    start = page.find("## The dashboard\n")
    section = page[start:page.index("\n## ", start + 1)] if start >= 0 else ""
    return [f"{place}: {link}" for place, text in (("row", row), ("section", section))
            for link in (DASHBOARD, "sql/store_hours/") if f"]({link})" not in text]


def test_the_front_page_links_the_dashboard_and_its_queries():
    assert dashboard_link_problems(README) == []
    assert f"]({DASHBOARD})" in (ROOT / "docs" / "results.md").read_text()
    # Controls: another address in both places; and the section gone.
    assert dashboard_link_problems(README.replace(DASHBOARD, DASHBOARD + "2")) == [
        f"row: {DASHBOARD}", f"section: {DASHBOARD}"]
    assert dashboard_link_problems(README.replace("## The dashboard\n", "")) == [
        f"section: {DASHBOARD}", "section: sql/store_hours/"]


def differences(name, source, mine, derived) -> list[str]:
    """What `make sql` says of this query and this table, with the numbers in the form it compares them in."""
    if "/" not in name:
        return run_sql.compare(name, mine, run_sql.read_table(source, derived))
    (columns, rows), (their_columns, their_rows) = mine, run_sql.store_hours_table(name, derived)
    return run_sql.compare(name, (columns, [[run_sql.plain(v) for v in row] for row in rows]),
                           (their_columns, [[run_sql.plain(v) for v in row] for row in their_rows]))


def columns_not_compared(pairs, results, derived) -> list[str]:
    """One cell of each column of each table is changed. A change that the comparison with the SQL does not see
    is a column that the SQL does not check."""
    found = []
    for name, source in pairs:
        columns, rows = run_sql.read_table(source, ROOT / "data" / "derived")
        run_sql.write({source: (columns, rows)}, derived)
        assert differences(name, source, results[name], derived) == []          # equal before anything is changed
        for place, column in enumerate(columns):
            changed = [*rows[:-1], [*rows[-1][:place], "7777", *rows[-1][place + 1:]]]
            run_sql.write({source: (columns, changed)}, derived)
            try:
                seen = bool(differences(name, source, results[name], derived))
            except KeyError:                    # a program or a day that is not there
                seen = True
            if not seen and run_sql.COMPARED_IN.get(column, name) == name:
                found.append(f"{source}: {column}")
    return found


def test_every_table_counted_as_rebuilt_is_compared_in_every_column(tmp_path):
    pairs = [*run_sql.PUBLISHED.items(), ("store_hours/1_week", "stage7_weekday")]
    assert sorted(source for _, source in pairs) == sorted(set(run_sql.REBUILT_WHOLE))
    results, _ = run_sql.run()
    assert columns_not_compared(pairs, results, tmp_path) == []
    # Control: the dashboard's query by state gives the store-years and not the two counts beneath them, so this
    # table is not counted on the front page.
    missed = columns_not_compared([("store_hours/4_centuries", "stage7_store_years")], results, tmp_path)
    assert {"stage7_store_years: inspections", "stage7_store_years: establishment_years"} <= set(missed)


def how_it_was_built_problems(page: str) -> list[str]:
    """The page's claims that rest on a table, and any number on it that is not in one of them."""
    summary = table("stage6_sensitivity_summary.csv").set_index(["program", "comparison"])
    federal, plans = summary.loc[("federal", "block before the last")], summary.loc[("state_plan", "block before the last")]
    checks = int(federal["checks_run"])
    assert federal["fall_holds_in_every_check"] and not plans["fall_holds_in_every_check"]
    phrases = [f"The allowed difference, {TOLERANCE:.0%} a year", f"A list of {checks} ways of counting",
               f"For federal OSHA the fall held in all {checks}. For State Plans it held in "
               f"{int(plans['checks_where_the_fall_holds'])}.",
               f"The {WORDS[len(table('stage7_wait_cuts.csv'))]} cuts of [the wait for a first citation]",
               "were chosen after a first look at it, by one rule: each type of inspection and each state with "
               f"{stats.MIN_CELL} or more cited inspections in both periods, plus every cited inspection, private "
               "employers, and the years without " + " and ".join(f"FY{fy}" for fy in series.PANDEMIC_FYS) + ".",
               f"The {WORDS[checks]} ways of counting it were fixed earlier, for another measure."]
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
    assert how_it_was_built_problems(HOW.replace("with 20 or more cited", "with 10 or more cited"))
    assert how_it_was_built_problems(HOW.replace("chosen after a first look", "chosen before any look"))


def pages_that_add_the_programs_up(pages: dict[str, str]) -> list[str]:
    """The ways that hold in one program and in the other are not added together: 13 and 14 are
    not "27 checks"."""
    summary = table("stage7_wait_fourteen_ways_summary.csv")
    sums = {int(part["ways_where_the_rise_holds"].sum()) for _, part in summary.groupby("comparison")}
    words = "|".join(str(n) for n in sorted({*sums, 27}))
    return [name for name, text in pages.items()
            if re.search(rf"\b({words}|twenty-seven) (checks|ways|tests|of (the )?({words}))\b", text, flags=re.I)]


def test_no_page_adds_the_checks_of_the_two_programs_together():
    pages = {page: (ROOT / page).read_text() for page in LINKED}
    assert pages_that_add_the_programs_up(pages) == []
    for planted in ("It holds in all 27 checks.", "It holds in 27 of 27.", "Twenty-seven ways agree."):
        assert pages_that_add_the_programs_up({"README.md": README + planted}) == ["README.md"]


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
