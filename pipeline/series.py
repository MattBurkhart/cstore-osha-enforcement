"""Which years are in a series, which is provisional, and which inspections
are too recent for their citations to have been issued.

Everything is fixed from the date of the cached pull, so a rebuild from the
cache gives the same answer on any day.

Delay before an inspection appears (grade: Derived from the data). The table
is reloaded daily. In the stage 0 probe, loaded 2026-11-20, the newest
inspection was opened on 2026-11-17, and weekly counts are at their usual
level up to about two weeks before the load. A fiscal year that ended seven
weeks before the pull is therefore complete as a count of inspections opened.
It is still marked provisional: records can be edited, and its citations are
not all issued.

Delay before citations appear (grade: Sourced, checked against the data). The
archived enforcedata FAQ says OSHA has up to six months to issue a citation,
and that citation information is not shown until 30 days after the employer
receives it. 180 + 30 = 210 days. In the cached data the first citation was
issued within 210 days of the opening date for every federal inspection with a
citation and for 99.8% of State Plan ones (stage 6 writes the table). Stage 6
therefore leaves out inspections opened less than 210 days before the pull.
"""
from __future__ import annotations

import pandas as pd

from pipeline import cache, pulls
from pipeline.common import fiscal_year

SERIES_START_FY = pulls.SERIES_START_FY
CITATION_DAYS = 210
PANDEMIC_FYS = (2020, 2021)   # OSHA's enforcement summaries mark FY2020 and FY2021


def as_of() -> pd.Timestamp:
    """The date the convenience-store inspections were pulled."""
    return pd.Timestamp(cache.entry(pulls.CSTORE_NAME)["retrieved"])


def last_full_fy() -> int:
    """The latest fiscal year that had ended when the data was pulled. Provisional."""
    return int(fiscal_year(pd.Series([as_of().strftime("%Y-%m-%d")])).iloc[0]) - 1


def provisional_fy() -> int:
    return last_full_fy()


def citation_cutoff() -> pd.Timestamp:
    """Inspections opened on or after this date are too recent for stage 6."""
    return as_of() - pd.Timedelta(days=CITATION_DAYS)
