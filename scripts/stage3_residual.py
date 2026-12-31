"""Stage 3, residual check: where does the difference from the published totals sit?

The reconciliation passed, but every difference is positive, and FY2018 to
FY2021 are 88 to 234 inspections over while FY2022 to FY2025 are 1 to 7 over.
This script looks for the cause. It changes nothing: not the counting rule,
not the tolerance, not the result.

Three tests, each written to a table:
1. By inspection type, for FY2018 (largest difference) and FY2023 (almost
   none), against the breakdown OSHA publishes. One small extra pull.
2. Records numbered late. Activity numbers rise with time, so a record whose
   number belongs to a later month than its opening date was probably entered
   late, possibly after OSHA took its count.
3. Offices that stop appearing after FY2021.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import cache, dol_api, pulls  # noqa: E402
from pipeline.reconcile import CATEGORY_OF_TYPE, PUBLISHED, PUBLISHED_BY_CATEGORY  # noqa: E402

DERIVED = dol_api.ROOT / "data" / "derived"


def by_type(refresh: bool) -> pd.DataFrame:
    rows = []
    for fy in pulls.RESIDUAL_YEARS:
        frame = pd.DataFrame(cache.cached(pulls.residual_name(fy),
                                          lambda fy=fy: pulls.fetch_residual(fy), refresh))
        frame, _ = pulls.dedupe(frame)
        base, _ = pulls.load_federal(fy)
        if set(frame["activity_nr"]) != set(base["activity_nr"]):
            raise ValueError(f"FY{fy}: the residual pull and the stage 2 pull hold different inspections")
        took_place = frame[frame["insp_scope"] != pulls.NO_INSPECTION]
        unknown = set(took_place["insp_type"]) - set(CATEGORY_OF_TYPE)
        if unknown:
            raise ValueError(f"FY{fy}: inspection type(s) with no category: {sorted(map(str, unknown))}")
        computed = took_place["insp_type"].map(CATEGORY_OF_TYPE).value_counts()
        for category, published in PUBLISHED_BY_CATEGORY[fy].items():
            count = int(computed.get(category, 0))
            rows.append({"fiscal_year": fy, "category": category, "published": published,
                         "computed": count, "difference_rows": count - published,
                         "difference_pct": round(100 * (count - published) / published, 2)})
        total = len(took_place)
        rows.append({"fiscal_year": fy, "category": "Total", "published": PUBLISHED[fy],
                     "computed": total, "difference_rows": total - PUBLISHED[fy],
                     "difference_pct": round(100 * (total - PUBLISHED[fy]) / PUBLISHED[fy], 2)})
    return pd.DataFrame(rows)


def federal_inspections() -> pd.DataFrame:
    frames = []
    for fy in pulls.RECON_YEARS:
        frame, _ = pulls.load_federal(fy)
        frames.append(frame[frame["insp_scope"] != pulls.NO_INSPECTION].assign(fiscal_year=fy))
    out = pd.concat(frames, ignore_index=True)
    out["opened"] = pd.to_datetime(out["open_date"].str[:10])
    out["number"] = out["activity_nr"].astype("int64")
    return out


def numbered_late(inspections: pd.DataFrame) -> pd.DataFrame:
    """For each record, the month its activity number is typical of: the latest
    month whose median number is not above it. Then count, per fiscal year, the
    records whose number is typical of a month well after the year ended."""
    month = inspections["opened"].dt.to_period("M")
    median = inspections.groupby(month)["number"].median().sort_index().cummax()
    position = np.searchsorted(median.values, inspections["number"].values, side="right") - 1
    typical = median.index[np.clip(position, 0, len(median) - 1)]
    rows = []
    for fy, group in inspections.assign(typical=typical).groupby("fiscal_year"):
        year_end = pd.Period(f"{fy}-09", freq="M")
        months_after = np.array([(p - year_end).n for p in group["typical"]])
        rows.append({
            "fiscal_year": fy,
            "difference_from_published": len(group) - PUBLISHED[fy],
            "numbered_1_month_or_more_after_year_end": int((months_after >= 1).sum()),
            "numbered_3_months_or_more_after": int((months_after >= 3).sum()),
            "numbered_6_months_or_more_after": int((months_after >= 6).sum()),
            "numbered_12_months_or_more_after": int((months_after >= 12).sum()),
            "months_of_later_data_available": int((median.index.max() - year_end).n),
        })
    return pd.DataFrame(rows)


def offices_that_stop(inspections: pd.DataFrame) -> pd.DataFrame:
    table = inspections.groupby(["reporting_id", "fiscal_year"]).size().unstack(fill_value=0)
    early = table[[2018, 2019, 2020, 2021]].sum(axis=1)
    late = table[[2022, 2023, 2024, 2025]].sum(axis=1)
    stopped = table[(early >= 20) & (late <= 0.05 * early)]
    out = stopped.reset_index()
    out.columns = ["reporting_id"] + [f"fy{c}" for c in stopped.columns]
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="pull again from the portal")
    args = parser.parse_args()

    types = by_type(args.refresh)
    inspections = federal_inspections()
    late = numbered_late(inspections)
    offices = offices_that_stop(inspections)
    DERIVED.mkdir(parents=True, exist_ok=True)
    types.to_csv(DERIVED / "stage3_residual_by_type.csv", index=False)
    late.to_csv(DERIVED / "stage3_residual_numbered_late.csv", index=False)
    offices.to_csv(DERIVED / "stage3_residual_offices.csv", index=False)
    print("stage 3 residual check (nothing in the reconciliation is changed by it)")
    print(types.to_string(index=False))
    print(late.to_string(index=False))
    print(offices.to_string(index=False))


if __name__ == "__main__":
    main()
