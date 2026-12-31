"""Federal or State Plan: which program ran an inspection.

The portal's metadata has no federal/State Plan field. `state_flag` is
described there as "not populated".

Rule (grade: Sourced): the third digit of the seven-digit `reporting_id` is 5
for a State Plan office. Source: the FAQ of the retired enforcedata.dol.gov,
OSHA question 4, as captured by the Internet Archive on 2026-02-22
(web.archive.org/web/20260222152243/https://enforcedata.dol.gov/views/faq.php).
It says the first two digits are the region (01 to 10), that every State Plan
office has 5 as the third digit, that federal offices have 1, 2 or 3, and
that `state_flag` should not be used.

Two details go beyond that source (grade: Judgment):
- any third digit other than 5 is treated as federal (a few rows carry 0 or 7);
- a six-digit value has lost its leading zero and is padded back to seven
  before the rule is applied.

Stage 3 tests the rule against OSHA's published federal totals.

State Plan lists: https://www.osha.gov/stateplans (read 2026-11-21).
"""
from __future__ import annotations

# 22 State Plans covering private-sector and state and local government workers.
STATE_PLANS_ALL_SECTORS = frozenset(
    "AK AZ CA HI IN IA KY MD MI MN NV NM NC OR PR SC TN UT VT VA WA WY".split()
)
# 7 State Plans covering state and local government workers only.
STATE_PLANS_PUBLIC_ONLY = frozenset("CT IL ME MA NJ NY VI".split())

FEDERAL = "federal"
STATE_PLAN = "state_plan"


def program(reporting_id) -> str:
    text = normalise_reporting_id(reporting_id)
    return STATE_PLAN if text[2] == "5" else FEDERAL


def normalise_reporting_id(reporting_id) -> str:
    """Seven digits. A few rows (about 1 in 500 of those read at stage 1) carry
    six: the leading zero of regions 01 to 09 was dropped, and each such value
    matches a known seven-digit office once the zero is restored. Anything else
    stops the run rather than being guessed at.
    """
    text = "" if reporting_id is None else str(reporting_id).strip()
    if len(text) == 6 and text.isdigit():
        text = "0" + text
    if len(text) != 7 or not text.isdigit():
        raise ValueError(f"unexpected reporting_id {text!r}: expected seven digits")
    return text


def private_sector_program(site_state) -> str:
    """Which program covers private employers in a state (grade: Sourced).

    The 22 State Plans that cover private employers are State Plan. Everywhere
    else is federal, including the seven states and territories whose plans
    cover state and local government workers only: there, private employers
    are federal OSHA's.

    Source: osha.gov/stateplans (the two lists) and
    osha.gov/stateplans/approvedstateplans (approval dates), read 2026-11-21.
    The second page shows that the grouping is the same for every year of the
    series: all 22 were first approved between 1972 and 1977, the Virgin
    Islands gave up private-sector coverage on 2003-07-01, before FY2004
    began, and the plans approved since (Illinois 2009, Maine 2015,
    Massachusetts 2022) cover government workers only.
    """
    return STATE_PLAN if site_state in STATE_PLANS_ALL_SECTORS else FEDERAL


PROGRAM_LABEL = {FEDERAL: "Federal OSHA", STATE_PLAN: "State Plan"}


def plan_status(site_state) -> str:
    if site_state in STATE_PLANS_ALL_SECTORS:
        return "State Plan, all sectors"
    if site_state in STATE_PLANS_PUBLIC_ONLY:
        return "State Plan, government workers only"
    return "Federal OSHA state"
