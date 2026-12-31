"""Shared loading for stages 4 to 6: the inspections, with the columns the
later stages group by, and the denominators matched to fiscal years."""
from __future__ import annotations

import pandas as pd

from pipeline import bls, pulls, series
from pipeline.jurisdiction import FEDERAL, STATE_PLAN, private_sector_program

PRIVATE_OWNER = "A"   # metadata: owner_type A = Private
PROGRAMS = (FEDERAL, STATE_PLAN)
# One State Plan, one year: Puerto Rico ran far more convenience-store inspections in
# FY2019 than in any other year. The charts that this moves say so; the numbers on the
# note are counted from the data each time (`one_state_in_one_year`).
PUERTO_RICO = "PR"
PUERTO_RICO_PROGRAM_FY = 2019


def one_state_in_one_year(frame: pd.DataFrame, program_column: str, state: str = PUERTO_RICO,
                          fy: int = PUERTO_RICO_PROGRAM_FY) -> dict:
    """How much of a program's year one state supplies. `frame` has one row per
    inspection, with site_state, fiscal_year and the program column."""
    in_state = frame[frame["site_state"] == state]
    program = in_state[program_column].mode().iloc[0]
    year = frame[(frame[program_column] == program) & (frame["fiscal_year"] == fy)]
    return {
        "state": state, "fiscal_year": fy, "program": program,
        "inspections_in_the_state_that_year": int((year["site_state"] == state).sum()),
        "program_inspections_that_year": len(year),
        "inspections_in_the_state_all_years": len(in_state),
        "years_in_the_series": int(frame["fiscal_year"].nunique()),
    }


def inspections(refresh: bool = False) -> pd.DataFrame:
    """Convenience-store inspections that took place, FY2004 to the last full
    fiscal year. One row per inspection; activity_nr is unique."""
    kept, _, _ = pulls.load_cstore(refresh)
    if kept["activity_nr"].duplicated().any():
        raise ValueError("activity_nr is not unique on the inspection side")
    frame = kept[kept["fiscal_year"] <= series.last_full_fy()].copy()
    frame["fiscal_year"] = frame["fiscal_year"].astype(int)
    frame["opened"] = pd.to_datetime(frame["open_date"].str[:10])
    frame["state_program"] = frame["site_state"].map(private_sector_program)
    frame["private_employer"] = frame["owner_type"] == PRIVATE_OWNER
    return frame


def denominators(refresh: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Private establishments by state and fiscal year, and the table of files.

    A fiscal year is matched to the calendar year of the same number: FY2020
    (October 2019 to September 2020) uses the 2020 annual average. Nine of its
    twelve months fall in that calendar year.
    """
    years = range(series.SERIES_START_FY, series.last_full_fy() + 1)
    den, files = bls.load(years, refresh)
    den = den.rename(columns={"year": "fiscal_year"})
    den["state_program"] = den["state"].map(private_sector_program)
    return den, files
