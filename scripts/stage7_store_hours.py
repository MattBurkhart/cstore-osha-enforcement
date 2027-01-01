"""Stage 7, store hours: how long the first citation takes, and the counts beside it.

An inspection's wait is the number of days from its opening to the issue date of
its first citation that was not deleted. Only an inspection with a citation has
one. Every such inspection in the series is used, recent ones included, as in the
table of the delay before a first citation (scripts/stage6_findings.py): the
210-day rule there decides which inspections enter a share, and a wait is not a
share. A recent inspection that will be cited later is not here yet, so the last
period can still change, and its row says that it holds the provisional year.

Ten tables:
1. The median wait by program and four-year period. A median keeps its half day.
2. First citations in the 18 days up to day 184, about six months, and in the 18
   days before those.
3. Inspections by weekday of opening. Every inspection, cited or not.
4. Store-years for one inspection: establishments summed over the years, divided
   by inspections of private employers. The counts are stage 4's, with the state's
   program as stage 4 gives it; states under the threshold are left out of the
   rows by state and are in the rows by program.
5. Twelve cuts of the change in the median wait between the first period and the
   period before the last.
6. The same change counted in the fourteen ways of scripts/stage6_sensitivity.py,
   for both of its comparisons. The list is read from that script, not repeated.
7. A summary of those fourteen ways, and how many different sets of inspections they
   make. They are not fourteen separate tests: a way that leaves out, or adds, only
   inspections without a citation compares the same waits as the first way.
8. The last period with and without the inspections that the 210-day rule keeps out of
   every share.
9. All inspections by program and period, cited or not, with those first cited within 30
   days of the opening and those first cited after day 60. The very recent inspections
   are in, as they are in the medians, so the last period's shares can still change.
10. The range of each program's first cut, drawn by inspection and drawn by office.

The twelve cuts follow one rule. For each program: every cited inspection; private
employers only; the years without FY2020 and FY2021; and each recorded type of
inspection and each state with 20 or more cited inspections in both periods. A
program whose cited inspections in the two periods are all at private employers
has no row for private employers, because it would repeat the first row.

The range on a change (grade: Derived). A percentile bootstrap: each period's waits
are resampled 10,000 times, the difference of the two medians is taken each time,
and the range runs from percentile 2.5 to percentile 97.5. The random numbers start
afresh from one seed for each row, the waits are in ascending order and the first
period is drawn first, so a rebuild gives the same range. The inspections are a
complete count, not a sample: the range shows how far a median of so few could move.

Drawing inspections one by one assumes that they are independent. The tenth table drops
that assumption within an office: whole offices (reporting_id) are resampled, in order of
their number and from the same seed, and an office that is drawn brings all its cited
inspections of both periods, because many offices have some in each.

A rise holds if its range lies wholly above zero, judged before rounding. With
fewer than 20 inspections in either period the counts are shown and no change is.

It changes nothing in the earlier stages. Reads the cache only.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stage4_rates as stage4  # noqa: E402
import stage6_findings as stage6  # noqa: E402
import stage6_sensitivity as sensitivity  # noqa: E402
from pipeline import analysis, dol_api, name_groups, pulls, series, stats  # noqa: E402
from pipeline.reconcile import TYPE_NAME  # noqa: E402

DERIVED = dol_api.ROOT / "data" / "derived"
RESAMPLES = 10_000
SEED = 7
RANGE_PERCENTILES = (2.5, 97.5)
SIX_MONTHS_WINDOW = (167, 184)   # days after opening, both ends included
EARLY_DAYS, LATE_DAYS = 30, 60   # early: on this day or before it; late: after this day
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
EVERY, PRIVATE, NO_PANDEMIC = "Every cited inspection", "Private employers", "Without FY2020 and FY2021"
BY_TYPE, BY_STATE = "type of inspection", "state"


# --- The waits ----------------------------------------------------------------------------

def add_wait(records: pd.DataFrame, citations: pd.DataFrame) -> pd.DataFrame:
    """The records that have a citation, each with `days`, its wait. `citations` holds
    no deleted citation (pipeline/pulls.py)."""
    if (citations["delete_flag"] == "X").any():
        raise ValueError("a deleted citation reached stage 7")
    issued = pd.to_datetime(citations["issuance_date"].str[:10])
    first = issued.groupby(citations["activity_nr"]).min()
    out = records.assign(first_issued=records["activity_nr"].map(first))
    out = out[out["first_issued"].notna()].copy()
    out["days"] = (out["first_issued"] - out["opened"]).dt.days
    if (out["days"] < 0).any():
        raise ValueError("a first citation was issued before its inspection was opened")
    return out


def load_waits() -> pd.DataFrame:
    """One row per cited inspection of the series, with its wait, period and recorded type."""
    _, _, every = pulls.load_cstore()
    citations, _ = pulls.load_violations(every["activity_nr"])
    waits = add_wait(analysis.inspections(), citations)
    waits = waits.merge(pulls.load_cstore_types(), on="activity_nr", how="left", validate="one_to_one")
    if waits["insp_type"].isna().any():
        raise ValueError("a cited inspection has no recorded type")
    waits["period"] = waits["fiscal_year"].map(stage6.period_of)
    return waits.reset_index(drop=True)


def load_waits_for_the_fourteen_ways() -> pd.DataFrame:
    """The same waits with the columns the fourteen ways choose by. It starts from every
    record, because one way counts the records marked No Inspection."""
    _, _, every = pulls.load_cstore()
    citations, _ = pulls.load_violations(every["activity_nr"])
    frame = every[every["fiscal_year"] <= series.last_full_fy()].copy()
    frame["fiscal_year"] = frame["fiscal_year"].astype(int)
    frame["opened"] = pd.to_datetime(frame["open_date"].str[:10])
    frame["took_place"] = frame["insp_scope"] != pulls.NO_INSPECTION
    frame["name_group"] = name_groups.group_of(frame["activity_nr"])
    return add_wait(frame, citations).reset_index(drop=True)


# --- The change in the median, and its range ------------------------------------------------

def resampled_medians(rng: np.random.Generator, waits: np.ndarray) -> np.ndarray:
    drawn = rng.integers(0, len(waits), size=(RESAMPLES, len(waits)))
    return np.median(waits[drawn], axis=1)


def change_range(first, recent) -> tuple[float, float]:
    """The 95% range of the difference of the two medians, recent less first, unrounded."""
    rng = np.random.default_rng(SEED)
    before = resampled_medians(rng, np.sort(np.asarray(first)))
    after = resampled_medians(rng, np.sort(np.asarray(recent)))
    low, high = np.percentile(after - before, RANGE_PERCENTILES)
    return float(low), float(high)


def change_columns(first, recent) -> dict:
    """The counts; and, where both reach the threshold, the medians, the change and its range."""
    row = {"inspections_first": len(first), "inspections_recent": len(recent),
           "change_drawn": stats.drawable(len(first)) and stats.drawable(len(recent))}
    if row["change_drawn"]:
        low, high = change_range(first, recent)
        row.update({"median_first_days": float(np.median(first)), "median_recent_days": float(np.median(recent)),
                    "change_days": float(np.median(recent) - np.median(first)),
                    "range_low_days": round(low, 1), "range_high_days": round(high, 1),
                    "rise_holds": low > 0})
    else:
        row["rise_holds"] = False
    return row


CHANGE_COLUMNS = ["inspections_first", "inspections_recent", "change_drawn", "median_first_days",
                  "median_recent_days", "change_days", "range_low_days", "range_high_days", "rise_holds"]


# --- The ten tables -------------------------------------------------------------------------

def wait_by_period(waits: pd.DataFrame) -> pd.DataFrame:
    table = waits.groupby(["program", "period"]).agg(
        cited_inspections=("days", "size"), median_wait_days=("days", "median")).reset_index()
    table["includes_provisional_year"] = table["period"].str.endswith(f"FY{series.provisional_fy()}")
    return table


def near_six_months(waits: pd.DataFrame) -> pd.DataFrame:
    start, end = SIX_MONTHS_WINDOW
    length = end - start + 1
    before = (start - length, start - 1)
    rows = []
    for program in analysis.PROGRAMS:
        days = waits.loc[waits["program"] == program, "days"]
        rows.append({"program": program, "cited_inspections": len(days),
                     f"first_citations_in_days_{before[0]}_to_{before[1]}": int(days.between(*before).sum()),
                     f"first_citations_in_days_{start}_to_{end}": int(days.between(start, end).sum())})
    return pd.DataFrame(rows)


def by_weekday(inspections: pd.DataFrame) -> pd.DataFrame:
    """Every program and every weekday, a day with no inspection written as zero."""
    names = inspections["opened"].dt.weekday.map(dict(enumerate(WEEKDAYS)))
    counts = inspections.groupby([inspections["program"], names.rename("weekday")]).size()
    index = pd.MultiIndex.from_product([analysis.PROGRAMS, WEEKDAYS], names=["program", "weekday"])
    table = counts.reindex(index, fill_value=0).rename("inspections").reset_index()
    if table["inspections"].sum() != len(inspections):
        raise ValueError("the weekdays do not add up to the inspections")
    return table


def whole(numerator, denominator) -> int:
    """The quotient of two counts to the nearest whole number, a half rounded up."""
    return int((2 * int(numerator) + int(denominator)) // (2 * int(denominator)))


def store_years() -> pd.DataFrame:
    """Establishments summed over the years for each inspection of a private employer."""
    inspections = analysis.inspections()
    den, files = analysis.denominators()
    grid, _ = stage4.state_year_grid(inspections, den, files)
    states = stage4.pooled_rates(grid, inspections)
    programs = stage4.group_rates(states)
    years = f"FY{states['first_fiscal_year'].min()}-FY{states['last_fiscal_year'].max()}"
    rows = [("program", r.program, "", r.inspections, r.establishment_years) for r in programs.itertuples()]
    rows += [("state", r.program, r.state, r.inspections, r.establishment_years)
             for r in states.sort_values(["program", "state"]).itertuples() if stats.drawable(r.inspections)]
    table = pd.DataFrame(rows, columns=["level", "program", "state", "inspections", "establishment_years"])
    table.insert(3, "years", years)
    table["store_years_per_inspection"] = [
        whole(e, n) for e, n in zip(table["establishment_years"], table["inspections"])]
    return table


def compared_periods() -> tuple[str, str]:
    """The first period, and the period before the last: the finding's comparison."""
    last = sensitivity.block_of(series.last_full_fy(), stage6.PERIOD_YEARS)
    return (sensitivity.block_of(series.SERIES_START_FY, stage6.PERIOD_YEARS),
            sensitivity.block_of(int(last[2:6]) - 1, stage6.PERIOD_YEARS))


