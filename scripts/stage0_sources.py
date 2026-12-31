"""Stage 0: read the catalog and the two datasets' own metadata.

Writes docs/sources.md (endpoints, fields, update dates) and the evidence
table for the federal / State Plan rule. Run with --refresh to pull again;
otherwise it rebuilds from the cache and needs no key.

Check: every field the pipeline uses is in the portal's metadata and is listed
in docs/sources.md with its source (also tests/test_stage0_sources.py).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import cache, dol_api  # noqa: E402
from pipeline.fields import AGENCY, USED_FIELDS, fields_for, undeclared_or_unknown  # noqa: E402
from pipeline.jurisdiction import STATE_PLAN, plan_status, program  # noqa: E402

ROOT = dol_api.ROOT
DOCS = ROOT / "docs"
DERIVED = ROOT / "data" / "derived"
DATASETS = ["inspection", "violation"]


def fetch_catalog():
    datasets, urls, page = [], [], 1
    while page:
        params = {"page": page}
        data = dol_api.get("datasets", params, needs_key=False)
        urls.append(dol_api.public_url("datasets", params))
        datasets.extend(data["datasets"])
        page = data["meta"]["next_page"]
    return datasets, urls


def fetch_metadata(endpoint: str):
    path = f"get/{AGENCY}/{endpoint}/json/metadata"
    return dol_api.get(path), [dol_api.public_url(path)]


def fetch_recent_inspections():
    fields = fields_for("inspection", "activity_nr", "reporting_id", "site_state",
                        "owner_type", "open_date", "load_dt")
    rows, url = dol_api.get_rows(AGENCY, "inspection", fields, sort_by="open_date", sort="desc")
    return rows, [url]


def fetch_latest_violation_load():
    fields = fields_for("violation", "activity_nr", "issuance_date", "load_dt")
    rows, url = dol_api.get_rows(AGENCY, "violation", fields, sort_by="load_dt", sort="desc",
                                 limit=1)
    return rows, [url]


def jurisdiction_evidence(recent: list) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cross-tabulate the rule against OSHA's published State Plan lists."""
    frame = pd.DataFrame(recent)
    frame["program"] = frame["reporting_id"].map(program)
    frame["plan_status"] = frame["site_state"].map(plan_status)
    owner = {"A": "private", "B": "state or local government", "C": "state or local government",
             "D": "federal agency"}
    frame["employer"] = frame["owner_type"].map(owner).fillna("not recorded")
    frame["state_plan_rows"] = (frame["program"] == STATE_PLAN).astype(int)
    frame["federal_rows"] = 1 - frame["state_plan_rows"]
    by_state = (frame.groupby(["plan_status", "site_state", "employer"], dropna=False)
                [["federal_rows", "state_plan_rows"]].sum().reset_index()
                .sort_values(["plan_status", "site_state", "employer"]))
    summary = (frame.groupby(["plan_status", "employer"])[["federal_rows", "state_plan_rows"]]
               .sum().reset_index().sort_values(["plan_status", "employer"]))
    return by_state, summary


