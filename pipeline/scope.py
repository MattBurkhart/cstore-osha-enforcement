"""Scope: which industry codes count as a convenience store.

Source for the codes and titles: U.S. Census Bureau NAICS search,
https://www.census.gov/naics/ (read 2026-11-21). The 2022 definitions of
445131 and 457110 list their 2012 and 2017 predecessors as 445120 and 447110,
and 445120 "is not a valid 2022 NAICS code".

The rule is by code, not by code-and-year. Stage 1 tests the table against the
data year by year and found that OSHA's inspection table never uses the 2022
codes: the 2017-edition codes run on through 2026. A rule that switched codes
in 2022 would have silently dropped every inspection since. Both editions stay
in the table so that the filter keeps working if OSHA changes over.
"""
from __future__ import annotations

import pandas as pd

# code -> (title, edition label, first NAICS edition, last NAICS edition)
CODE_TABLE: dict[str, tuple[str, str, int, int]] = {
    "445120": ("Convenience Stores", "through 2017", 1997, 2017),
    "447110": ("Gasoline Stations with Convenience Stores", "through 2017", 1997, 2017),
    "445131": ("Convenience Retailers", "2022", 2022, 2022),
    "457110": ("Gasoline Stations with Convenience Stores", "2022", 2022, 2022),
}

# The old analysis filtered on this code. It is supermarkets, not convenience stores.
OLD_FILTER_CODE = "445110"
OLD_FILTER_TITLE = "Supermarkets and Other Grocery (except Convenience) Stores"

# The value OSHA stores when no NAICS code was recorded.
NO_NAICS = "000000"


def normalise_code(value) -> str:
    """'445120', 445120 and 445120.0 (as in the old CSV) all become '445120'."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def in_scope(naics_code) -> bool:
    return normalise_code(naics_code) in CODE_TABLE


def filter_scope(frame: pd.DataFrame, column: str = "naics_code") -> pd.DataFrame:
    """Keep only convenience-store rows."""
    return frame[frame[column].map(in_scope)].copy()