def cuts(waits: pd.DataFrame) -> list[tuple[str, str, str, str, pd.DataFrame]]:
    """(program, cut, kind, recorded value, the waits it keeps), by the rule at the top."""
    first, recent = compared_periods()
    both = waits[waits["period"].isin((first, recent))]
    out = []
    for program in analysis.PROGRAMS:
        part = both[both["program"] == program]
        out.append((program, EVERY, "all", "", part))
        private = part[part["private_employer"]]
        if len(private) < len(part):
            out.append((program, PRIVATE, "employer", analysis.PRIVATE_OWNER, private))
        out.append((program, NO_PANDEMIC, "years", "", part[~part["fiscal_year"].isin(series.PANDEMIC_FYS)]))
        for kind, column in ((BY_TYPE, "insp_type"), (BY_STATE, "site_state")):
            counts = part.groupby([column, "period"]).size().unstack(fill_value=0)
            for value in sorted(counts.index[(counts >= stats.MIN_CELL).all(axis=1)]):
                label = TYPE_NAME[value] if kind == BY_TYPE else value
                out.append((program, label, kind, value, part[part[column] == value]))
    return out


def wait_cuts(waits: pd.DataFrame) -> pd.DataFrame:
    first, recent = compared_periods()
    rows = []
    for program, cut, kind, value, kept in cuts(waits):
        rows.append({"program": program, "cut": cut, "kind": kind, "recorded_as": value,
                     "first_period": first, "recent_period": recent,
                     **change_columns(kept.loc[kept["period"] == first, "days"].to_numpy(),
                                      kept.loc[kept["period"] == recent, "days"].to_numpy())})
    return pd.DataFrame(rows, columns=["program", "cut", "kind", "recorded_as", "first_period", "recent_period",
                                       *CHANGE_COLUMNS])


