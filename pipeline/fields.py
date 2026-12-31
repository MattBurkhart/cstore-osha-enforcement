"""Every API field the pipeline uses, in one place.

The stage 0 check (tests/test_stage0_sources.py) requires each field named
here to exist in the portal's own metadata for its dataset and to be listed in
docs/sources.md. Scripts take their `fields=` lists from here, so a field
cannot be used without being declared.
"""
from __future__ import annotations

AGENCY = "OSHA"

# dataset endpoint -> {field: (first stage that uses it, what it is used for)}
USED_FIELDS: dict[str, dict[str, tuple[int, str]]] = {
    "inspection": {
        "activity_nr": (0, "Inspection identifier; the paging sort key and the link to violations"),
        "reporting_id": (0, "Separates federal from State Plan inspections (third digit)"),
        "site_state": (0, "State of the inspected site"),
        "owner_type": (0, "Private, local government, state government or federal employer"),
        "open_date": (0, "Date the inspection started; sets the fiscal year"),
        "load_dt": (0, "When the record was last loaded; shows how fresh the table is"),
        "naics_code": (1, "Industry code; the scope filter"),
        "sic_code": (1, "Older industry code; shows what was recorded before NAICS"),
        "insp_scope": (2, "D marks a record where no inspection took place; stage 6 also splits by the other codes"),
        "insp_type": (3, "Complaint, referral, planned and so on. Stage 3: to look for the source of the difference. Stage 6: the check of the result by type of inspection"),
        "why_no_insp": (3, "Reason no inspection took place; only to look for the source of the stage 3 difference"),
        "safety_hlth": (3, "Safety or health inspection; only to look for the source of the stage 3 difference"),
    },
    "violation": {
        "activity_nr": (2, "Links a citation to its inspection"),
        "citation_id": (2, "Citation, item and group number within an inspection (used at stage 6)"),
        "delete_flag": (2, "X marks a deleted citation, which is excluded"),
        "standard": (2, "OSHA standard cited (used at stage 6)"),
        "viol_type": (2, "Serious, willful, repeat, other or unclassified (used at stage 6)"),
        "issuance_date": (2, "Date the citation was issued (used at stage 6)"),
        "load_dt": (0, "When the record was last loaded; shows how fresh the table is"),
    },
}


def fields_for(endpoint: str, *names: str) -> list[str]:
    """Field names for a request, checked against the declared list."""
    declared = USED_FIELDS[endpoint]
    for name in names:
        if name not in declared:
            raise KeyError(f"{endpoint}.{name} is not declared in pipeline/fields.py")
    return list(names)


def undeclared_or_unknown(used: dict[str, dict], metadata: dict[str, list[dict]]) -> list[str]:
    """Fields that are used but absent from the portal's metadata. Empty means pass."""
    missing = []
    for endpoint, fields in used.items():
        known = {v["short_name"] for v in metadata.get(endpoint, [])}
        missing += [f"{endpoint}.{name}" for name in fields if name not in known]
    return missing
