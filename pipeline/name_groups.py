"""Which records have a name that looks like something other than a convenience store.

Three of the stage 6 sensitivity checks leave out a group of records, and a
fourth leaves out all three. This module holds the groups' labels and reads the
table that says which record is in which group. It holds no establishment name
and no pattern for one. A script that is not published read the names, once,
and wrote the table. The table has an inspection's number and its group, and
nothing else. A record that is not in the table is in no group.

Grade: Judgment. The groups come from patterns written by reading names, not
checked by hand.
"""
from __future__ import annotations

import pandas as pd

from pipeline.dol_api import ROOT

TABLE = ROOT / "data" / "derived" / "stage6_name_group_by_record.csv"
LABELS = {
    "truck_stops": "Truck stops and travel centers",
    "dollar_and_pharmacy": "Dollar stores and pharmacies",
    "warehouse_and_office": "Warehouses, distribution centers and corporate offices",
}
EXCLUDED_NEIGHBOR = "447190"   # Other Gasoline Stations: out of scope, same chains appear under it


def load() -> pd.Series:
    """The group of every record that is in one, indexed by activity_nr."""
    table = pd.read_csv(TABLE)
    if table["activity_nr"].duplicated().any():
        raise ValueError("a record is in the table of name groups twice")
    if not table["name_group"].isin(LABELS).all():
        raise ValueError("the table of name groups holds a group that has no label")
    return table.set_index("activity_nr")["name_group"]


def group_of(activity_nr: pd.Series, groups: pd.Series | None = None) -> pd.Series:
    """The group of each record, or '' for none."""
    return activity_nr.map(load() if groups is None else groups).fillna("")
