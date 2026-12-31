"""Stage 6, check by type of inspection: does the fall in the share with a
citation appear within types of inspection, or does it reflect a change in the
mix of types?

A complaint inspection, a planned inspection and a fatality inspection are
opened for different reasons and end in a citation at different rates. If the
mix moved toward types that are cited less often, the overall share would fall
with no change inside any type. This script separates the two.

It changes nothing in stage 6. It uses the same inspections, the same cut-off
for recent inspections, the same pooled periods, the same threshold and the
same interval, and it stops if its counts do not add up to the stage 6 table.

One small pull: the inspection type of each convenience-store inspection (one
request, pipeline/pulls.py). Types are grouped into the five categories OSHA
publishes in its enforcement summaries (pipeline/reconcile.py); the table by
recorded code is written as well.

Method for the split (grade: Derived). Kitagawa's decomposition of a
difference between two rates (Kitagawa EM, Components of a difference between
two rates, Journal of the American Statistical Association 50(272), 1955,
1168-1194, doi 10.1080/01621459.1955.10501299). What was checked, 2026-11-21:
the citation, in Crossref. The paper itself was not read. The formula below is
the standard two-part form of the method, with the average of the two periods
as the weight; the tests check that the two parts add up to the change and
that the split is right on cases worked by hand. For two periods:

    change = sum over types of  (average share of inspections) x (change in citation share)
           + sum over types of  (average citation share) x (change in share of inspections)

The first sum is the part within types; the second is the part from the mix.
The two add up to the change exactly. Where a type has no inspections in one
of the two periods its citation share there is unknown; the other period's is
used, so that type adds nothing to the within-type part.

The split is arithmetic on every cell, including cells under the threshold.
It says where the change sits, not how certain it is; the intervals in the
by-type table do that.

Type is one mix among several. The same split is made a second time by the
recorded scope of the inspection (complete, partial, records only), from the
field already in the stage 2 pull. It carries a caveat that the split by type
does not: an inspection's scope can be set or changed by what the inspector
finds, so scope is partly a result of the inspection and not only a kind of
inspection decided beforehand. The split by scope is reported as a caveat on
the split by type. It does not say which reading is right.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stage6_findings as stage6  # noqa: E402
from pipeline import analysis, dol_api, pulls, series, stats  # noqa: E402
from pipeline.common import save_chart  # noqa: E402
from pipeline.jurisdiction import PROGRAM_LABEL  # noqa: E402
from pipeline.reconcile import CATEGORY_OF_TYPE, TYPE_NAME  # noqa: E402

DERIVED = dol_api.ROOT / "data" / "derived"
CHARTS = dol_api.ROOT / "charts"
# OSHA's five published categories, largest first in this data.
CATEGORIES = ["Complaints", "Programmed", "Referrals", "Fatality/Catastrophe", "Other unprogrammed"]
NOT_RECORDED = "Type not recorded"
ALL_TYPES = "All types"
# The portal's names for the insp_scope codes (metadata, docs/sources.md): A Complete,
# B Partial, C Records. D, NoInspection, never reaches stage 6.
SCOPE_NAME = {"A": "Complete", "B": "Partial", "C": "Records only"}
ALL_SCOPES = "All scopes"
COUNT_BAND = 30   # room under each panel for the counts, in axis units


def typed(mature: pd.DataFrame, types: pd.DataFrame) -> pd.DataFrame:
    """The stage 6 inspections with their type, category and pooled period."""
    frame = mature.merge(types, on="activity_nr", how="left", validate="one_to_one")
    unknown = set(frame["insp_type"].dropna()) - set(CATEGORY_OF_TYPE)
    if unknown:
        raise ValueError(f"inspection type(s) with no category: {sorted(map(str, unknown))}")
    frame["category"] = frame["insp_type"].map(CATEGORY_OF_TYPE).fillna(NOT_RECORDED)
    frame["period"] = frame["fiscal_year"].map(stage6.period_of)
    return frame


def _shares(frame: pd.DataFrame, column: str, values: list[str]) -> pd.DataFrame:
    """Share with a citation for every program, period and value of `column`,
    with empty cells written as zero inspections."""
    periods = sorted(frame["period"].unique())
    index = pd.MultiIndex.from_product([analysis.PROGRAMS, periods, values],
                                       names=["program", "period", column])
    table = stage6.share_rows(frame, ["program", "period", column])
    table = table.set_index(["program", "period", column]).reindex(index)
    table[["inspections", "with_a_citation"]] = table[["inspections", "with_a_citation"]].fillna(0).astype(int)
    for flag in ("share_drawn", "passes_nchs_proportion_standard"):
        table[flag] = table[flag].eq(True)
    table = table.reset_index()
    total = table.groupby(["program", "period"])["inspections"].transform("sum")
    table["share_of_period_inspections_pct"] = (100 * table["inspections"] / total).round(1)
    table["includes_provisional_year"] = table["period"].str.endswith(f"FY{series.provisional_fy()}")
    return table


def by_type(frame: pd.DataFrame) -> pd.DataFrame:
    values = CATEGORIES + ([NOT_RECORDED] if (frame["category"] == NOT_RECORDED).any() else [])
    return _shares(frame, "category", values).rename(columns={"category": "inspection_type"})


def by_code(frame: pd.DataFrame) -> pd.DataFrame:
    codes = sorted(frame["insp_type"].dropna().unique())
    table = _shares(frame[frame["insp_type"].notna()], "insp_type", codes)
    table.insert(3, "recorded_as", table["insp_type"].map(TYPE_NAME))
    table.insert(4, "inspection_type", table["insp_type"].map(CATEGORY_OF_TYPE))
    return table


def by_scope(frame: pd.DataFrame) -> pd.DataFrame:
    unknown = set(frame["insp_scope"]) - set(SCOPE_NAME)
    if unknown:
        raise ValueError(f"inspection scope code(s) with no name: {sorted(map(str, unknown))}")
    scoped = frame.assign(inspection_scope=frame["insp_scope"].map(SCOPE_NAME))
    return _shares(scoped, "inspection_scope", list(SCOPE_NAME.values()))


def complete_share_by_state(frame: pd.DataFrame, top: int = 3) -> pd.DataFrame:
    """Complete inspections as a share of all inspections, by period, for the State
    Plan program as a whole and for its largest states. No share under the threshold."""
    part = frame[frame["program"] == analysis.PROGRAMS[1]]
    largest = list(part["site_state"].value_counts().sort_index().sort_values(
        ascending=False, kind="stable").head(top).index)
    rows = []
    for label, group in [("All State Plans", part)] + [(state, part[part["site_state"] == state])
                                                       for state in largest]:
        for period, cell in group.groupby("period"):
            n, k = len(cell), int((cell["insp_scope"] == "A").sum())
            rows.append({"state": label, "period": period, "inspections": n, "complete": k,
                         "complete_pct": round(100 * k / n, 1) if stats.drawable(n) else float("nan")})
    return pd.DataFrame(rows)


def one_program_year_detail(frame: pd.DataFrame) -> pd.DataFrame:
    """What Puerto Rico's FY2019 inspections were, as recorded."""
    note = analysis.one_state_in_one_year(frame, "program")
    part = frame[(frame["site_state"] == note["state"]) & (frame["fiscal_year"] == note["fiscal_year"])]
    kinds = part["insp_type"].map(TYPE_NAME).value_counts()
    codes = part["naics_code"].value_counts()
    return pd.DataFrame([
        ("state", note["state"]), ("fiscal_year", note["fiscal_year"]),
        ("inspections_used_by_stage_6", len(part)),
        ("most_common_recorded_type", kinds.index[0]),
        ("inspections_of_that_type", int(kinds.iloc[0])),
        ("most_common_industry_code", codes.index[0]),
        ("inspections_under_that_code", int(codes.iloc[0])),
        ("private_employers", int(part["private_employer"].sum())),
        ("with_a_citation", int(part["cited"].sum())),
        ("state_plan_inspections_that_year", note["program_inspections_that_year"]),
        ("inspections_in_the_state_all_years", note["inspections_in_the_state_all_years"]),
    ], columns=["item", "value"])


