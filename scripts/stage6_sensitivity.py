"""Stage 6, sensitivity: does the fall in the share with a citation survive
other reasonable ways of counting?

The headline compares the share of inspections with at least one citation in
a recent block of years with the share in the first block. This script repeats
that comparison fourteen ways, each changing one thing, for each program, and
writes every result whichever way it comes out.

The list of checks, the two comparisons and the reading rule were written
down and committed before any check was run:

0   as published (four-year blocks from FY2004)
1   without FY2020 and FY2021
2   without Puerto Rico
3   counting records marked No Inspection as inspections
4   blocks of two, three, five and six fiscal years
5   each industry code alone
6   without names that look like truck stops and travel centers; dollar stores
    and pharmacies; warehouses, distribution centers and corporate offices; and
    without all three (read from a table of inspection numbers and groups; no
    name is read here, pipeline/name_groups.py)

Comparisons: the block before the last against the first block, and the last
block against the first. The interval on each difference is Newcombe's
(pipeline/stats.py). A block under the threshold shows its count and no
difference. A fall "holds" under a check if its interval lies wholly below
zero. No adjustment is made for the number of comparisons: they test one
published result.

The same fourteen checks, by the same rule, are then run on the second measure:
the share of inspections with at least one serious, willful or repeat citation.
That run was added after the first table had been read and after the second
measure's own published figures were known. The list and the rule are the ones
fixed beforehand; nothing was added to or taken from them for it.

It changes nothing in stage 6, and it stops if either "as published" row does
not equal the stage 6 table for its measure. Reads the cache only.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stage6_findings as stage6  # noqa: E402
from pipeline import analysis, cache, dol_api, name_groups, pulls, series, stats  # noqa: E402
from pipeline.common import fiscal_year  # noqa: E402
from pipeline.scope import CODE_TABLE  # noqa: E402

DERIVED = dol_api.ROOT / "data" / "derived"
PUBLISHED = "0"
PUERTO_RICO = "PR"
BEFORE_LAST, LAST = "block before the last", "last block"
# The flag each measure counts, and the name of its count in the tables.
CITED, GRAVER = "cited", "graver_cited"
COUNT_NAME = {CITED: "with_a_citation", GRAVER: stage6.GRAVER_COUNT}


def base_rows() -> pd.DataFrame:
    """Every convenience-store record stage 6 could use: opened before the cut-off,
    in a fiscal year up to the last full one. Inspections and No Inspection records,
    each with its cited flag, its flag for a serious, willful or repeat citation, and the
    group its name falls in, if any."""
    _, _, every = pulls.load_cstore()
    citations, _ = pulls.load_violations(every["activity_nr"])
    frame = every[every["fiscal_year"] <= series.last_full_fy()].copy()
    frame["fiscal_year"] = frame["fiscal_year"].astype(int)
    frame["opened"] = pd.to_datetime(frame["open_date"].str[:10])
    frame = frame[frame["opened"] < series.citation_cutoff()]
    frame[CITED] = frame["activity_nr"].isin(set(citations["activity_nr"]))
    graver = citations.loc[citations["viol_type"].isin(stage6.GRAVER_TYPES), "activity_nr"]
    frame[GRAVER] = frame["activity_nr"].isin(set(graver))
    frame["took_place"] = frame["insp_scope"] != pulls.NO_INSPECTION
    frame["name_group"] = name_groups.group_of(frame["activity_nr"])
    return frame.reset_index(drop=True)


def checks(frame: pd.DataFrame) -> list[tuple[str, str, int, pd.DataFrame]]:
    """(id, label, block length in years, the records the check counts)."""
    took = frame[frame["took_place"]]
    out = [
        (PUBLISHED, "As published", stage6.PERIOD_YEARS, took),
        ("1", "Without FY2020 and FY2021", stage6.PERIOD_YEARS,
         took[~took["fiscal_year"].isin(series.PANDEMIC_FYS)]),
        ("2", "Without Puerto Rico", stage6.PERIOD_YEARS, took[took["site_state"] != PUERTO_RICO]),
        ("3", "Counting No Inspection records", stage6.PERIOD_YEARS, frame),
    ]
    for letter, length in zip("abcd", (2, 3, 5, 6)):
        out.append((f"4{letter}", f"{length}-year blocks", length, took))
    for letter, code in zip("ab", [c for c in CODE_TABLE if (took["naics_code"] == c).any()]):
        out.append((f"5{letter}", f"Code {code} alone", stage6.PERIOD_YEARS, took[took["naics_code"] == code]))
    for letter, (group, label) in zip("abc", name_groups.LABELS.items()):
        out.append((f"6{letter}", f"Without {label[0].lower()}{label[1:]}", stage6.PERIOD_YEARS,
                    took[took["name_group"] != group]))
    out.append(("6d", "Without all three groups of names", stage6.PERIOD_YEARS, took[took["name_group"] == ""]))
    return out


def block_of(fy: int, length: int) -> str:
    start = series.SERIES_START_FY + length * ((fy - series.SERIES_START_FY) // length)
    return f"FY{start}-FY{min(start + length - 1, series.last_full_fy())}"


def compare(frame: pd.DataFrame, length: int, flag: str = CITED) -> list[dict]:
    """The two comparisons for each program, on the records given. `flag` is the column
    that says whether a record counts towards the share. The columns are named for the
    first measure whichever flag is counted; `run` renames them."""
    first = block_of(series.SERIES_START_FY, length)
    last = block_of(series.last_full_fy(), length)
    before = block_of(int(last[2:6]) - 1, length)
    # One label for each distinct fiscal year, not one call for each record: `block_of`
    # reads the cache manifest to find the last full year.
    label = {fy: block_of(fy, length) for fy in frame["fiscal_year"].unique()}
    blocks = frame.assign(block=frame["fiscal_year"].map(label))
    rows = []
    for program in analysis.PROGRAMS:
        part = blocks[blocks["program"] == program]
        counts = part.groupby("block")[flag].agg(["sum", "size"])

        def cell(block):
            return (int(counts.loc[block, "sum"]), int(counts.loc[block, "size"])) if block in counts.index else (0, 0)

        k0, n0 = cell(first)
        for comparison, recent in ((BEFORE_LAST, before), (LAST, last)):
            k1, n1 = cell(recent)
            row = {"program": program, "comparison": comparison, "first_block": first,
                   "recent_block": recent, "inspections_first": n0, "with_a_citation_first": k0,
                   "inspections_recent": n1, "with_a_citation_recent": k1,
                   "difference_drawn": stats.drawable(n0) and stats.drawable(n1)}
            if row["difference_drawn"]:
                d, low, high = stats.newcombe_difference(k1, n1, k0, n0)
                row.update({"share_first_pct": round(100 * k0 / n0, 1),
                            "share_recent_pct": round(100 * k1 / n1, 1),
                            "difference_points": round(100 * d, 1),
                            "interval_low_points": round(100 * low, 1),
                            "interval_high_points": round(100 * high, 1),
                            "fall_holds": bool(high < 0)})
            else:
                row["fall_holds"] = False
            row["records_counted"] = len(part)
            rows.append(row)
    return rows


COLUMNS = ["check", "check_label", "block_years", "program", "comparison", "first_block", "recent_block",
           "inspections_first", "with_a_citation_first", "share_first_pct", "inspections_recent",
           "with_a_citation_recent", "share_recent_pct", "difference_drawn", "difference_points",
           "interval_low_points", "interval_high_points", "fall_holds", "records_counted"]


def run(frame: pd.DataFrame, flag: str = CITED) -> pd.DataFrame:
    """The fourteen checks on one measure. The checks choose the records in the same
    way for either measure; only the flag counted differs."""
    rows = []
    for check, label, length, records in checks(frame):
        for row in compare(records, length, flag):
            rows.append({"check": check, "check_label": label, "block_years": length, **row})
    table = pd.DataFrame(rows, columns=COLUMNS)
    return table.rename(columns=lambda c: c.replace(COUNT_NAME[CITED], COUNT_NAME[flag]))


def check_published_row(table: pd.DataFrame, published: pd.DataFrame) -> None:
    """Check 0 must be the stage 6 differences against the first period, number for number."""
    mine = table[table["check"] == PUBLISHED].set_index(["program", "recent_block"])
    theirs = published[published["from_period_is"] == "first period"].set_index(["program", "to_period"])
    columns = ["difference_points", "interval_low_points", "interval_high_points"]
    same = (len(mine) == len(theirs)
            and (mine.sort_index()[columns].to_numpy() == theirs.sort_index()[columns].to_numpy()).all()
            and (mine.sort_index()["inspections_recent"].to_numpy()
                 == theirs.sort_index()["inspections_to"].to_numpy()).all())
    if not same:
        raise ValueError("the sensitivity table's published row is not the stage 6 result")


def summarise(table: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (program, comparison), part in table.groupby(["program", "comparison"], sort=False):
        drawn = part[part["difference_drawn"]]
        fails = part[~part["fall_holds"]]
        rows.append({
            "program": program, "comparison": comparison,
            "published_difference_points": part.loc[part["check"] == PUBLISHED, "difference_points"].iloc[0],
            "checks_run": len(part), "checks_with_a_difference": len(drawn),
            "checks_where_the_fall_holds": int(part["fall_holds"].sum()),
            "fall_holds_in_every_check": bool(part["fall_holds"].all()),
            "smallest_fall_points": drawn["difference_points"].max(),
            "largest_fall_points": drawn["difference_points"].min(),
            "checks_where_it_does_not_hold": " ".join(fails["check"]),
        })
    return pd.DataFrame(rows)


def group_counts(frame: pd.DataFrame) -> pd.DataFrame:
    """How many records each group of names picks out, in scope and under the excluded
    neighboring code."""
    _, _, every = pulls.load_cstore()
    every = every[every["fiscal_year"] <= series.last_full_fy()]
    neighbor = pd.DataFrame(cache.verify("stage1_inspections_naics_447"),
                            columns=["activity_nr", "naics_code", "open_date"])
    neighbor = neighbor[neighbor["naics_code"].astype(str) == name_groups.EXCLUDED_NEIGHBOR]
    neighbor = neighbor[fiscal_year(neighbor["open_date"]).between(series.SERIES_START_FY, series.last_full_fy())]
    took = frame[frame["took_place"]]
    groups = name_groups.load()
    of_every, of_neighbor = (name_groups.group_of(part["activity_nr"], groups) for part in (every, neighbor))
    rows = []
    for group, label in name_groups.LABELS.items():
        rows.append({
            "kind": "group", "name_pattern": label,
            "records_in_scope": int((of_every == group).sum()),
            "all_records_in_scope": len(every),
            "inspections_used_by_stage_6": int((took["name_group"] == group).sum()),
            "all_inspections_used_by_stage_6": len(took),
            f"records_under_excluded_code_{name_groups.EXCLUDED_NEIGHBOR}": int((of_neighbor == group).sum()),
            f"all_records_under_{name_groups.EXCLUDED_NEIGHBOR}": len(neighbor),
        })
    return pd.DataFrame(rows)


def no_inspection_share(frame: pd.DataFrame) -> pd.DataFrame:
    """Records marked No Inspection as a share of all records, by program and period."""
    part = frame.assign(period=frame["fiscal_year"].map(stage6.period_of))
    table = part.groupby(["program", "period"]).agg(
        records=("took_place", "size"), no_inspection_records=("took_place", lambda s: int((~s).sum()))
    ).reset_index()
    table["no_inspection_pct"] = (100 * table["no_inspection_records"] / table["records"]).round(1)
    return table


def main() -> None:
    frame = base_rows()
    table = run(frame)
    periods = stage6.by_period(stage6_inspections())
    check_published_row(table, stage6.differences(periods))
    summary = summarise(table)
    graver_table = run(frame, GRAVER)
    _, graver_changes = stage6.graver_by_period(stage6_inspections())
    check_published_row(graver_table, graver_changes)
    graver_summary = summarise(graver_table)
    groups = group_counts(frame)
    shares = no_inspection_share(frame)

    DERIVED.mkdir(parents=True, exist_ok=True)
    table.to_csv(DERIVED / "stage6_sensitivity.csv", index=False)
    summary.to_csv(DERIVED / "stage6_sensitivity_summary.csv", index=False)
    graver_table.to_csv(DERIVED / "stage6_graver_sensitivity.csv", index=False)
    graver_summary.to_csv(DERIVED / "stage6_graver_sensitivity_summary.csv", index=False)
    groups.to_csv(DERIVED / "stage6_sensitivity_name_groups.csv", index=False)
    shares.to_csv(DERIVED / "stage6_no_inspection_share.csv", index=False)

    print("stage 6 sensitivity: the published row equals the stage 6 result "
          "(nothing in stage 6 is changed by it)")
    for flag, shown, counted in ((CITED, table, summary), (GRAVER, graver_table, graver_summary)):
        print(f"--- share {COUNT_NAME[flag].replace('_', ' ')} ---")
        recent = shown[f"{COUNT_NAME[flag]}_recent"]
        shown = shown.assign(result=[
            f"{d:+.1f} ({lo:+.1f} to {hi:+.1f})" if drawn else f"no difference ({k}/{n})"
            for d, lo, hi, drawn, k, n in zip(shown["difference_points"], shown["interval_low_points"],
                                              shown["interval_high_points"], shown["difference_drawn"],
                                              recent, shown["inspections_recent"])])
        print(shown.pivot(index=["check", "check_label"], columns=["program", "comparison"],
                          values="result").to_string())
        print(counted.to_string(index=False))
    print(groups.to_string(index=False))
    print(shares.to_string(index=False))


def stage6_inspections() -> pd.DataFrame:
    """Exactly the inspections stage 6 uses, with its cited flag."""
    inspections = analysis.inspections()
    _, _, every_row = pulls.load_cstore()
    citations, _ = pulls.load_violations(every_row["activity_nr"])
    citations = citations[citations["activity_nr"].isin(set(inspections["activity_nr"]))]
    mature, _, _ = stage6.link(inspections, citations)
    return mature


if __name__ == "__main__":
    main()
