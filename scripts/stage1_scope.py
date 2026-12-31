"""Stage 1: define the scope and test it against the data, year by year.

Pulls every inspection whose NAICS code starts 445, 447 or 457 (the families
that hold the convenience-store codes of both editions, and the supermarket
code the old analysis used), then:

- counts each code by fiscal year, to show which codes appear in which years;
- shows what was recorded before NAICS codes came into use (SIC 5411, 5541);
- applies the scope filter and proves a planted supermarket row is rejected;
- counts the records the corrected filter finds over the dates of the first
  version's data file, federal and State Plan.

The first version's file is read as a table of one row: its industry code, its
number of rows and its first and last dates. No establishment name is read here.

Run with --refresh to pull again; otherwise it rebuilds from the cache.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import cache, dol_api  # noqa: E402
from pipeline.common import fiscal_year  # noqa: E402
from pipeline.fields import AGENCY, fields_for  # noqa: E402
from pipeline.jurisdiction import program  # noqa: E402
from pipeline.scope import (CODE_TABLE, NO_NAICS, OLD_FILTER_CODE, OLD_FILTER_TITLE,  # noqa: E402
                            filter_scope, in_scope, normalise_code)

ROOT = dol_api.ROOT
DERIVED = ROOT / "data" / "derived"
FIRST_VERSION = DERIVED / "stage1_first_version_file.csv"
FAMILIES = ["445", "447", "457"]
SIC_CODES = ["5411", "5541"]  # grocery stores; gasoline service stations
SIC_FROM, SIC_TO = "1999-09-30", "2006-10-01"  # exclusive bounds: fiscal years 2000 to 2006


def fetch_family(prefix: str):
    fields = fields_for("inspection", "activity_nr", "reporting_id", "site_state",
                        "owner_type", "naics_code", "sic_code", "open_date")
    flt = {"field": "naics_code", "operator": "like", "value": f"{prefix}%"}
    return dol_api.get_all_rows(AGENCY, "inspection", fields, flt, sort_by="activity_nr")


def fetch_sic_era():
    fields = fields_for("inspection", "activity_nr", "sic_code", "naics_code", "open_date")
    flt = {"and": [
        {"field": "sic_code", "operator": "in", "value": SIC_CODES},
        {"field": "open_date", "operator": "gt", "value": SIC_FROM},
        {"field": "open_date", "operator": "lt", "value": SIC_TO},
    ]}
    return dol_api.get_all_rows(AGENCY, "inspection", fields, flt, sort_by="activity_nr")


def planted_row_check(families: pd.DataFrame) -> None:
    """The stage 1 check: a planted supermarket row must not survive the filter."""
    planted = pd.DataFrame([{"activity_nr": -1, "estab_name": "PLANTED SUPERMARKET",
                             "naics_code": OLD_FILTER_CODE}])
    kept = filter_scope(pd.concat([families, planted], ignore_index=True))
    if (kept["activity_nr"] == -1).any() or (kept["naics_code"] == OLD_FILTER_CODE).any():
        raise SystemExit("CHECK FAILED: a supermarket row passed the scope filter")
    if not kept["naics_code"].isin(CODE_TABLE).all():
        raise SystemExit("CHECK FAILED: a row outside the code table passed the scope filter")


def chart_records(same_dates: pd.DataFrame, lo: str, hi: str, n_old: int) -> pd.DataFrame:
    """What the corrected filter finds over the old file's dates: how many records, from
    which program, and between which opening dates."""
    by_program = same_dates["program"].value_counts()
    return pd.DataFrame([
        ("records_in_the_old_file", n_old),
        ("old_file_first_date", lo), ("old_file_last_date", hi),
        ("records_in_scope_in_those_dates", len(same_dates)),
        ("of_which_federal", int(by_program.get("federal", 0))),
        ("of_which_state_plan", int(by_program.get("state_plan", 0))),
        ("first_opening_date_in_scope", same_dates["open_date"].str[:10].min()),
        ("last_opening_date_in_scope", same_dates["open_date"].str[:10].max()),
    ], columns=["item", "value"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="pull again from the portal")
    args = parser.parse_args()

    parts = [cache.cached(f"stage1_inspections_naics_{p}", lambda p=p: fetch_family(p),
                          args.refresh) for p in FAMILIES]
    families = pd.DataFrame([row for part in parts for row in part])
    if families["activity_nr"].duplicated().any():
        raise SystemExit("CHECK FAILED: activity_nr repeats in the pull; paging is not stable")
    families["naics_code"] = families["naics_code"].map(normalise_code)
    families["fiscal_year"] = fiscal_year(families["open_date"])
    families["program"] = families["reporting_id"].map(program)

    planted_row_check(families)
    scope = filter_scope(families)

    DERIVED.mkdir(parents=True, exist_ok=True)

    # 1. Every code in the three families, by fiscal year.
    codes = (families.groupby(["fiscal_year", "naics_code"]).size().rename("records")
             .reset_index())
    codes["in_scope"] = codes["naics_code"].map(in_scope)
    codes.to_csv(DERIVED / "stage1_codes_by_year.csv", index=False)

    # 2. The scope codes side by side, with the old filter's code for comparison.
    wide = (families[families["naics_code"].isin(list(CODE_TABLE) + [OLD_FILTER_CODE])]
            .groupby(["fiscal_year", "naics_code"]).size().unstack(fill_value=0))
    for code in list(CODE_TABLE) + [OLD_FILTER_CODE]:
        if code not in wide:
            wide[code] = 0
    wide = wide[list(CODE_TABLE) + [OLD_FILTER_CODE]]
    by_program = scope.groupby(["fiscal_year", "program"]).size().unstack(fill_value=0)
    table = wide[list(CODE_TABLE)].copy()
    table["in_scope_total"] = table.sum(axis=1)
    table["in_scope_federal"] = by_program.get("federal", 0)
    table["in_scope_state_plan"] = by_program.get("state_plan", 0)
    table[f"old_filter_{OLD_FILTER_CODE}"] = wide[OLD_FILTER_CODE]
    table = table.fillna(0).astype(int).reset_index()
    table.to_csv(DERIVED / "stage1_scope_by_year.csv", index=False)

    # 3. Before NAICS: what the same kinds of store were recorded as.
    sic = pd.DataFrame(cache.cached("stage1_inspections_sic_5411_5541_fy2000_2006",
                                    fetch_sic_era, args.refresh))
    sic["fiscal_year"] = fiscal_year(sic["open_date"])
    sic["naics_code"] = sic["naics_code"].map(normalise_code)
    sic["has_naics"] = sic["naics_code"] != NO_NAICS
    sic["scope_code"] = sic["naics_code"].map(in_scope)
    sic["old_filter_code"] = sic["naics_code"] == OLD_FILTER_CODE
    sic_table = (sic.groupby(["fiscal_year", "sic_code"])
                 .agg(records=("activity_nr", "size"), with_naics_code=("has_naics", "sum"),
                      coded_convenience=("scope_code", "sum"),
                      coded_supermarket_445110=("old_filter_code", "sum")).reset_index())
    sic_table.to_csv(DERIVED / "stage1_sic_era_by_year.csv", index=False)

    # 4. The first version's file beside the corrected filter, over the old file's dates.
    first = pd.read_csv(FIRST_VERSION, dtype={"industry_code": str}).iloc[0]
    if first["industry_code"] != OLD_FILTER_CODE:
        raise SystemExit("CHECK FAILED: the first version's file is not under the old filter's code")
    lo, hi = first["first_date"], first["last_date"]
    same_dates = scope[(scope["open_date"].str[:10] >= lo) & (scope["open_date"].str[:10] <= hi)]
    records = chart_records(same_dates, lo, hi, int(first["rows"]))
    records.to_csv(DERIVED / "stage1_chart_records.csv", index=False)

    # What the run found, for the stop report.
    live_old = families[(families["naics_code"] == OLD_FILTER_CODE)
                        & (families["open_date"].str[:10] >= lo)
                        & (families["open_date"].str[:10] <= hi)]
    print("stage 1: check passed, the planted supermarket row was rejected")
    print(f"stage 1: {len(families):,} records in families {FAMILIES}; "
          f"{len(scope):,} in scope")
    for code, (title, edition, _, _) in CODE_TABLE.items():
        rows = scope[scope["naics_code"] == code]
        span = (f"FY{rows['fiscal_year'].min()} to FY{rows['fiscal_year'].max()}"
                if len(rows) else "never appears")
        print(f"  {code} {title} ({edition} edition): {len(rows):,} rows, {span}")
    print(f"  old filter {OLD_FILTER_CODE} ({OLD_FILTER_TITLE}): first version's file {first['rows']:,} rows; "
          f"portal today, same dates: {len(live_old):,} rows")
    print(table.to_string(index=False))
    print(sic_table.to_string(index=False))
    print(records.to_string(index=False))


if __name__ == "__main__":
    main()