def check_adds_up(table: pd.DataFrame, periods: pd.DataFrame) -> None:
    """The by-type counts must add up to the stage 6 period table, cell for cell."""
    sums = table.groupby(["program", "period"])[["inspections", "with_a_citation"]].sum()
    stage6_counts = periods.set_index(["program", "period"])[["inspections", "with_a_citation"]]
    if not sums.sort_index().equals(stage6_counts.sort_index().astype(sums.dtypes.to_dict())):
        raise ValueError("the counts by type do not add up to the stage 6 table")


def kitagawa(n_a, k_a, n_b, k_b) -> tuple[pd.Series, pd.Series]:
    """Kitagawa's two parts of the change in a share from period a to period b, in
    points, for each kind. n: inspections of each kind; k: those with a citation.

    Each part is weighted by the average of the two periods. With the start
    period's weights (or the end period's) the two parts leave a remainder, the
    interaction; the averages share it out so the parts add up to the change."""
    mix_a, mix_b = n_a / n_a.sum(), n_b / n_b.sum()
    rate_a, rate_b = (k_a / n_a).where(n_a > 0), (k_b / n_b).where(n_b > 0)
    rate_a, rate_b = rate_a.fillna(rate_b).fillna(0), rate_b.fillna(rate_a).fillna(0)
    within = 100 * (mix_a + mix_b) / 2 * (rate_b - rate_a)
    mix = 100 * (rate_a + rate_b) / 2 * (mix_b - mix_a)
    return within, mix


