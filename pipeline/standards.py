"""Reading the `standard` field of a citation.

Federal numbering is written as part and section run together, then the
paragraph: "19101200 E01" is 29 CFR 1910.1200(e)(1). This module reads the
part and section only, so citations are grouped at the section level.
"5A0001" is section 5(a)(1) of the OSH Act, the general duty clause.

State Plans that adopt the federal standards by reference use the same
numbering. Others (Washington, Oregon, California and Michigan most of all)
cite their own codes, which this module does not try to read: there is no
common scale to rank them on.

Titles (grade: Sourced): the section titles on OSHA's own listing pages,
osha.gov/laws-regs/regulations/standardnumber/1910 and .../1904, read
2026-11-21. Three sections are titled only "General requirements" or
"General"; the words in brackets name their subject and are added here.
"""
from __future__ import annotations

import re

GENERAL_DUTY = "OSH Act 5(a)(1)"
_FEDERAL = re.compile(r"^(19\d\d)(\d{4})(?:\s|$)")

TITLES = {
    "1904.39": "Reporting fatalities, hospitalizations, amputations, and losses of an eye",
    "1910.22": "General requirements [walking-working surfaces]",
    "1910.23": "Ladders",
    "1910.36": "Design and construction requirements for exit routes",
    "1910.37": "Maintenance, safeguards, and operational features for exit routes",
    "1910.132": "General requirements [personal protective equipment]",
    "1910.133": "Eye and face protection",
    "1910.141": "Sanitation",
    "1910.146": "Permit-required confined spaces",
    "1910.147": "The control of hazardous energy (lockout/tagout)",
    "1910.151": "Medical services and first aid",
    "1910.157": "Portable fire extinguishers",
    "1910.303": "General [electrical]",
    "1910.304": "Wiring design and protection",
    "1910.305": "Wiring methods, components, and equipment for general use",
    "1910.1030": "Bloodborne pathogens",
    "1910.1200": "Hazard Communication",
    GENERAL_DUTY: "General duty clause",
}


def section(standard) -> str | None:
    """'1910.1200' for a federally numbered standard, None for a state's own code."""
    text = "" if standard is None else str(standard).strip().upper()
    match = _FEDERAL.match(text)
    if match:
        return f"{match.group(1)}.{int(match.group(2))}"
    if text.startswith("5A0001"):
        return GENERAL_DUTY
    return None


def title(section_number: str) -> str:
    return TITLES.get(section_number, "")
