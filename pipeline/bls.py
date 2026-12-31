"""BLS establishment counts: the denominator for stages 4 and 5.

Source: the Quarterly Census of Employment and Wages (QCEW)
annual-average files, one per year and industry code, at
https://data.bls.gov/cew/data/api/<year>/a/industry/<code>.csv. No key.

What the files hold, as found on 2026-11-21 (grade: Sourced from the files):
- Files exist for 2014 to 2025 only. Earlier years and 2026 answer HTTP 404.
- BLS changes code edition between 2021 and 2022: 445120 and 447110 have files
  through 2021, 445131 and 457110 from 2022. OSHA's table never changes. The
  join therefore needs both code sets, and `load` takes whichever pair has a
  file for the year. Every request, found or not, is cached, so the table of
  which file exists comes from the cache and not from this comment.

What is kept. Each file has about 3,500 rows, mostly counties. Only the
national and state rows are kept (aggregation levels 18 and 58), with the seven
columns below. The manifest records the row count and sha256 of the whole
response as well as of the kept rows.

The count used is `annual_avg_estabs` for private ownership (own_code 5): the
average of the four quarterly establishment counts in a calendar year.
"""
from __future__ import annotations

import csv
import hashlib
import io
import time

import pandas as pd
import requests

from pipeline import cache

URL = "https://data.bls.gov/cew/data/api/{year}/a/industry/{code}.csv"
# Asked for by BLS of automated clients: a name. No personal details are sent.
HEADERS = {"User-Agent": "cstore-osha-enforcement/1.0 (research script)"}

CODES_2017 = ("445120", "447110")   # through the 2017 edition
CODES_2022 = ("445131", "457110")   # from the 2022 edition
ALL_CODES = CODES_2017 + CODES_2022
NATIONAL, STATE = "18", "58"        # agglvl_code: NAICS 6-digit by ownership
PRIVATE = "5"                       # own_code
COLUMNS = ("area_fips", "own_code", "industry_code", "agglvl_code", "year",
           "disclosure_code", "annual_avg_estabs")

# State FIPS codes as QCEW writes them, to postal abbreviations.
STATE_FIPS = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT",
    "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL",
    "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD",
    "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE",
    "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND",
    "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD",
    "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV",
    "55": "WI", "56": "WY", "72": "PR", "78": "VI",
}
QCEW_AREAS = frozenset(STATE_FIPS.values())   # 50 states, DC, Puerto Rico, Virgin Islands


def name(year: int, code: str) -> str:
    return f"stage4_qcew/{year}_{code}"


def fetch(year: int, code: str):
    """One file. A 404 is a finding, not a failure: it is cached as zero rows."""
    url = URL.format(year=year, code=code)
    time.sleep(0.4)
    resp = requests.get(url, headers=HEADERS, timeout=120)
    if resp.status_code == 404:
        return [], [url], {"http_status": 404}
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code} for {url}")
    source = list(csv.DictReader(io.StringIO(resp.text)))
    kept = [{c: row[c] for c in COLUMNS} for row in source
            if row["agglvl_code"] in (NATIONAL, STATE)]
    if not kept:
        raise RuntimeError(f"no national or state rows in {url}")
    return kept, [url], {
        "http_status": 200,
        "source_rows": len(source),
        "source_sha256": hashlib.sha256(resp.content).hexdigest(),
        "kept": "rows with agglvl_code 18 (national) or 58 (state); seven columns",
    }


def load(years, refresh: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Private establishments by state and calendar year.

    Returns (denominators, files). `denominators` has one row per state and
    year that has a count: state, year, establishments, codes. `files` has one
    row per year and code requested: found or not, and how many rows were kept.
    """
    files, parts = [], []
    for year in years:
        found = {}
        for code in ALL_CODES:
            rows = cache.cached(name(year, code), lambda y=year, c=code: fetch(y, c), refresh)
            status = cache.entry(name(year, code))["http_status"]
            files.append({"year": year, "industry_code": code, "http_status": status,
                          "file_found": status == 200, "rows_kept": len(rows)})
            if rows:
                found[code] = pd.DataFrame(rows)
        for pair in (CODES_2017, CODES_2022):
            if all(code in found for code in pair):
                parts.append(_one_year(year, pair, found))
        if sum(all(code in found for code in pair) for pair in (CODES_2017, CODES_2022)) > 1:
            raise ValueError(f"{year}: both code editions have files; the join would double count")
    files = pd.DataFrame(files)
    if not parts:
        return pd.DataFrame(columns=["state", "year", "establishments", "codes"]), files
    return pd.concat(parts, ignore_index=True), files


def _one_year(year: int, pair: tuple, found: dict) -> pd.DataFrame:
    frame = pd.concat([found[code] for code in pair], ignore_index=True)
    if not (frame["year"].astype(int) == year).all():
        raise ValueError(f"{year}: a row for another year came back")
    frame = frame[frame["own_code"] == PRIVATE].assign(
        establishments=lambda f: f["annual_avg_estabs"].astype(int))
    states = frame[frame["agglvl_code"] == STATE].copy()
    states["state"] = states["area_fips"].str[:2].map(STATE_FIPS)
    if states["state"].isna().any():
        raise ValueError(f"{year}: an area code that is not a state: "
                         f"{sorted(states.loc[states['state'].isna(), 'area_fips'].unique())}")
    out = states.groupby("state", as_index=False)["establishments"].sum()
    out["year"] = year
    out["codes"] = "+".join(pair)
    out["codes_reported"] = states.groupby("state")["industry_code"].nunique().reindex(out["state"]).values
    national = int(frame.loc[frame["agglvl_code"] == NATIONAL, "establishments"].sum())
    out["national_row"] = national
    return out[["state", "year", "establishments", "codes", "codes_reported", "national_row"]]