def decompose(table: pd.DataFrame, column: str = "inspection_type", all_label: str = ALL_TYPES,
              kinds: str = "types") -> pd.DataFrame:
    """Kitagawa's split of the change between an early and a recent period, by the
    kinds in `column` (types of inspection, or scopes)."""
    periods = sorted(table["period"].unique())
    within_name, mix_name = f"within_{kinds}_points", f"mix_of_{kinds}_points"
    rows = []
    for program in analysis.PROGRAMS:
        part = table[table["program"] == program].set_index(["period", column])
        for start in periods[:2]:
            for end in periods[-2:]:
                a, b = part.loc[start], part.loc[end]
                within, mix = kitagawa(a["inspections"], a["with_a_citation"],
                                       b["inspections"], b["with_a_citation"])
                share_a = 100 * a["with_a_citation"].sum() / a["inspections"].sum()
                share_b = 100 * b["with_a_citation"].sum() / b["inspections"].sum()
                if abs((within.sum() + mix.sum()) - (share_b - share_a)) > 1e-9:
                    raise ValueError("the two parts do not add up to the change")
                mix_a = a["inspections"] / a["inspections"].sum()
                rate_b = (b["with_a_citation"] / b["inspections"]).where(b["inspections"] > 0)
                rate_b = rate_b.fillna((a["with_a_citation"] / a["inspections"]).where(a["inspections"] > 0)).fillna(0)
                common = {"program": program, "from_period": start, "to_period": end}
                rows.append({**common, column: all_label,
                             "inspections_from": int(a["inspections"].sum()),
                             "inspections_to": int(b["inspections"].sum()),
                             "share_from_pct": round(share_a, 1), "share_to_pct": round(share_b, 1),
                             "change_points": round(share_b - share_a, 1),
                             within_name: round(within.sum(), 1),
                             mix_name: round(mix.sum(), 1),
                             "share_to_at_from_mix_pct": round(100 * (mix_a * rate_b).sum(), 1)})
                for name in a.index:
                    rows.append({**common, column: name,
                                 "inspections_from": int(a.loc[name, "inspections"]),
                                 "inspections_to": int(b.loc[name, "inspections"]),
                                 "share_from_pct": float("nan"), "share_to_pct": float("nan"),
                                 "change_points": round(within[name] + mix[name], 1),
                                 within_name: round(within[name], 1),
                                 mix_name: round(mix[name], 1),
                                 "share_to_at_from_mix_pct": float("nan")})
    return pd.DataFrame(rows)


def short(period: str) -> str:
    start, end = period.split("-")
    return f"FY{start[4:]}-{end[4:]}"


def draw(table: pd.DataFrame) -> None:
    periods = sorted(table["period"].unique())
    xs = range(len(periods))
    fig, axes = plt.subplots(2, len(CATEGORIES), figsize=(13, 8.2), sharex=True, sharey=True)
    for row, program in enumerate(analysis.PROGRAMS):
        colour = stage6.COLOUR[program]
        for col, category in enumerate(CATEGORIES):
            ax = axes[row][col]
            part = table[(table["program"] == program) & (table["inspection_type"] == category)]
            part = part.set_index("period").reindex(periods)
            ax.axvspan(len(periods) - 1.5, len(periods) - 0.5, ymin=COUNT_BAND / (100 + COUNT_BAND),
                       facecolor="none", linewidth=0, hatch="///", edgecolor="#bbbbbb")
            ax.axhline(0, color="#000000", linewidth=0.8)
            drawn = [x for x, p in zip(xs, periods) if part.loc[p, "share_drawn"]]
            values = part["share_pct"].to_numpy()
            low, high = part["interval_low_pct"].to_numpy(), part["interval_high_pct"].to_numpy()
            ax.errorbar(drawn, values[drawn], yerr=[values[drawn] - low[drawn], high[drawn] - values[drawn]],
                        fmt="none", ecolor=colour, elinewidth=1, capsize=2.5, alpha=0.75)
            settled, provisional = [x for x in drawn if x < len(periods) - 1], [x for x in drawn if x == len(periods) - 1]
            ax.plot(settled, values[settled], "o", color=colour, markersize=5.5)
            ax.plot(provisional, values[provisional], "o", markerfacecolor="white", markeredgecolor=colour,
                    markersize=6.5)
            for x, period in zip(xs, periods):
                cell = part.loc[period]
                is_drawn = bool(cell["share_drawn"])
                ax.text(x, -3, f"{int(cell['with_a_citation'])}/{int(cell['inspections'])}", rotation=90,
                        ha="center", va="top", fontsize=7.5, color="#333333" if is_drawn else "#999999")
            if row == 0:
                ax.set_title(category, fontsize=10.5)
            ax.set_ylim(-COUNT_BAND, 100)
            ax.set_yticks(range(0, 101, 20))
            ax.set_xlim(-0.6, len(periods) - 0.4)
            ax.set_xticks(list(xs))
            ax.set_xticklabels([short(p) for p in periods], rotation=90, fontsize=8)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines["left"].set_bounds(0, 100)
        axes[row][0].set_ylabel(f"{PROGRAM_LABEL[program]}\ninspections with a citation, %", color=colour)
    fig.suptitle("Stage 6 check: share of inspections with at least one citation, by type of inspection",
                 fontsize=13, x=0.01, ha="left")
    cutoff = stage6.cutoff_text()
    fig.text(0.01, 0.008,
             f"Points: share pooled over {stage6.period_text()}, with a 95% Wilson interval.\n"
             "Numbers under each panel: inspections with a citation / inspections. "
             f"Gray numbers: fewer than {stats.MIN_CELL} inspections, so no share is drawn.\n"
             "Types are the five categories OSHA publishes; the grouping of recorded codes into them is "
             f"a choice made here. Hatched: includes FY{series.provisional_fy()}, provisional. "
             f"Inspections opened on or after {cutoff} are left out.\n"
             "The two programs are not comparable and are not added together. Sources: OSHA inspection "
             "and violation tables, DOL Open Data Portal. Deleted citations excluded.",
             fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.085, 1, 0.97))
    save_chart(fig, CHARTS / "stage6_by_type.png")
    plt.close(fig)


