"""Stage 2 pulls: what is requested, in what windows, and how it is loaded.

Three pulls, each cached as raw files with a manifest entry:

1. Every federal inspection for the reconciliation years, one file per fiscal
   year. Federal offices are selected on the server, then the rule is applied
   again here, because the server pattern is deliberately a little too wide.
2. Every convenience-store inspection, federal and State Plan, from the first
   fully coded fiscal year.
3. Every violation row for those convenience-store inspections.

All inspection pulls page on activity_nr (see dol_api.get_all_rows_keyset).
Raw files hold the rows as returned (the stage 1 files without the store's
name); duplicates and out-of-rule rows
are removed on load, and counted.
"""
from __future__ import annotations

import pandas as pd

from pipeline import cache, dol_api
from pipeline.common import fiscal_year
from pipeline.fields import AGENCY, fields_for
from pipeline.jurisdiction import FEDERAL, normalise_reporting_id, program
from pipeline.scope import CODE_TABLE

# Fiscal years with a published federal total to reconcile against.
RECON_YEARS = list(range(2018, 2026))
# First fiscal year in which every inspection carries a NAICS code.
SERIES_START_FY = 2004
# The stage 1 pulls: every record under the three code families.
STAGE1_PULLS = ("stage1_inspections_naics_445", "stage1_inspections_naics_447",
                "stage1_inspections_naics_457")
# Metadata: insp_scope D = "NoInspection". The archived enforcedata FAQ says the table
# includes these records, "where an attempted inspection could not take place".
NO_INSPECTION = "D"
VIOLATION_IDS_PER_REQUEST = 120

FEDERAL_FIELDS = ("activity_nr", "reporting_id", "open_date", "insp_scope")
CSTORE_FIELDS = ("activity_nr", "reporting_id", "site_state", "owner_type", "naics_code",
                 "open_date", "insp_scope")
VIOLATION_FIELDS = ("activity_nr", "citation_id", "delete_flag", "standard", "viol_type",
                    "issuance_date")


def stage1_records(columns=("activity_nr", "naics_code", "open_date")) -> pd.DataFrame:
    """These fields of every record in the stage 1 pulls. Reads the cache only."""
    rows = [row for name in STAGE1_PULLS for row in cache.verify(name)]
    return pd.DataFrame(rows, columns=list(columns)).drop_duplicates("activity_nr")


def fy_window(fy: int) -> tuple[str, str]:
    """First and last day of a fiscal year."""
    return f"{fy - 1}-10-01", f"{fy}-09-30"