def fourteen_ways(frame: pd.DataFrame):
    """The list of `stage6_sensitivity.checks`, for both programs and both comparisons. Each
    item is what names the row, the waits of its first block and those of its recent one."""
    for check, label, length, records in sensitivity.checks(frame):
        first = sensitivity.block_of(series.SERIES_START_FY, length)
        last = sensitivity.block_of(series.last_full_fy(), length)
        before = sensitivity.block_of(int(last[2:6]) - 1, length)
        blocks = records["fiscal_year"].map({fy: sensitivity.block_of(fy, length)
                                             for fy in records["fiscal_year"].unique()})
        for program in analysis.PROGRAMS:
            part = {block: records[(records["program"] == program) & (blocks == block)]
                    for block in (first, before, last)}
            for comparison, recent in ((sensitivity.BEFORE_LAST, before), (sensitivity.LAST, last)):
                yield ({"check": check, "check_label": label, "block_years": length, "program": program,
                        "comparison": comparison, "first_block": first, "recent_block": recent},
                       part[first], part[recent])


def wait_fourteen_ways(frame: pd.DataFrame) -> pd.DataFrame:
    rows = [{**named, **change_columns(first["days"].to_numpy(), recent["days"].to_numpy())}
            for named, first, recent in fourteen_ways(frame)]
    return pd.DataFrame(rows, columns=["check", "check_label", "block_years", "program", "comparison",
                                       "first_block", "recent_block", *CHANGE_COLUMNS])


