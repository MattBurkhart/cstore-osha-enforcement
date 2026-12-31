"""Stage 2: pull and cache inspections and violations.

Order of work:
1. A preflight on one small window proves that the server-side federal-office
   filter, the key-based paging and the violation lookup behave as assumed.
   The long pull does not start unless it passes.
2. Federal inspections, one fiscal year at a time, for the reconciliation years.
3. Convenience-store inspections, federal and State Plan, from FY2004.
4. Violations for those inspections.

Check: every cached file's hash and row count match the manifest (done on
every load, and again in tests/test_cache.py).
Chart: row counts from raw to filtered.

Run with --refresh to pull again; otherwise it rebuilds from the cache.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import cache, dol_api, pulls  # noqa: E402
from pipeline.common import save_chart  # noqa: E402
from pipeline.jurisdiction import FEDERAL, program  # noqa: E402
from pipeline.scope import CODE_TABLE  # noqa: E402

ROOT = dol_api.ROOT
DERIVED = ROOT / "data" / "derived"
CHARTS = ROOT / "charts"

# One week inside FY2024, Monday to Sunday.
PREFLIGHT_WINDOW = ("2024-03-04", "2024-03-10")
PREFLIGHT_PAGE_SIZE = 200  # small on purpose, so the federal pull needs several pages


def preflight(refresh: bool) -> pd.DataFrame:
    """Test the assumptions of the long pull on one small window."""
    window = pulls.date_conditions(*PREFLIGHT_WINDOW)
    everything = pd.DataFrame(cache.cached(
        "stage2_preflight/all_offices",
        lambda: pulls.fetch_inspections(window, pulls.FEDERAL_FIELDS), refresh))
    filtered = pd.DataFrame(cache.cached(
        "stage2_preflight/federal_filter",
        lambda: pulls.fetch_inspections(window + [pulls.federal_office_condition()],
                                        pulls.FEDERAL_FIELDS, PREFLIGHT_PAGE_SIZE), refresh))
    pages = cache.entry("stage2_preflight/federal_filter")["rows_per_request"]

    by_rule = everything[everything["reporting_id"].map(program) == FEDERAL]
    expected = set(by_rule["activity_nr"])
    got_federal = set(filtered[filtered["reporting_id"].map(program) == FEDERAL]["activity_nr"])
    not_federal = len(filtered) - len(got_federal)

    # The violation lookup, at the full size of one part.
    ids = sorted(expected)[:pulls.VIOLATION_IDS_PER_REQUEST]
    violations = pd.DataFrame(cache.cached(
        "stage2_preflight/violations_lookup", lambda: pulls.fetch_violations(ids), refresh))
    violation_ids = set(violations["activity_nr"]) if len(violations) else set()

    checks = [
        ("Window pulled without an office filter", "rows", len(everything), True),
        ("Federal by the rule, counted here", "rows", len(expected), True),
        ("Server filter returned every federal row", f"{len(expected)} of {len(expected)}",
         f"{len(expected & got_federal)} of {len(expected)}", expected <= got_federal),
        ("Server filter returned no federal row that the unfiltered pull lacks", "0",
         len(got_federal - expected), not (got_federal - expected)),
        ("Server filter returned no State Plan row", "0 (a few six-digit ids allowed)",
         not_federal, not_federal == 0 or not_federal <= 0.001 * len(filtered)),
        ("No repeated activity_nr across pages", "0",
         int(filtered["activity_nr"].duplicated().sum()),
         not filtered["activity_nr"].duplicated().any()),
        (f"Key-based paging at {PREFLIGHT_PAGE_SIZE} rows a page: full pages, one short page, "
         "then an empty request past the end", "several pages ending in 0",
         " + ".join(str(p) for p in pages),
         len(pages) >= 3 and pages[-1] == 0
         and all(p == PREFLIGHT_PAGE_SIZE for p in pages[:-2])),
        (f"Violation lookup for {len(ids)} inspections in one request", "only those inspections",
         f"{len(violations)} rows for {len(violation_ids)} inspections",
         len(violations) > 0 and violation_ids <= set(ids)),
    ]
    table = pd.DataFrame(checks, columns=["check", "expected", "found", "passed"])
    DERIVED.mkdir(parents=True, exist_ok=True)
    table.to_csv(DERIVED / "stage2_preflight.csv", index=False)
    print(f"stage 2 preflight, inspections opened {PREFLIGHT_WINDOW[0]} to {PREFLIGHT_WINDOW[1]}:")
    print(table.to_string(index=False))
    if not table["passed"].all():
        raise SystemExit("PREFLIGHT FAILED: the long pull was not started")
    return table


def draw_chart(federal: dict, cstore: dict, violations: dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6))
    panels = [
        (axes[0], f"All industries, federal offices\nFY{pulls.RECON_YEARS[0]} to FY{pulls.RECON_YEARS[-1]}",
         [("Returned by the portal", federal["returned"]),
          ("After removing duplicates", federal["returned"] - federal["duplicates_removed"]),
          ("Federal by the rule", federal["federal_rows"]),
          ("Inspections that took place", federal["federal_inspections"])]),
        (axes[1], f"Convenience stores, all offices\nFY{pulls.SERIES_START_FY} on",
         [("Returned by the portal", cstore["returned"]),
          ("After removing duplicates", cstore["rows"]),
          ("Inspections that took place", cstore["inspections"]),
          ("  of which federal", cstore["federal"]),
          ("  of which State Plan", cstore["state_plan"])]),
        (axes[2], "Citations at those stores\n(violation rows)",
         [("Returned by the portal", violations["returned"]),
          ("After removing duplicates", violations["returned"] - violations["duplicates_removed"]),
          ("Not deleted", violations["citations"])]),
    ]
    for ax, title, steps in panels:
        labels = [label for label, _ in steps][::-1]
        values = [value for _, value in steps][::-1]
        ax.barh(labels, values, color="#1f6f8b")
        for y, value in enumerate(values):
            ax.text(value, y, f" {value:,}", va="center", fontsize=9)
        ax.set_title(title, fontsize=10.5, loc="left")
        ax.set_xlim(0, max(values) * 1.25)
        ax.set_xlabel("Rows")
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="y", labelsize=9)
        ax.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    fig.suptitle("Stage 2: row counts from raw pull to filtered table", fontsize=13, x=0.01,
                 ha="left")
    fig.text(0.01, 0.01, "Source: OSHA inspection and violation tables, DOL Open Data Portal. "
             "\"Took place\" excludes records marked No Inspection (insp_scope D).",
             fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.05, 1, 0.94))
    save_chart(fig, CHARTS / "stage2_row_counts.png")
    plt.close(fig)


def stage1_chart_records(cstore_all: pd.DataFrame) -> pd.DataFrame:
    """The records the corrected filter finds over the old file's dates, seen with the field
    stage 1 does not pull: how many are marked No Inspection. Records opened before
    the series start are in no stage 2 pull, so their scope code is not known."""
    chart = pd.read_csv(DERIVED / "stage1_chart_records.csv").set_index("item")["value"]
    recorded = pulls.stage1_records()
    day = recorded["open_date"].str[:10]
    on_chart = recorded[recorded["naics_code"].astype(str).isin(CODE_TABLE)
                     & (day >= chart["old_file_first_date"]) & (day <= chart["old_file_last_date"])]
    if len(on_chart) != int(chart["records_in_scope_in_those_dates"]):
        raise ValueError("the records stage 1 counted could not be found again in the stage 1 cache")
    scope = cstore_all.set_index("activity_nr")["insp_scope"]
    code = on_chart["activity_nr"].map(scope)
    return pd.DataFrame([
        ("records_on_the_corrected_side_of_the_stage_1_chart", len(on_chart)),
        ("of_which_marked_no_inspection", int((code == pulls.NO_INSPECTION).sum())),
        ("of_which_inspections_that_took_place", int((code.notna() & (code != pulls.NO_INSPECTION)).sum())),
        (f"of_which_opened_before_fy{pulls.SERIES_START_FY}_scope_code_not_pulled", int(code.isna().sum())),
    ], columns=["item", "records"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="pull again from the portal")
    parser.add_argument("--preflight-only", action="store_true",
                        help="run the small-window test and stop")
    args = parser.parse_args()

    preflight(args.refresh)
    if args.preflight_only:
        return

    by_year = [pulls.load_federal(fy, args.refresh)[1] for fy in pulls.RECON_YEARS]
    federal_table = pd.DataFrame(by_year)
    federal_total = federal_table.drop(columns="fiscal_year").sum().to_dict()

    cstore, cstore_counts, cstore_all = pulls.load_cstore(args.refresh)
    # Violations are pulled for every convenience-store row, including "No Inspection"
    # records, so that a citation attached to one would be seen rather than assumed absent.
    violations, violation_counts = pulls.load_violations(cstore_all["activity_nr"], args.refresh)
    on_no_inspection = int((~violations["activity_nr"].isin(set(cstore["activity_nr"]))).sum())
    violation_counts["citations_on_no_inspection_records"] = on_no_inspection

    rows = [("federal_all_industries", k, v) for k, v in federal_total.items()]
    rows += [("convenience_store_inspections", k, v) for k, v in cstore_counts.items()]
    rows += [("convenience_store_violations", k, v) for k, v in violation_counts.items()]
    pd.DataFrame(rows, columns=["pull", "step", "rows"]).to_csv(
        DERIVED / "stage2_row_counts.csv", index=False)
    draw_chart(federal_total, cstore_counts, violation_counts)
    on_stage1_chart = stage1_chart_records(cstore_all)
    on_stage1_chart.to_csv(DERIVED / "stage2_stage1_chart_records.csv", index=False)

    files = [n for n in cache.read_manifest() if n.startswith("stage2_")]
    for name in files:
        cache.verify(name)
    print(f"stage 2: check passed, {len(files)} cached files match the manifest")
    print(pd.DataFrame(rows, columns=["pull", "step", "rows"]).to_string(index=False))
    print(on_stage1_chart.to_string(index=False))


if __name__ == "__main__":
    main()