def md_table(headers: list[str], rows: list[list]) -> str:
    def cell(value):
        return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ")
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def write_sources(catalog, metadata, recent, latest_violation, summary) -> None:
    by_endpoint = {d["api_url"]: d for d in catalog if d["agency"]["abbr"] == AGENCY}
    out = [
        "# Sources",
        "",
        "*Written by `scripts/stage0_sources.py` from the cached catalog and metadata. "
        "Do not edit by hand; run `make stage0`.*",
        "",
        "Grades: **Sourced** means read from the publisher's own page or metadata. "
        "**Derived** means computed here from sourced data. **Judgment** means a rule "
        "this project chose because the publisher does not state one.",
        "",
        "## The API",
        "",
        md_table(["Fact", "Value", "Source", "Grade"], [
            ["Catalog", f"`{dol_api.BASE}/datasets` (no key; paged; "
             f"{len(catalog)} datasets)",
             f"Catalog itself, retrieved {cache.entry('reference/catalog')['retrieved']}",
             "Sourced"],
            ["Data", f"`{dol_api.BASE}/get/<agency>/<endpoint>/<format>`",
             "DOL API User Guide, last updated 08/05/2024", "Sourced"],
            ["Metadata", f"`{dol_api.BASE}/get/<agency>/<endpoint>/json/metadata`",
             "DOL API User Guide", "Sourced"],
            ["Key", "Query parameter `X-API-KEY`. As a request header it is refused (HTTP 401)",
             "DOL API User Guide; header refusal tested 2026-11-21", "Sourced"],
            ["Records per request", "10,000 records or 5 MB, whichever comes first",
             "DOL API User Guide; portal FAQ", "Sourced"],
            ["Requests", "10 requests each 10 minutes",
             "Portal FAQ (`dataportal.dol.gov/faq`, \"Updated: July 2025\")", "Sourced"],
            ["Paging and filters", "`limit`, `offset`, `fields`, `sort`, `sort_by`, "
             "`filter_object` (eq, neq, gt, lt, in, not_in, like; and / or)",
             "DOL API User Guide", "Sourced"],
            ["No matching rows", "HTTP 204 with an empty body", "Observed 2026-11-21", "Sourced"],
            ["Key sharing", "Forbidden, including in public code repositories",
             "DOL API User Guide", "Sourced"],
        ]),
        "",
        "Because the key travels in the URL, the client never stores or prints a request URL "
        "as sent. The manifest records the keyless form.",
        "",
        "## Datasets",
        "",
    ]
    rows = []
    for endpoint in DATASETS:
        d = by_endpoint[endpoint]
        rows.append([d["name"], d["id"], f"`get/{AGENCY}/{endpoint}/json`", d["tablename"],
                     d["frequency"], d["published_at"], d["updated_at"],
                     len(metadata[endpoint])])
    out += [md_table(["Dataset", "Catalog id", "Endpoint", "Table", "Stated frequency",
                      "Catalog published_at", "Catalog updated_at", "Fields"], rows), ""]

    frame = pd.DataFrame(recent)
    out += [
        "### Update dates",
        "",
        "The catalog dates above are when the catalog entry was last published, not when "
        "the rows were last loaded. The rows carry their own load timestamp (`load_dt`):",
        "",
        md_table(["Observation", "Value", "Grade"], [
            ["Newest inspection `open_date` in the table", frame["open_date"].max()[:10],
             "Sourced"],
            ["`load_dt` of the newest inspections", frame["load_dt"].max(), "Sourced"],
            ["Newest violation `load_dt`", latest_violation[0]["load_dt"], "Sourced"],
            ["Retrieved", cache.entry("probe_recent_inspections")["retrieved"], ""],
        ]),
        "",
        "The metadata does not state how long an inspection takes to appear, or when a "
        "recent period can be treated as complete. The dates above show the table is loaded "
        "daily and holds inspections opened a few days before retrieval. Completeness of the "
        "latest months is not established here; stage 3 tests it against published totals.",
        "",
        "## Fields the pipeline uses",
        "",
        "Source for every row: the portal's metadata for that dataset "
        f"(`get/{AGENCY}/<endpoint>/json/metadata`), cached under `data/raw/reference/`. "
        "Grade: Sourced.",
        "",
    ]
    for endpoint in DATASETS:
        meta = {v["short_name"]: v for v in metadata[endpoint]}
        rows = []
        for name, (stage, use) in USED_FIELDS[endpoint].items():
            v = meta[name]
            rows.append([f"`{name}`", v["full_name"], v["application_datatype"],
                         v["variable_description"], v["allowed_value_list"] or "",
                         f"Stage {stage}: {use}"])
        out += [f"### `{endpoint}`", "",
                md_table(["Field", "Name", "Type", "Portal description", "Allowed values",
                          "Used for"], rows), ""]

    out += [
        "## Federal or State Plan",
        "",
        "The metadata has no field that says which program ran an inspection. "
        "`state_flag` is described there as \"not populated\". "
        "`reporting_id` \"identifies the OSHA federal or state reporting jurisdiction\", "
        "but the metadata does not publish its coding.",
        "",
        "**Rule (Sourced):** the third digit of the seven-digit `reporting_id` is 5 for a "
        "State Plan office. Source: the FAQ of the retired `enforcedata.dol.gov` (OSHA "
        "question 4), as captured by the Internet Archive on 2026-02-22: "
        "`web.archive.org/web/20260222152243/https://enforcedata.dol.gov/views/faq.php`. "
        "It says the first two digits are the region, every State Plan office has 5 as the "
        "third digit, federal offices have 1, 2 or 3, and `state_flag` should not be used.",
        "",
        "**Two details beyond that source (Judgment):** any third digit other than 5 is "
        "treated as federal (a few rows carry 0 or 7); and a six-digit value, which has "
        "lost its leading zero, is padded back to seven digits before the rule is applied.",
        "",
        "**Evidence (Derived):** the 10,000 most recently opened inspections, split by the "
        "rule and set against OSHA's own State Plan lists (`osha.gov/stateplans`, read "
        "2026-11-21). Full table by state: `data/derived/stage0_jurisdiction_by_state.csv`.",
        "",
        md_table(["Where the site is", "Employer", "Federal by the rule",
                  "State Plan by the rule"], summary.values.tolist()),
        "",
        "## Other sources",
        "",
        md_table(["What", "Where", "Read", "Grade"], [
            ["Industry code titles and the 2017 to 2022 concordance",
             "U.S. Census Bureau, `census.gov/naics`", "2026-11-21", "Sourced"],
            ["State Plan lists (22 all-sector, 7 government-only)", "`osha.gov/stateplans`",
             "2026-11-21", "Sourced"],
            ["Inspection field definitions", "`osha.gov/data/inspection-detail-definitions`",
             "2026-11-21", "Sourced"],
            ["The `reporting_id` rule; OSHA began using NAICS on 1 January 2003; the inspection "
             "table includes \"No Inspection\" records; citations appear 30 days after the "
             "employer receives them",
             "`enforcedata.dol.gov/views/faq.php`, Internet Archive capture of 2026-02-22",
             "2026-11-21", "Sourced"],
            ["OSHA has up to six months to issue a citation (same FAQ)",
             "`enforcedata.dol.gov/views/faq.php`, Internet Archive capture of 2026-02-22",
             "2026-11-21", "Sourced"],
            ["Published federal inspection totals, and their breakdown by type of inspection",
             "`osha.gov/enforcement/2019-enforcement-summary` and the 2021, 2022, 2023, 2024 and "
             "current pages; `osha.gov/data/commonstats` for the second FY2024 figure. The statistics "
             "table of each page is cached as served (`pipeline/published.py`); the whole page is not, "
             "because osha.gov refuses scripted requests",
             "2026-11-21; excerpts cached 2026-11-22", "Sourced"],
            ["State Plan approval dates; the Virgin Islands gave up private-sector coverage on "
             "2003-07-01", "`osha.gov/stateplans/approvedstateplans`", "2026-11-21", "Sourced"],
            ["Private establishments by state and year (the denominator)",
             "BLS Quarterly Census of Employment and Wages, "
             "`data.bls.gov/cew/data/api/<year>/a/industry/<code>.csv`; files exist for 2014 to "
             "2025", "2026-11-21", "Sourced"],
            ["Titles of the cited standards",
             "`osha.gov/laws-regs/regulations/standardnumber/1910` and `.../1904`",
             "2026-11-21", "Sourced"],
            ["Rates on fewer than 20 events are marked unreliable",
             "CDC WONDER documentation, `wonder.cdc.gov/wonder/help/ucd.html`",
             "2026-11-21", "Sourced"],
            ["Standard for presenting a proportion: denominator of at least 30; a 95% "
             "Clopper-Pearson interval narrower than 0.30; and, where that interval is wider "
             "than 0.05, no wider than 130% of the proportion",
             "Parker JD and others, NCHS data presentation standards for proportions, Vital "
             "Health Stat 2(175), 2017, `cdc.gov/nchs/data/series/sr_02/sr02_175.pdf`. The "
             "report's text was read. Clopper and Pearson's 1934 paper was not; the interval "
             "is computed from its definition and tested against that definition",
             "2026-11-21", "Sourced"],
            ["Method for splitting a change in a share into the part within groups and the "
             "part from the mix of groups",
             "Kitagawa EM, Components of a difference between two rates, Journal of the "
             "American Statistical Association 50(272), 1955, 1168-1194, "
             "`doi.org/10.1080/01621459.1955.10501299`. The citation was checked in Crossref; "
             "the paper was not read",
             "2026-11-21", "Sourced"],
            ["Method for the interval on a difference between two shares (the score method "
             "built from two Wilson intervals)",
             "Newcombe RG, Interval estimation for the difference between independent "
             "proportions: comparison of eleven methods, Statistics in Medicine 17(8), 1998, "
             "873-890. The citation was checked in Crossref; the paper was not read",
             "2026-11-21", "Sourced"],
            ["The formula for Newcombe's interval and a worked example (9 of 10 against 3 of "
             "10 gives 0.1705 to 0.8090), both attributed there to pages 876 and 877 of his paper",
             "NCSS, PASS documentation, chapter 216, Confidence Intervals for the Difference "
             "Between Two Proportions, `ncss.com/wp-content/themes/ncss/pdf/Procedures/PASS/"
             "Confidence_Intervals_for_the_Difference_Between_Two_Proportions.pdf`",
             "2026-11-21", "Sourced"],
        ]),
        "",
        "## All fields in the portal's metadata",
        "",
    ]
    for endpoint in DATASETS:
        rows = [[f"`{v['short_name']}`", v["application_datatype"], v["variable_description"]]
                for v in metadata[endpoint]]
        out += [f"### `{endpoint}` ({len(rows)} fields)", "",
                md_table(["Field", "Type", "Portal description"], rows), ""]
    DOCS.mkdir(exist_ok=True)
    (DOCS / "sources.md").write_text("\n".join(out))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="pull again from the portal")
    args = parser.parse_args()

    catalog = cache.cached("reference/catalog", fetch_catalog, args.refresh)
    metadata = {e: cache.cached(f"reference/metadata_{e}", lambda e=e: fetch_metadata(e),
                                args.refresh) for e in DATASETS}

    # The check, run before anything is pulled with these fields.
    missing = undeclared_or_unknown(USED_FIELDS, metadata)
    if missing:
        raise SystemExit(f"CHECK FAILED: not in the portal's metadata: {missing}")

    recent = cache.cached("probe_recent_inspections", fetch_recent_inspections, args.refresh)
    latest_violation = cache.cached("probe_violation_latest_load", fetch_latest_violation_load,
                                    args.refresh)

    by_state, summary = jurisdiction_evidence(recent)
    DERIVED.mkdir(parents=True, exist_ok=True)
    by_state.to_csv(DERIVED / "stage0_jurisdiction_by_state.csv", index=False)
    summary.to_csv(DERIVED / "stage0_jurisdiction_summary.csv", index=False)
    write_sources(catalog, metadata, recent, latest_violation, summary)

    used = sum(len(f) for f in USED_FIELDS.values())
    print(f"stage 0: check passed, {used} used fields all present in the portal's metadata")
    print(f"stage 0: wrote docs/sources.md and data/derived/stage0_jurisdiction_*.csv")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