def fourteen_ways_summary(frame: pd.DataFrame, ways: pd.DataFrame) -> pd.DataFrame:
    """How many ways show a change, in how many the rise holds, and how many different sets of
    inspections the ways compare. Two ways make the same set if the inspections in the first
    block are the same ones, by number, and so are those in the recent block."""
    sets = {(named["program"], named["comparison"], named["check"]):
            (frozenset(first["activity_nr"]), frozenset(recent["activity_nr"]))
            for named, first, recent in fourteen_ways(frame)}
    rows = []
    for (program, comparison), part in ways.groupby(["program", "comparison"], sort=False):
        made = {check: sets[program, comparison, check] for check in part["check"]}
        drawn = part[part["change_drawn"]]
        rows.append({
            "program": program, "comparison": comparison, "ways_run": len(part),
            "ways_with_a_change": len(drawn), "ways_where_the_rise_holds": int(part["rise_holds"].sum()),
            "ways_with_too_few_inspections": " ".join(part.loc[~part["change_drawn"], "check"]),
            "different_sets_of_inspections": len(set(made.values())),
            "different_sets_with_a_change": len({made[check] for check in drawn["check"]}),
            "ways_on_the_same_inspections_as_the_first": " ".join(
                check for check in made if check != sensitivity.PUBLISHED and made[check] == made[sensitivity.PUBLISHED]),
        })
    return pd.DataFrame(rows)


def wait_last_period(waits: pd.DataFrame) -> pd.DataFrame:
    """The last period as the table by period has it, and without the inspections opened so
    near the pull that stage 6 leaves them out of every share."""
    period, cutoff = stage6.period_of(series.last_full_fy()), series.citation_cutoff()
    rows = []
    for program in analysis.PROGRAMS:
        part = waits[(waits["program"] == program) & (waits["period"] == period)]
        older = part[part["opened"] < cutoff]
        rows.append({"program": program, "period": period, "cited_inspections": len(part),
                     "median_wait_days": float(part["days"].median()),
                     "too_recent_from": cutoff.strftime("%Y-%m-%d"), "too_recent": len(part) - len(older),
                     "cited_inspections_without_them": len(older),
                     "median_wait_days_without_them": float(older["days"].median())})
    return pd.DataFrame(rows)


def wait_by_length(inspections: pd.DataFrame, waits: pd.DataFrame) -> pd.DataFrame:
    """Every inspection of each program and period, and how many were first cited early and
    late. The shares are of all the inspections, cited or not."""
    keys = ["program", "period"]
    every = inspections.assign(period=inspections["fiscal_year"].map(stage6.period_of))
    table = every.groupby(keys).size().rename("inspections").to_frame()
    for name, chosen in ((f"first_cited_within_{EARLY_DAYS}_days", waits["days"] <= EARLY_DAYS),
                         (f"first_cited_after_day_{LATE_DAYS}", waits["days"] > LATE_DAYS)):
        table[name] = waits[chosen].groupby(keys).size().reindex(table.index, fill_value=0)
        table[f"{name}_pct"] = (100 * table[name] / table["inspections"]).round(1)
    table = table.reset_index()
    table["includes_provisional_year"] = table["period"].str.endswith(f"FY{series.provisional_fy()}")
    return table