def stage6_inspections() -> pd.DataFrame:
    """Exactly the inspections stage 6 uses, with its cited flag."""
    inspections = analysis.inspections()
    _, _, every_row = pulls.load_cstore()
    citations, _ = pulls.load_violations(every_row["activity_nr"])
    citations = citations[citations["activity_nr"].isin(set(inspections["activity_nr"]))]
    mature, _, _ = stage6.link(inspections, citations)
    return mature


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="pull again from the portal")
    args = parser.parse_args()

    mature = stage6_inspections()
    types = pulls.load_cstore_types(args.refresh)
    frame = typed(mature, types)
    table, codes = by_type(frame), by_code(frame)
    check_adds_up(table, stage6.by_period(mature))
    split = decompose(table)
    scopes = by_scope(frame)
    check_adds_up(scopes, stage6.by_period(mature))
    scope_split = decompose(scopes, "inspection_scope", ALL_SCOPES, "scopes")
    complete = complete_share_by_state(frame)
    detail = one_program_year_detail(frame)
    coverage = pd.DataFrame([
        ("inspections_used_by_stage_6", len(mature)),
        ("with_a_type_from_the_type_pull", int(frame["insp_type"].notna().sum())),
        ("type_not_recorded", int(frame["insp_type"].isna().sum())),
        ("rows_in_the_type_pull", len(types)),
        ("type_pull_retrieved", pd.Timestamp(
            pulls.cache.entry(pulls.CSTORE_TYPES_NAME)["retrieved"]).strftime("%Y-%m-%d")),
    ], columns=["item", "value"])

    DERIVED.mkdir(parents=True, exist_ok=True)
    table.to_csv(DERIVED / "stage6_by_type.csv", index=False)
    codes.to_csv(DERIVED / "stage6_by_type_codes.csv", index=False)
    split.to_csv(DERIVED / "stage6_by_type_decomposition.csv", index=False)
    coverage.to_csv(DERIVED / "stage6_by_type_coverage.csv", index=False)
    scopes.to_csv(DERIVED / "stage6_by_scope.csv", index=False)
    scope_split.to_csv(DERIVED / "stage6_by_scope_decomposition.csv", index=False)
    complete.to_csv(DERIVED / "stage6_by_scope_complete_share.csv", index=False)
    detail.to_csv(DERIVED / "stage6_one_program_year_detail.csv", index=False)
    draw(table)

    print("stage 6 check by type: the counts by type add up to the stage 6 table "
          "(nothing in stage 6 is changed by it)")
    print(coverage.to_string(index=False))
    wide = table.assign(cell=[
        f"{k}/{n}" + (f" {s:.1f}%" if d else "") for k, n, s, d in
        zip(table["with_a_citation"], table["inspections"], table["share_pct"], table["share_drawn"])])
    print(wide.pivot(index=["program", "inspection_type"], columns="period", values="cell").to_string())
    print(split[split["inspection_type"] == ALL_TYPES].drop(columns="inspection_type").to_string(index=False))
    print("the same split by recorded scope (a caveat: scope may partly reflect what was found)")
    print(scope_split[scope_split["inspection_scope"] == ALL_SCOPES].drop(
        columns="inspection_scope").to_string(index=False))
    print(complete.to_string(index=False))
    print(detail.to_string(index=False))


if __name__ == "__main__":
    main()
