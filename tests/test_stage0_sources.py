"""Stage 0 check: every field the pipeline uses is listed with its source."""
import copy

import pytest

from pipeline import cache
from pipeline.dol_api import ROOT
from pipeline.fields import USED_FIELDS, fields_for, undeclared_or_unknown


@pytest.fixture(scope="module")
def metadata():
    # cache.verify also proves the committed metadata still matches the manifest.
    return {e: cache.verify(f"reference/metadata_{e}") for e in USED_FIELDS}


def test_every_used_field_is_in_the_portals_metadata(metadata):
    assert undeclared_or_unknown(USED_FIELDS, metadata) == []


def test_every_used_field_is_listed_in_sources_md(metadata):
    text = (ROOT / "docs" / "sources.md").read_text()
    used_section = text.split("## Fields the pipeline uses")[1].split("## Federal or State Plan")[0]
    assert "json/metadata" in used_section and "Sourced" in used_section
    for endpoint, fields in USED_FIELDS.items():
        section = used_section.split(f"### `{endpoint}`")[1].split("### ")[0]
        for name in fields:
            assert f"| `{name}` |" in section, f"{endpoint}.{name} is not listed"


def test_catalog_lists_both_datasets():
    catalog = cache.verify("reference/catalog")
    osha = {d["api_url"]: d["id"] for d in catalog if d["agency"]["abbr"] == "OSHA"}
    assert osha["inspection"] == 10334 and osha["violation"] == 10338


def test_control_a_made_up_field_fails_the_check(metadata):
    """Control that must fail: a field the portal does not publish."""
    planted = copy.deepcopy(USED_FIELDS)
    planted["inspection"]["federal_or_state"] = (0, "planted")
    assert undeclared_or_unknown(planted, metadata) == ["inspection.federal_or_state"]


def test_a_script_cannot_request_an_undeclared_field():
    with pytest.raises(KeyError):
        fields_for("inspection", "activity_nr", "nr_in_estab")