def change_range_by_office(part: pd.DataFrame, first: str, recent: str) -> tuple[float, float]:
    """The 95% range of the same difference, with whole offices drawn in place of inspections."""
    offices = [(office.loc[office["period"] == first, "days"].to_numpy(),
                office.loc[office["period"] == recent, "days"].to_numpy())
               for _, office in part.groupby("reporting_id")]
    drawn = np.random.default_rng(SEED).integers(0, len(offices), size=(RESAMPLES, len(offices)))
    changes = [np.median(np.concatenate([offices[n][1] for n in row]))
               - np.median(np.concatenate([offices[n][0] for n in row])) for row in drawn]
    low, high = np.percentile(changes, RANGE_PERCENTILES)
    return float(low), float(high)


def wait_range_by_office(waits: pd.DataFrame, cut_table: pd.DataFrame) -> pd.DataFrame:
    """Each program's change for every cited inspection, as the table of cuts has it, and its
    range drawn by office."""
    rows = []
    for r in cut_table[cut_table["cut"] == EVERY].itertuples():
        part = waits[(waits["program"] == r.program) & waits["period"].isin((r.first_period, r.recent_period))]
        low, high = change_range_by_office(part, r.first_period, r.recent_period)
        rows.append({"program": r.program, "first_period": r.first_period, "recent_period": r.recent_period,
                     "change_days": r.change_days, "range_low_days": r.range_low_days,
                     "range_high_days": r.range_high_days, "offices": part["reporting_id"].nunique(),
                     "range_by_office_low_days": round(low, 1), "range_by_office_high_days": round(high, 1)})
    return pd.DataFrame(rows)


def check_the_same_waits(periods: pd.DataFrame, cut_table: pd.DataFrame, ways: pd.DataFrame) -> None:
    """The first way counted is the table by period, and so is the first cut."""
    by_period = periods.set_index(["program", "period"])[["cited_inspections", "median_wait_days"]]

    def same(row, first, recent):
        a, b = by_period.loc[(row["program"], row[first])], by_period.loc[(row["program"], row[recent])]
        return ((row["inspections_first"], row["median_first_days"]) == tuple(a)
                and (row["inspections_recent"], row["median_recent_days"]) == tuple(b))
    published = ways[ways["check"] == sensitivity.PUBLISHED]
    everything = cut_table[cut_table["cut"] == EVERY]
    if not (all(same(row, "first_block", "recent_block") for _, row in published.iterrows())
            and all(same(row, "first_period", "recent_period") for _, row in everything.iterrows())):
        raise ValueError("the first way of counting is not the table of waits by period")


def main() -> None:
    waits = load_waits()
    periods = wait_by_period(waits)
    six_months = near_six_months(waits)
    inspections = analysis.inspections()
    weekdays = by_weekday(inspections)
    stores = store_years()
    cut_table = wait_cuts(waits)
    frame = load_waits_for_the_fourteen_ways()
    ways = wait_fourteen_ways(frame)
    check_the_same_waits(periods, cut_table, ways)
    summary = fourteen_ways_summary(frame, ways)
    last = wait_last_period(waits)
    lengths = wait_by_length(inspections, waits)
    by_office = wait_range_by_office(waits, cut_table)

    DERIVED.mkdir(parents=True, exist_ok=True)
    periods.to_csv(DERIVED / "stage7_wait_by_period.csv", index=False)
    six_months.to_csv(DERIVED / "stage7_wait_near_six_months.csv", index=False)
    weekdays.to_csv(DERIVED / "stage7_weekday.csv", index=False)
    stores.to_csv(DERIVED / "stage7_store_years.csv", index=False)
    cut_table.to_csv(DERIVED / "stage7_wait_cuts.csv", index=False)
    ways.to_csv(DERIVED / "stage7_wait_fourteen_ways.csv", index=False)
    summary.to_csv(DERIVED / "stage7_wait_fourteen_ways_summary.csv", index=False)
    last.to_csv(DERIVED / "stage7_wait_last_period.csv", index=False)
    lengths.to_csv(DERIVED / "stage7_wait_by_length.csv", index=False)
    by_office.to_csv(DERIVED / "stage7_wait_range_by_office.csv", index=False)

    print(f"stage 7: {len(waits):,} cited inspections have a wait; the first way of counting equals the "
          "table by period (nothing in the earlier stages is changed by it)")
    for table in (periods, six_months, weekdays, stores, cut_table, ways, summary, last, lengths,
                  by_office):
        print(table.to_string(index=False))


if __name__ == "__main__":
    main()