def date_conditions(first_day: str, last_day: str) -> list[dict]:
    """open_date within [first_day, last_day]. The API has gt and lt but no 'between'."""
    before = (pd.Timestamp(first_day) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    after = (pd.Timestamp(last_day) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    return [{"field": "open_date", "operator": "gt", "value": before},
            {"field": "open_date", "operator": "lt", "value": after}]


def federal_office_condition() -> dict:
    """Server-side selection of federal offices.

    The API has `like` but no "not like", so "third digit is not 5" is written
    as nine patterns, one per other digit. A tenth pattern takes every
    six-digit value (a dropped leading zero): its third character is not the
    real third digit, so the server cannot judge it. The result is a superset
    of the federal rows; `load_federal` applies the real rule to what comes back.
    """
    patterns = [f"__{d}%" for d in "012346789"] + ["______"]
    return {"or": [{"field": "reporting_id", "operator": "like", "value": p} for p in patterns]}


def fetch_inspections(conditions: list[dict], fields: tuple, page_size: int = dol_api.MAX_RECORDS):
    rows, urls, page_rows = dol_api.get_all_rows_keyset(
        AGENCY, "inspection", fields_for("inspection", *fields), conditions,
        key="activity_nr", page_size=page_size)
    return rows, urls, {"rows_per_request": page_rows, "page_size": page_size}


def federal_name(fy: int) -> str:
    return f"stage2_federal_inspections/fy{fy}"


def fetch_federal(fy: int):
    conditions = date_conditions(*fy_window(fy)) + [federal_office_condition()]
    return fetch_inspections(conditions, FEDERAL_FIELDS)


def dedupe(frame: pd.DataFrame, key: str = "activity_nr") -> tuple[pd.DataFrame, int]:
    """Remove repeated keys, keeping the first. Returns (frame, rows removed)."""
    kept = frame.drop_duplicates(subset=key, keep="first")
    return kept, len(frame) - len(kept)


def check_window(frame: pd.DataFrame, first_day: str, last_day: str, what: str) -> None:
    days = frame["open_date"].str[:10]
    if len(frame) and (days.min() < first_day or days.max() > last_day):
        raise ValueError(f"{what}: open_date outside {first_day} to {last_day}")


def load_federal(fy: int, refresh: bool = False) -> tuple[pd.DataFrame, dict]:
    """Federal inspections for one fiscal year, with the counts at each step."""
    raw = pd.DataFrame(cache.cached(federal_name(fy), lambda: fetch_federal(fy), refresh))
    check_window(raw, *fy_window(fy), what=federal_name(fy))
    frame, duplicates = dedupe(raw)
    frame = frame.assign(reporting_id_as_recorded=frame["reporting_id"].astype(str).str.strip(),
                         reporting_id=frame["reporting_id"].map(normalise_reporting_id))
    is_federal = frame["reporting_id"].map(program) == FEDERAL
    federal = frame[is_federal].copy()
    counts = {
        "fiscal_year": fy,
        "returned": len(raw),
        "duplicates_removed": duplicates,
        "state_plan_removed": int((~is_federal).sum()),
        "federal_rows": len(federal),
        "no_inspection_rows": int((federal["insp_scope"] == NO_INSPECTION).sum()),
    }
    counts["federal_inspections"] = counts["federal_rows"] - counts["no_inspection_rows"]
    return federal, counts


CSTORE_NAME = "stage2_cstore_inspections"


def cstore_conditions() -> list[dict]:
    """The scope: the two industry codes, opened on or after the series start."""
    first_day = fy_window(SERIES_START_FY)[0]
    on_or_after = date_conditions(first_day, first_day)[0]  # open_date > the day before
    return [{"field": "naics_code", "operator": "in", "value": sorted(CODE_TABLE)}, on_or_after]


def fetch_cstore():
    return fetch_inspections(cstore_conditions(), CSTORE_FIELDS)


def load_cstore(refresh: bool = False) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """Convenience-store inspections, federal and State Plan, FY2004 on.

    Returns (inspections that took place, counts, all rows including "No Inspection").
    """
    raw = pd.DataFrame(cache.cached(CSTORE_NAME, fetch_cstore, refresh))
    if not raw["naics_code"].isin(CODE_TABLE).all():
        raise ValueError("a row outside the code table came back from the scope pull")
    frame, duplicates = dedupe(raw)
    frame = frame.assign(
        reporting_id=frame["reporting_id"].map(normalise_reporting_id),
        fiscal_year=fiscal_year(frame["open_date"]),
    )
    frame["program"] = frame["reporting_id"].map(program)
    if frame["fiscal_year"].min() < SERIES_START_FY:
        raise ValueError("a row before the series start came back from the scope pull")
    kept = frame[frame["insp_scope"] != NO_INSPECTION].copy()
    counts = {
        "returned": len(raw),
        "duplicates_removed": duplicates,
        "rows": len(frame),
        "no_inspection_rows": len(frame) - len(kept),
        "inspections": len(kept),
        "federal": int((kept["program"] == FEDERAL).sum()),
        "state_plan": int((kept["program"] != FEDERAL).sum()),
    }
    return kept, counts, frame


def violation_parts(activity_nrs) -> list[list[int]]:
    ids = sorted(int(a) for a in set(activity_nrs))
    n = VIOLATION_IDS_PER_REQUEST
    return [ids[i:i + n] for i in range(0, len(ids), n)]


def violation_name(part: int) -> str:
    return f"stage2_cstore_violations/part_{part:03d}"


def fetch_violations(ids: list[int]):
    """One request per part. The violation table has no industry code, so the only
    way in is the list of inspection numbers, and the query string limit sets how
    many fit in one request."""
    flt = {"field": "activity_nr", "operator": "in", "value": ids}
    limit = dol_api.MAX_RECORDS
    rows, url = dol_api.get_rows(AGENCY, "violation", fields_for("violation", *VIOLATION_FIELDS),
                                 flt, sort_by="activity_nr", limit=limit)
    if len(rows) >= limit:
        raise dol_api.DolApiError("a violation part filled a whole page; use smaller parts")
    return rows, [url], {"rows_per_request": [len(rows)], "page_size": limit,
                         "inspections_requested": len(ids)}


def load_violations(inspection_ids, refresh: bool = False) -> tuple[pd.DataFrame, dict]:
    """Violation rows for the given inspections, with the counts at each step."""
    wanted = {int(a) for a in inspection_ids}
    parts = violation_parts(wanted)
    rows = []
    for number, ids in enumerate(parts, start=1):
        rows += cache.cached(violation_name(number), lambda ids=ids: fetch_violations(ids), refresh)
    raw = pd.DataFrame(rows, columns=list(VIOLATION_FIELDS))
    if not raw["activity_nr"].isin(wanted).all():
        raise ValueError("a violation came back for an inspection that was not asked for")
    frame, duplicates = dedupe_pair(raw)
    kept = frame[frame["delete_flag"] != "X"].copy()
    counts = {
        "parts": len(parts),
        "returned": len(raw),
        "duplicates_removed": duplicates,
        "deleted_citations": len(frame) - len(kept),
        "citations": len(kept),
        "inspections_with_a_citation": int(kept["activity_nr"].nunique()),
    }
    return kept, counts


def dedupe_pair(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    kept = frame.drop_duplicates(subset=["activity_nr", "citation_id"], keep="first")
    return kept, len(frame) - len(kept)


# --- The stage 3 residual check: one small extra pull, two fiscal years -------------
# FY2018 has the largest difference from the published total and FY2023 almost none.
RESIDUAL_YEARS = (2018, 2023)
RESIDUAL_FIELDS = ("activity_nr", "insp_scope", "insp_type", "why_no_insp", "owner_type",
                   "safety_hlth")


def residual_name(fy: int) -> str:
    return f"stage3_residual/fy{fy}_types"


def fetch_residual(fy: int):
    conditions = date_conditions(*fy_window(fy)) + [federal_office_condition()]
    return fetch_inspections(conditions, RESIDUAL_FIELDS)


# --- The stage 6 robustness check: the inspection type of each store inspection ------
# One request, the same scope as the stage 2 pull. It is a later snapshot of a table
# that is reloaded daily, so it is joined to the stage 2 inspections by activity_nr
# and never replaces them: the stage 6 figures are built from the stage 2 pull alone.
CSTORE_TYPES_NAME = "stage6_cstore_types"
CSTORE_TYPE_FIELDS = ("activity_nr", "insp_type")


def fetch_cstore_types():
    limit = dol_api.MAX_RECORDS
    rows, url = dol_api.get_rows(AGENCY, "inspection", fields_for("inspection", *CSTORE_TYPE_FIELDS),
                                 {"and": cstore_conditions()}, sort_by="activity_nr", limit=limit)
    if len(rows) >= limit:
        raise dol_api.DolApiError("the inspection-type pull filled a whole page; page it")
    return rows, [url], {"rows_per_request": [len(rows)], "page_size": limit}


def load_cstore_types(refresh: bool = False) -> pd.DataFrame:
    """activity_nr and insp_type, one row per inspection number."""
    raw = pd.DataFrame(cache.cached(CSTORE_TYPES_NAME, fetch_cstore_types, refresh),
                       columns=list(CSTORE_TYPE_FIELDS))
    frame, _ = dedupe(raw)
    return frame
