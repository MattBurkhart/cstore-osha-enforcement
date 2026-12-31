"""Stage 3: reconcile federal inspection counts with OSHA's published totals.

Counts every federal inspection by fiscal year from the stage 2 cache and
compares it with the published total. The tolerance, the published totals and
the counting rule live in pipeline/reconcile.py and were committed before the
pull. A miss is reported as a miss; nothing here adjusts the count to fit.

Check: within 1% per year. A miss stops the build: the table and the chart are
written first, so the miss is on record, and then the script exits with an
error so that no later stage is built on a series that did not reconcile.
Chart: computed beside published, by fiscal year.

Before anything else, every typed-in published figure is compared with the
same figure on OSHA's page as cached (pipeline/published.py), and the build
stops if one differs.

What the reconciliation covers is federal inspections in all industries. Two
more tables say how it bears on this project's own rows:
- every federal convenience-store record for the reconciled years must be in
  the reconciled files, with the same scope code and the same opening date
  (a record that is not stops the build, after the table is written);
- how many federal inspections the two Judgment details of the office rule
  touch (a third digit other than 1, 2, 3 or 5; a six-digit id).
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import cache, dol_api, pulls  # noqa: E402
from pipeline.common import save_chart  # noqa: E402
from pipeline.jurisdiction import FEDERAL  # noqa: E402
from pipeline import published as published_pages  # noqa: E402
from pipeline.reconcile import (PUBLISHED, PUBLISHED_BY_CATEGORY, PUBLISHED_BY_CATEGORY_SOURCE,  # noqa: E402
                                PUBLISHED_ELSEWHERE, PUBLISHED_SOURCE, TOLERANCE, reconcile)

ROOT = dol_api.ROOT
DERIVED = ROOT / "data" / "derived"
CHARTS = ROOT / "charts"


def draw_chart(table: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(11, 5.2))
    x = range(len(table))
    width = 0.38
    ax.bar([i - width / 2 for i in x], table["published"], width, color="#9a9a9a",
           label="Published by OSHA")
    ax.bar([i + width / 2 for i in x], table["computed"], width, color="#1f6f8b",
           label="Computed from the inspection table")
    top = max(table["published"].max(), table["computed"].max())
    for i, row in table.reset_index(drop=True).iterrows():
        verdict = "within 1%" if row["within_tolerance"] else "MISS"
        ax.text(i, max(row["published"], row["computed"]) + top * 0.015,
                f"{row['difference_rows']:+,}\n{row['difference_pct']:+.2f}%\n{verdict}",
                ha="center", va="bottom", fontsize=9,
                color="#222222" if row["within_tolerance"] else "#b3261e")
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"FY{fy}" for fy in table["fiscal_year"]])
    ax.set_ylim(0, top * 1.22)
    ax.set_ylabel("Federal inspections")
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="lower left", frameon=False, ncol=2, bbox_to_anchor=(0, 1.0))
    fig.suptitle("Stage 3: federal inspections in all industries, computed beside published", fontsize=13,
                 x=0.01, ha="left")
    fig.text(0.01, 0.01,
             "Labels: computed minus published, in inspections and in percent. Tolerance: 1% a year, "
             "set before the comparison.\nPublished: OSHA enforcement summaries, \"Total Inspections\". "
             "Computed: federal offices, excluding records marked No Inspection. Both count every "
             "industry, not convenience stores alone.",
             fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.07, 1, 0.93))
    save_chart(fig, CHARTS / "stage3_reconciliation.png")
    plt.close(fig)


def store_rows(federal_by_year: dict, store_records: pd.DataFrame) -> pd.DataFrame:
    """Are this project's federal store records in the files that were reconciled?

    `federal_by_year` is {fiscal year: the federal rows of that year's reconciled
    file}; `store_records` is every federal convenience-store record, with
    fiscal_year. One row per fiscal year."""
    rows = []
    for fy, federal in federal_by_year.items():
        part = store_records[store_records["fiscal_year"] == fy]
        merged = part.merge(federal[["activity_nr", "open_date", "insp_scope"]], on="activity_nr",
                            how="left", suffixes=("", "_reconciled"), indicator=True)
        found = merged["_merge"] == "both"
        same = (found & (merged["insp_scope"] == merged["insp_scope_reconciled"])
                & (merged["open_date"].str[:10] == merged["open_date_reconciled"].str[:10]))
        inspections = int((federal["insp_scope"] != pulls.NO_INSPECTION).sum())
        took_place = int((part["insp_scope"] != pulls.NO_INSPECTION).sum())
        rows.append({
            "fiscal_year": fy,
            "federal_store_records": len(part),
            "found_in_the_reconciled_file": int(found.sum()),
            "with_the_same_scope_and_opening_date": int(same.sum()),
            "federal_store_inspections": took_place,
            "federal_inspections_all_industries": inspections,
            "store_inspections_per_10000_federal": round(10000 * took_place / inspections, 1),
        })
    return pd.DataFrame(rows)


def rule_details(federal_by_year: dict) -> pd.DataFrame:
    """How many federal inspections each part of the office rule decides."""
    frames = [f[f["insp_scope"] != pulls.NO_INSPECTION] for f in federal_by_year.values()]
    ids = pd.concat(frames, ignore_index=True)
    third = ids["reporting_id"].str[2]
    padded = ids["reporting_id_as_recorded"].str.len() == 6
    rows = [
        ("third digit 1, 2 or 3: a federal office in the source", "Sourced", int(third.isin(list("123")).sum())),
        ("third digit other than 1, 2, 3 or 5: treated as federal", "Judgment",
         int((~third.isin(list("1235"))).sum())),
        ("six-digit id, padded with a leading zero", "Judgment", int(padded.sum())),
    ]
    table = pd.DataFrame(rows, columns=["part_of_the_rule", "grade", "federal_inspections"])
    table["all_federal_inspections"] = len(ids)
    return table


def published_sources() -> pd.DataFrame:
    """Every typed-in published figure beside the same figure on OSHA's page as cached.
    Stops the build if one differs."""
    rows = published_pages.compare(PUBLISHED, PUBLISHED_SOURCE, PUBLISHED_ELSEWHERE,
                                   PUBLISHED_BY_CATEGORY, PUBLISHED_BY_CATEGORY_SOURCE)
    table = pd.DataFrame(rows)
    entries = {published_pages.PAGES[name].removeprefix("https://www."): cache.entry(name)
               for name in published_pages.PAGES}
    for column in ("retrieved_at_utc", "page_bytes", "page_sha256", "excerpt_sha256"):
        table[column] = table["page"].map(lambda page: entries[page][column])
    return table


def main(published: dict = PUBLISHED) -> None:
    sources = published_sources()
    DERIVED.mkdir(parents=True, exist_ok=True)
    sources.to_csv(DERIVED / "stage3_published_sources.csv", index=False)
    published_pages.check(sources.to_dict("records"))
    print(f"stage 3: {len(sources)} comparisons of a typed-in published figure with OSHA's page "
          f"as cached, all the same ({int(sources['cited_for_it'].sum())} figures on the page cited "
          f"for them, {int((~sources['cited_for_it']).sum())} repeats on other pages)")

    counts = pd.DataFrame([pulls.load_federal(fy)[1] for fy in pulls.RECON_YEARS])
    computed = dict(zip(counts["fiscal_year"], counts["federal_inspections"]))
    table = reconcile(computed, published, TOLERANCE)

    # Reported alongside, not judged: the count with "No Inspection" records left in,
    # and the second official figure where one exists.
    table["no_inspection_rows"] = counts["no_inspection_rows"].values
    table["all_federal_rows"] = counts["federal_rows"].values
    table["all_rows_difference_rows"] = table["all_federal_rows"] - table["published"]
    table["all_rows_difference_pct"] = (100 * table["all_rows_difference_rows"]
                                        / table["published"]).round(2)
    other = {fy: total for fy, (total, _) in PUBLISHED_ELSEWHERE.items()}
    table["published_elsewhere"] = table["fiscal_year"].map(other).astype("Int64")
    table["difference_from_elsewhere_rows"] = (table["computed"]
                                               - table["published_elsewhere"]).astype("Int64")

    federal_by_year = {fy: pulls.load_federal(fy)[0] for fy in pulls.RECON_YEARS}
    _, _, every_store_record = pulls.load_cstore()
    federal_store = every_store_record[every_store_record["program"] == FEDERAL]
    stores = store_rows(federal_by_year, federal_store)
    details = rule_details(federal_by_year)

    DERIVED.mkdir(parents=True, exist_ok=True)
    table.to_csv(DERIVED / "stage3_reconciliation.csv", index=False)
    stores.to_csv(DERIVED / "stage3_store_rows.csv", index=False)
    details.to_csv(DERIVED / "stage3_rule_details.csv", index=False)
    draw_chart(table)

    passed = int(table["within_tolerance"].sum())
    print(table.to_string(index=False))
    if passed == len(table):
        print(f"stage 3: RECONCILED, all {len(table)} fiscal years within "
              f"{TOLERANCE:.0%} of the published total")
    else:
        missed = list(table.loc[~table["within_tolerance"], "fiscal_year"])
        raise SystemExit(
            f"stage 3: MISS in fiscal year(s) {missed}; {passed} of {len(table)} within "
            f"{TOLERANCE:.0%}. The miss is written to data/derived/stage3_reconciliation.csv "
            "and is not adjusted. The build stops here.")
    print(stores.to_string(index=False))
    print(details.to_string(index=False))
    absent = int((stores["federal_store_records"] - stores["with_the_same_scope_and_opening_date"]).sum())
    if absent:
        raise SystemExit(
            f"stage 3: {absent} federal convenience-store record(s) for the reconciled years are not in "
            "the reconciled files with the same scope and opening date. The count is written to "
            "data/derived/stage3_store_rows.csv. The build stops here.")
    print(f"stage 3: all {int(stores['federal_store_records'].sum())} federal convenience-store records "
          "for the reconciled years are in the reconciled files, with the same scope and opening date")


if __name__ == "__main__":
    main()
