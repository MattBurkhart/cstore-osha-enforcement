"""Stage 3: reconcile computed federal inspection counts with OSHA's published totals.

Everything that decides the result is fixed here, in a commit made before the
pull: the published totals, the tolerance, and what is counted.

Published totals (grade: Sourced). "Total Inspections" by fiscal year from
OSHA's enforcement summary pages, read 2026-11-21:
- osha.gov/enforcement/2019-enforcement-summary  (FY2018, FY2019)
- osha.gov/enforcement/2021-enforcement-summary  (FY2020, FY2021)
- osha.gov/enforcement/2024-enforcement-summary  (FY2022, FY2023, FY2024)
- osha.gov/enforcement/current-enforcement-summary  (FY2025)
Each later page repeats the earlier years with the same figures.

The part of each page that carries these figures is cached as served
(pipeline/published.py). Stage 3 and a test read the figures from the cached
excerpts and stop if a constant below differs from them.

A second official figure for FY2024: osha.gov/data/commonstats gives
"FY 2024 total federal inspections: 34,696", which is 71 more than the
enforcement summary's 34,625. The reconciliation is judged against the
enforcement summary, because it is the one series that covers every year.
The other figure is reported beside it, not chosen between.

What is counted (grade: Judgment). Rows of the inspection table with a federal
reporting_id (pipeline/jurisdiction.py), an open_date in the fiscal year, and
insp_scope other than D. D is the metadata's code for "NoInspection": an
attempted inspection that did not take place. OSHA's pages do not say whether
their totals include such records, so the count of all federal rows is
reported alongside. The tolerance applies to the first.
"""
from __future__ import annotations

import pandas as pd

# Within 1% per year. Set before the comparison is run.
TOLERANCE = 0.01

PUBLISHED = {
    2018: 32_023, 2019: 33_393, 2020: 21_710, 2021: 24_333,
    2022: 31_820, 2023: 34_221, 2024: 34_625, 2025: 30_273,
}
# The page each total was read from (cache names in pipeline/published.py).
PUBLISHED_SOURCE = {
    2018: "published/2019-enforcement-summary", 2019: "published/2019-enforcement-summary",
    2020: "published/2021-enforcement-summary", 2021: "published/2021-enforcement-summary",
    2022: "published/2024-enforcement-summary", 2023: "published/2024-enforcement-summary",
    2024: "published/2024-enforcement-summary", 2025: "published/current-enforcement-summary",
}
# A second official figure where one exists: {fiscal year: (total, where)}.
PUBLISHED_ELSEWHERE = {2024: (34_696, "osha.gov/data/commonstats")}


class ReconciliationError(RuntimeError):
    pass


def reconcile(computed: dict, published: dict = PUBLISHED,
              tolerance: float = TOLERANCE) -> pd.DataFrame:
    """Compare year by year. A year missing on either side stops the run:
    a reconciliation that silently skips a year has not reconciled it."""
    missing = sorted(set(published) - set(computed))
    if missing:
        raise ReconciliationError(f"no computed count for fiscal year(s) {missing}")
    unpublished = sorted(set(computed) - set(published))
    if unpublished:
        raise ReconciliationError(f"no published total for fiscal year(s) {unpublished}")
    rows = []
    for fy in sorted(published):
        difference = int(computed[fy]) - published[fy]
        rows.append({
            "fiscal_year": fy,
            "published": published[fy],
            "computed": int(computed[fy]),
            "difference_rows": difference,
            "difference_pct": round(100 * difference / published[fy], 2),
            "within_tolerance": abs(difference) <= tolerance * published[fy],
        })
    return pd.DataFrame(rows)


# --- For the residual check (scripts/stage3_residual.py) and the stage 6 check by type
# (scripts/stage6_by_type.py). Not used by the reconciliation or by the stage 6 figures. ---
# Published breakdown of "Total Inspections", from the enforcement summary pages
# (FY2018: osha.gov/enforcement/2019-enforcement-summary; FY2023:
# osha.gov/enforcement/2023-enforcement-summary; both read 2026-11-21). Grade: Sourced.
PUBLISHED_BY_CATEGORY = {
    2018: {"Programmed": 13_956, "Fatality/Catastrophe": 941, "Complaints": 7_489,
           "Referrals": 6_463, "Other unprogrammed": 3_174},
    2023: {"Programmed": 15_844, "Fatality/Catastrophe": 952, "Complaints": 8_221,
           "Referrals": 6_419, "Other unprogrammed": 2_785},
}
PUBLISHED_BY_CATEGORY_SOURCE = {2018: "published/2019-enforcement-summary",
                                2023: "published/2023-enforcement-summary"}
# Which insp_type codes make up each published category. Grade: Judgment. OSHA's pages
# do not give the mapping; it is checked by how well it fits FY2023.
CATEGORY_OF_TYPE = {
    "H": "Programmed", "I": "Programmed", "K": "Programmed",
    "M": "Fatality/Catastrophe", "A": "Fatality/Catastrophe",
    "B": "Complaints", "C": "Referrals",
    "D": "Other unprogrammed", "E": "Other unprogrammed", "F": "Other unprogrammed",
    "G": "Other unprogrammed", "J": "Other unprogrammed", "L": "Other unprogrammed",
    "N": "Other unprogrammed",
}
# The portal's own names for the insp_type codes (metadata, listed in docs/sources.md). Grade: Sourced.
TYPE_NAME = {
    "A": "Accident", "B": "Complaint", "C": "Referral", "D": "Monitoring", "E": "Variance",
    "F": "FollowUp", "G": "Unprog Rel", "H": "Planned", "I": "Prog Related", "J": "Unprog Other",
    "K": "Prog Other", "L": "Other-L", "M": "Fat/Cat", "N": "Unprog Emph",
}
