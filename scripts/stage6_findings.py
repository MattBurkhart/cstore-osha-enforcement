"""Stage 6: what inspections found. This is the result.

Three things, each for federal OSHA and for State Plans separately, with the
counts on every chart:
1. The share of inspections with at least one citation, by fiscal year.
2. Citation types.
3. The most-cited standards.

A citation is one row of the violation table that is not marked deleted. An
inspection is never called a violation: most of what is counted here is
inspections, and the share is "inspections with at least one citation".

Too recent to count. Inspections opened less than 210 days before the pull
are left out of everything in this stage: their citations may not have been
issued or shown yet (pipeline/series.py gives the basis). The latest fiscal
year is therefore part of a year, and is marked provisional.

Small cells. No share is drawn for a year with fewer than 20 inspections; the
count is shown instead and the pooled four-year periods carry that year. Every
share has a 95% Wilson score interval (pipeline/stats.py).

Differences. The two latest pooled periods are each compared with the first
period and with the peak, for each program. Each difference has its own
interval, by Newcombe's score method (pipeline/stats.py gives the source).

A second measure, beside the first: the share of inspections with at least one
citation recorded as serious, willful or repeat, by program and pooled period,
with the same threshold, interval and differences. It asks whether inspections
ended in a citation of the graver kinds, not in any citation at all.

Checks: deleted citations are excluded; the link key, activity_nr, is unique on
the inspection side; every citation belongs to an inspection in the table.

Reads the cache only; stage 2 does the pulling.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import analysis, dol_api, pulls, series, standards, stats  # noqa: E402
from pipeline.common import leader, save_chart  # noqa: E402
from pipeline.jurisdiction import FEDERAL, PROGRAM_LABEL, STATE_PLAN  # noqa: E402

DERIVED = dol_api.ROOT / "data" / "derived"
CHARTS = dol_api.ROOT / "charts"
COLOUR = {FEDERAL: "#1f6f8b", STATE_PLAN: "#c8662b"}
PERIOD_YEARS = 4
TYPE_LABEL = {"S": "Serious", "O": "Other-than-serious", "R": "Repeat", "W": "Willful",
              "U": "Unclassified"}
TOP_N = 10
# viol_type codes for the graver kinds of citation (the second measure).
GRAVER_TYPES = ("S", "W", "R")
GRAVER_COUNT = "with_a_serious_willful_or_repeat_citation"
STATE_NAME = {"OR": "Oregon", "WA": "Washington", "CA": "California", "PR": "Puerto Rico"}


def link(inspections: pd.DataFrame, citations: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Mature inspections with a cited flag, their citations, and the check counts."""
    if inspections["activity_nr"].duplicated().any():
        raise ValueError("activity_nr is not unique on the inspection side")
    if (citations["delete_flag"] == "X").any():
        raise ValueError("a deleted citation reached stage 6")
    if not citations["activity_nr"].isin(set(inspections["activity_nr"])).all():
        raise ValueError("a citation belongs to no inspection in the table")
    cutoff = series.citation_cutoff()
    mature = inspections[inspections["opened"] < cutoff].copy()
    kept = citations.merge(mature[["activity_nr", "program", "fiscal_year", "site_state"]],
                           on="activity_nr", how="inner", validate="many_to_one")
    mature["cited"] = mature["activity_nr"].isin(set(kept["activity_nr"]))
    graver = kept.loc[kept["viol_type"].isin(GRAVER_TYPES), "activity_nr"]
    mature["graver_cited"] = mature["activity_nr"].isin(set(graver))
    checks = {
        "inspections_that_took_place": len(inspections),
        "too_recent_left_out": len(inspections) - len(mature),
        "inspections_used": len(mature),
        "inspections_with_a_citation": int(mature["cited"].sum()),
        "citations_not_deleted": len(citations),
        "citations_on_inspections_used": len(kept),
    }
    return mature, kept, checks


def share_rows(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    table = frame.groupby(by).agg(inspections=("cited", "size"),
                                  with_a_citation=("cited", "sum")).reset_index()
    table["with_a_citation"] = table["with_a_citation"].astype(int)
    table["share_drawn"] = table["inspections"].map(stats.drawable)
    table["share_pct"] = (100 * table["with_a_citation"] / table["inspections"]).round(1)
    bounds = [stats.wilson(k, n) for k, n in zip(table["with_a_citation"], table["inspections"])]
    table["interval_low_pct"] = [round(100 * low, 1) for low, _ in bounds]
    table["interval_high_pct"] = [round(100 * high, 1) for _, high in bounds]
    table["passes_nchs_proportion_standard"] = [
        stats.meets_nchs_proportion_standard(k, n)
        for k, n in zip(table["with_a_citation"], table["inspections"])]
    table.loc[~table["share_drawn"], ["share_pct", "interval_low_pct", "interval_high_pct"]] = float("nan")
    return table


def by_year(mature: pd.DataFrame) -> pd.DataFrame:
    years = range(series.SERIES_START_FY, series.last_full_fy() + 1)
    index = pd.MultiIndex.from_product([analysis.PROGRAMS, years], names=["program", "fiscal_year"])
    table = share_rows(mature, ["program", "fiscal_year"]).set_index(["program", "fiscal_year"])
    table = table.reindex(index).reset_index()
    table["provisional"] = table["fiscal_year"] == series.provisional_fy()
    return table


def period_of(fy: int) -> str:
    start = series.SERIES_START_FY + PERIOD_YEARS * ((fy - series.SERIES_START_FY) // PERIOD_YEARS)
    end = min(start + PERIOD_YEARS - 1, series.last_full_fy())
    return f"FY{start}-FY{end}"


def by_period(mature: pd.DataFrame) -> pd.DataFrame:
    frame = mature.assign(period=mature["fiscal_year"].map(period_of))
    table = share_rows(frame, ["program", "period"])
    table["includes_provisional_year"] = table["period"].str.endswith(f"FY{series.provisional_fy()}")
    return table


def graver_by_period(mature: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The second measure: the share of inspections with at least one serious, willful
    or repeat citation, by program and period, and its differences. Built by the same
    functions as the first measure, on a different flag."""
    if (mature["graver_cited"] & ~mature["cited"]).any():
        raise ValueError("an inspection has a serious, willful or repeat citation but no citation")
    periods = by_period(mature.assign(cited=mature["graver_cited"]))
    changes = differences(periods)

    def rename(table):
        return table.rename(columns=lambda c: c.replace("with_a_citation", GRAVER_COUNT))
    return rename(periods), rename(changes)


def one_program_year(mature: pd.DataFrame) -> pd.DataFrame:
    """Puerto Rico's FY2019 program, as stage 6 counts it: its share of State Plan
    inspections in that year and in each pooled period."""
    note = analysis.one_state_in_one_year(mature, "program")
    state, fy, program = note["state"], note["fiscal_year"], note["program"]
    part = mature[mature["program"] == program]
    rows = []
    groups = [(f"FY{fy}", part[part["fiscal_year"] == fy])]
    groups += [(period, group) for period, group in part.groupby(part["fiscal_year"].map(period_of))]
    for label, group in groups:
        here = group[group["site_state"] == state]
        rows.append({"program": program, "state": state, "years": label,
                     "program_inspections": len(group), "in_the_state": len(here),
                     "in_the_state_pct": round(100 * len(here) / len(group), 1),
                     "in_the_state_with_a_citation": int(here["cited"].sum())})
    return pd.DataFrame(rows)


def standards_by_state(mature: pd.DataFrame, kept: pd.DataFrame) -> pd.DataFrame:
    """For each State Plan state: inspections used, citations, and how many of the
    citations use the federal numbering. The standards chart can rank only those."""
    frame = kept.assign(section=kept["standard"].map(standards.section))
    frame = frame[frame["program"] == STATE_PLAN]
    table = frame.groupby("site_state").agg(
        citations=("activity_nr", "size"),
        federally_numbered=("section", lambda s: int(s.notna().sum())))
    inspections = mature[mature["program"] == STATE_PLAN].groupby("site_state").size().rename("inspections")
    table = table.join(inspections, how="outer").fillna(0).astype(int).reset_index()
    table["own_state_numbering"] = table["citations"] - table["federally_numbered"]
    table["share_of_state_plan_inspections_pct"] = (100 * table["inspections"]
                                                    / table["inspections"].sum()).round(1)
    table = table.sort_values(["inspections", "site_state"], ascending=[False, True])
    return table[["site_state", "inspections", "share_of_state_plan_inspections_pct", "citations",
                  "federally_numbered", "own_state_numbering"]].reset_index(drop=True)


def differences(periods: pd.DataFrame) -> pd.DataFrame:
    """Each of the two latest periods against each of the two earliest, for each
    program: the difference in the share, in points, with Newcombe's score
    interval (pipeline/stats.py). The second period is labelled the peak where
    it holds the program's highest share. No difference is written if either
    period is under the threshold."""
    rows = []
    for program in analysis.PROGRAMS:
        part = periods[periods["program"] == program].sort_values("period").set_index("period")
        names = list(part.index)
        for position, start in enumerate(names[:2]):
            a = part.loc[start]
            if position == 0:
                role = "first period"
            else:
                role = "peak" if a["share_pct"] == part["share_pct"].max() else "second period"
            for end in names[-2:]:
                b = part.loc[end]
                row = {"program": program, "from_period": start, "from_period_is": role, "to_period": end,
                       "inspections_from": int(a["inspections"]), "with_a_citation_from": int(a["with_a_citation"]),
                       "share_from_pct": a["share_pct"],
                       "inspections_to": int(b["inspections"]), "with_a_citation_to": int(b["with_a_citation"]),
                       "share_to_pct": b["share_pct"],
                       "difference_drawn": bool(a["share_drawn"] and b["share_drawn"])}
                if row["difference_drawn"]:
                    d, low, high = stats.newcombe_difference(
                        row["with_a_citation_to"], row["inspections_to"],
                        row["with_a_citation_from"], row["inspections_from"])
                    row.update({
                        "difference_points": round(100 * d, 1),
                        "interval_low_points": round(100 * low, 1),
                        "interval_high_points": round(100 * high, 1),
                        "interval_excludes_zero": bool(low > 0 or high < 0),
                        "the_two_periods_intervals_overlap": bool(
                            a["interval_low_pct"] <= b["interval_high_pct"]
                            and b["interval_low_pct"] <= a["interval_high_pct"]),
                    })
                row["includes_provisional_year"] = bool(b["includes_provisional_year"])
                rows.append(row)
    columns = ["program", "from_period", "from_period_is", "to_period", "inspections_from",
               "with_a_citation_from", "share_from_pct", "inspections_to", "with_a_citation_to",
               "share_to_pct", "difference_drawn", "difference_points", "interval_low_points",
               "interval_high_points", "interval_excludes_zero", "the_two_periods_intervals_overlap",
               "includes_provisional_year"]
    return pd.DataFrame(rows, columns=columns)


def citation_types(kept: pd.DataFrame) -> pd.DataFrame:
    table = kept.assign(type=kept["viol_type"].map(TYPE_LABEL).fillna("Not recorded"))
    table = table.groupby(["program", "type"]).agg(
        citations=("activity_nr", "size"), inspections=("activity_nr", "nunique")).reset_index()
    table["share_of_citations_pct"] = (
        100 * table["citations"] / table.groupby("program")["citations"].transform("sum")).round(1)
    order = {name: i for i, name in enumerate(list(TYPE_LABEL.values()) + ["Not recorded"])}
    return table.sort_values(["program", "type"], key=lambda col: col.map(order).fillna(-1)
                             if col.name == "type" else col).reset_index(drop=True)


def cited_standards(kept: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    frame = kept.assign(section=kept["standard"].map(standards.section))
    coverage = frame.groupby("program").agg(
        citations=("activity_nr", "size"),
        federally_numbered=("section", lambda s: int(s.notna().sum()))).reset_index()
    coverage["own_state_numbering"] = coverage["citations"] - coverage["federally_numbered"]
    coverage["federally_numbered_pct"] = (100 * coverage["federally_numbered"]
                                          / coverage["citations"]).round(1)
    ranked = frame[frame["section"].notna()].groupby(["program", "section"]).agg(
        citations=("activity_nr", "size"), inspections=("activity_nr", "nunique")).reset_index()
    ranked = ranked.sort_values(["program", "citations", "section"], ascending=[True, False, True])
    ranked["rank"] = ranked.groupby("program").cumcount() + 1
    ranked = ranked[ranked["rank"] <= TOP_N].copy()
    ranked["title"] = ranked["section"].map(standards.title)
    if (ranked["title"] == "").any():
        raise ValueError("no title recorded for: "
                         f"{sorted(ranked.loc[ranked['title'] == '', 'section'])}")
    own = frame[frame["section"].isna()]
    own = own.groupby(["program", "standard"]).agg(
        citations=("activity_nr", "size"), inspections=("activity_nr", "nunique"),
        states=("site_state", lambda s: " ".join(sorted(set(s))))).reset_index()
    own = own.sort_values(["program", "citations", "standard"], ascending=[True, False, True])
    own = own.groupby("program").head(15)
    return (ranked[["program", "rank", "section", "title", "citations", "inspections"]],
            coverage, own)


def citation_lag(inspections: pd.DataFrame, citations: pd.DataFrame) -> pd.DataFrame:
    """Days from the opening of an inspection to its first citation: the basis of the cut-off."""
    first = citations.assign(issued=pd.to_datetime(citations["issuance_date"].str[:10]))
    first = first.groupby("activity_nr")["issued"].min().reset_index()
    first = first.merge(inspections[["activity_nr", "program", "opened"]], on="activity_nr")
    first["days"] = (first["issued"] - first["opened"]).dt.days
    rows = []
    for program, group in first.groupby("program"):
        rows.append({
            "program": program, "inspections_with_a_citation": len(group),
            "median_days": int(group["days"].median()),
            "days_95th_percentile": int(group["days"].quantile(0.95)),
            "longest_days": int(group["days"].max()),
            "within_180_days_pct": round(100 * (group["days"] <= 180).mean(), 1),
            f"within_{series.CITATION_DAYS}_days_pct":
                round(100 * (group["days"] <= series.CITATION_DAYS).mean(), 1),
        })
    return pd.DataFrame(rows)


def cutoff_text() -> str:
    return series.citation_cutoff().strftime("%d %B %Y").lstrip("0")


def provisional_text() -> str:
    """The sentence every stage 6 chart carries about the latest fiscal year."""
    return (f"Inspections opened on or after {cutoff_text()} are left out: their citations may not be "
            f"issued yet. FY{series.provisional_fy()} is provisional and is part of a year.")


def period_text() -> str:
    """How the pooled periods are described on a chart: by what they are, in words."""
    last_fy = series.last_full_fy()
    last_start = series.SERIES_START_FY + PERIOD_YEARS * ((last_fy - series.SERIES_START_FY) // PERIOD_YEARS)
    words = {1: "one year", 2: "two years", 3: "three years", 4: "four years"}
    last_length = last_fy - last_start + 1
    text = "four-year periods from FY2004" if PERIOD_YEARS == 4 else f"{PERIOD_YEARS}-year periods"
    if last_length != PERIOD_YEARS:
        text += f" (the last, FY{last_start} to FY{last_fy}, has {words[last_length]})"
    return text


def share_text(note: pd.DataFrame) -> dict:
    year = note.iloc[0]
    return {
        "footer":
            "Points: yearly share with a 95% Wilson interval. Wide bands: the same share pooled over "
            f"{period_text()}.\nA band's thickness means nothing: the interval on each pooled share "
            "is in the table. Numbers along the bottom: inspections with a citation / inspections.\n"
            f"{provisional_text()}\n"
            "The two programs are not comparable and are not added together. Sources: OSHA inspection "
            "and violation tables, DOL Open Data Portal. Deleted citations excluded.\n"
            "Records marked No Inspection excluded.",
        "one_program_year":
            f"{year['years']}: {int(year['in_the_state'])} of the {int(year['program_inspections'])}\n"
            f"were in Puerto Rico,\n{int(year['in_the_state_with_a_citation'])} with a citation",
    }


def types_text() -> dict:
    first, last = series.SERIES_START_FY, series.last_full_fy()
    return {
        "title": f"Stage 6: citation types at convenience stores, FY{first} to FY{last} "
                 f"(FY{last} provisional)",
        "footer":
            "A citation is one cited item on an inspection; deleted citations are excluded. Types as "
            "recorded in the violation table. The two programs are not comparable.\n"
            f"{provisional_text()}\n"
            "Sources: OSHA inspection and violation tables, DOL Open Data Portal.",
    }


def standards_text(by_state: pd.DataFrame) -> dict:
    first, last = series.SERIES_START_FY, series.last_full_fy()
    three = by_state.head(3)
    share = 100 * three["inspections"].sum() / by_state["inspections"].sum()
    own = 100 * three["own_state_numbering"].sum() / three["citations"].sum()
    full = [STATE_NAME.get(code, code) for code in three["site_state"]]
    names = ", ".join(full[:-1]) + " and " + full[-1]
    return {
        "title": f"Stage 6: most-cited standards at convenience stores, FY{first} to FY{last} "
                 f"(FY{last} provisional)",
        "footer":
            "Grouped by section of 29 CFR. Titles from OSHA's standards listing; words in square "
            "brackets are added to say what a \"General\" section covers.\n"
            f"The State Plan panel leaves most of three programs out. {names} ran {share:.0f}% of "
            f"State Plan inspections, and {own:.0f}% of their citations\nuse the state's own "
            "numbering, which cannot be ranked on one scale. Those citations are listed in the table, "
            "not drawn.\n"
            f"{provisional_text()}\n"
            "Sources: OSHA inspection and violation tables, DOL Open Data Portal. Deleted citations "
            "excluded.",
    }


def draw_share(yearly: pd.DataFrame, periods: pd.DataFrame, note: pd.DataFrame) -> None:
    text = share_text(note)
    fig, axes = plt.subplots(2, 1, figsize=(11, 8.6), sharex=True, sharey=True)
    first, last = int(yearly["fiscal_year"].min()), int(yearly["fiscal_year"].max())
    for ax, program in zip(axes, analysis.PROGRAMS):
        part = yearly[yearly["program"] == program].sort_values("fiscal_year")
        ax.axvspan(series.PANDEMIC_FYS[0] - 0.5, series.PANDEMIC_FYS[-1] + 0.5, color="#000000",
                   alpha=0.07, linewidth=0)
        ax.axvspan(last - 0.5, last + 0.5, facecolor="none", linewidth=0, hatch="///",
                   edgecolor="#bbbbbb")
        for _, row in periods[periods["program"] == program].iterrows():
            start, end = (int(x[2:]) for x in row["period"].split("-"))
            if row["share_drawn"]:
                ax.plot([start - 0.4, end + 0.4], [row["share_pct"]] * 2, color=COLOUR[program],
                        alpha=0.28, linewidth=7, solid_capstyle="butt")
        drawn = part[part["share_drawn"]]
        settled = drawn[~drawn["provisional"]]
        ax.errorbar(drawn["fiscal_year"], drawn["share_pct"],
                    yerr=[drawn["share_pct"] - drawn["interval_low_pct"],
                          drawn["interval_high_pct"] - drawn["share_pct"]],
                    fmt="none", ecolor=COLOUR[program], elinewidth=1, capsize=2.5, alpha=0.75)
        ax.plot(settled["fiscal_year"], settled["share_pct"], "o", color=COLOUR[program], markersize=5.5)
        provisional = drawn[drawn["provisional"]]
        ax.plot(provisional["fiscal_year"], provisional["share_pct"], "o", markerfacecolor="white",
                markeredgecolor=COLOUR[program], markersize=6.5)
        for _, row in part.iterrows():
            if pd.isna(row["inspections"]):
                continue
            label = f"{int(row['with_a_citation'])}/{int(row['inspections'])}"
            if row["share_drawn"]:
                ax.text(row["fiscal_year"], 3, label, ha="center", va="bottom", fontsize=7.5,
                        color="#333333")
            else:
                ax.text(row["fiscal_year"], 3, f"{label}\nfewer than {stats.MIN_CELL}:\nno share",
                        ha="center", va="bottom", fontsize=7, color="#777777")
        total_k, total_n = int(part["with_a_citation"].sum()), int(part["inspections"].sum())
        ax.set_title(f"{PROGRAM_LABEL[program]}: {total_k:,} of {total_n:,} inspections had at least "
                     f"one citation ({100 * total_k / total_n:.0f}%)", fontsize=10.5, loc="left",
                     color=COLOUR[program])
        ax.set_ylim(0, 100)
        ax.set_ylabel("Inspections with a citation, %")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].text(2020.5, 97, "pandemic years", ha="center", va="top", fontsize=8, color="#444444")
    axes[0].text(last + 0.45, 97, f"FY{last}: provisional,\npart of the year", ha="right", va="top",
                 fontsize=8, color="#444444")
    axes[1].set_xticks(range(first, last + 1))
    axes[1].set_xticklabels([f"FY{str(y)[2:]}" for y in range(first, last + 1)], fontsize=8.5)
    axes[1].set_xlim(first - 0.6, last + 0.6)
    fig.suptitle("Stage 6: share of convenience-store inspections with at least one citation",
                 fontsize=13, x=0.01, ha="left")
    noted = yearly[(yearly["program"] == note.iloc[0]["program"])
                   & (yearly["fiscal_year"] == analysis.PUERTO_RICO_PROGRAM_FY)].iloc[0]
    axes[1].text(noted["fiscal_year"] - 0.2, 97, text["one_program_year"], ha="right", va="top",
                 fontsize=8, color="#444444")
    leader(axes[1], (noted["fiscal_year"] - 1.25, 82.5),
           (noted["fiscal_year"] - 0.04, noted["interval_high_pct"] + 1.8))
    fig.text(0.01, 0.008, text["footer"], fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.095, 1, 0.955))
    save_chart(fig, CHARTS / "stage6_citation_share.png")
    plt.close(fig)


def draw_types(types: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    order = [t for t in list(TYPE_LABEL.values()) + ["Not recorded"] if t in set(types["type"])]
    for ax, program in zip(axes, analysis.PROGRAMS):
        part = types[types["program"] == program].set_index("type").reindex(order)
        values = part["share_of_citations_pct"].fillna(0)
        ax.barh(order[::-1], values[::-1], color=COLOUR[program], height=0.62)
        for y, name in enumerate(order[::-1]):
            count = part.loc[name, "citations"]
            text = "0" if pd.isna(count) else (f"{int(count):,} citation{'' if count == 1 else 's'} "
                                               f"({values[name]:.1f}%)")
            ax.text(values[name] + 1, y, text, va="center", fontsize=9)
        total = int(part["citations"].sum())
        ax.set_title(f"{PROGRAM_LABEL[program]}: {total:,} citations", fontsize=10.5, loc="left",
                     color=COLOUR[program])
        ax.set_xlim(0, 100)
        ax.set_xlabel("Share of the program's citations, %")
        ax.spines[["top", "right"]].set_visible(False)
    text = types_text()
    fig.suptitle(text["title"], fontsize=13, x=0.01, ha="left")
    fig.text(0.01, 0.01, text["footer"], fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.11, 1, 0.92))
    save_chart(fig, CHARTS / "stage6_citation_types.png")
    plt.close(fig)


def draw_standards(ranked: pd.DataFrame, coverage: pd.DataFrame, by_state: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(11, 9.4))
    headings = []
    for ax, program in zip(axes, analysis.PROGRAMS):
        part = ranked[ranked["program"] == program].sort_values("rank")
        labels = [f"{row['section']}  {row['title']}" for _, row in part.iterrows()]
        ax.barh(labels[::-1], part["citations"][::-1], color=COLOUR[program], height=0.62)
        for y, (_, row) in enumerate(part[::-1].iterrows()):
            ax.text(row["citations"] + part["citations"].max() * 0.01, y,
                    f"{row['citations']:,} citations on {row['inspections']:,} inspections",
                    va="center", fontsize=8.5)
        cover = coverage[coverage["program"] == program].iloc[0]
        if cover["own_state_numbering"] == 0:
            note = f"all {cover['citations']:,} citations use the federal numbering"
        else:
            note = (f"ranks the {cover['federally_numbered']:,} citations ({cover['federally_numbered_pct']:.0f}%) "
                    f"that use the federal numbering; {cover['own_state_numbering']:,} cite a state's own code")
        headings.append((ax, f"{PROGRAM_LABEL[program]}: {note}", COLOUR[program]))
        ax.set_xlim(0, part["citations"].max() * 1.75)
        ax.set_xlabel("Citations")
        ax.tick_params(axis="y", labelsize=8.5)
        ax.spines[["top", "right"]].set_visible(False)
    text = standards_text(by_state)
    fig.suptitle(text["title"], fontsize=13, x=0.01, ha="left")
    fig.text(0.01, 0.008, text["footer"], fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.085, 1, 0.93), h_pad=3.5)
    for ax, heading, colour in headings:   # headings start at the page edge, not the axis
        fig.text(0.01, ax.get_position().y1 + 0.012, heading, fontsize=10.5, color=colour)
    save_chart(fig, CHARTS / "stage6_standards.png")
    plt.close(fig)


def main() -> None:
    inspections = analysis.inspections()
    _, _, every_row = pulls.load_cstore()
    citations, counts = pulls.load_violations(every_row["activity_nr"])
    citations = citations[citations["activity_nr"].isin(set(inspections["activity_nr"]))]

    mature, kept, checks = link(inspections, citations)
    checks["deleted_citations_excluded"] = counts["deleted_citations"]
    checks["too_recent_cutoff"] = series.citation_cutoff().strftime("%Y-%m-%d")
    checks["data_pulled"] = series.as_of().strftime("%Y-%m-%d")

    yearly, periods = by_year(mature), by_period(mature)
    changes = differences(periods)
    types = citation_types(kept)
    ranked, coverage, own = cited_standards(kept)
    lag = citation_lag(inspections, citations)
    overall = share_rows(mature, ["program"])
    graver_periods, graver_changes = graver_by_period(mature)
    note = one_program_year(mature)
    by_state = standards_by_state(mature, kept)

    DERIVED.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(list(checks.items()), columns=["item", "value"]).to_csv(
        DERIVED / "stage6_checks.csv", index=False)
    overall.to_csv(DERIVED / "stage6_citation_share_overall.csv", index=False)
    yearly.to_csv(DERIVED / "stage6_citation_share_by_year.csv", index=False)
    periods.to_csv(DERIVED / "stage6_citation_share_by_period.csv", index=False)
    changes.to_csv(DERIVED / "stage6_citation_share_differences.csv", index=False)
    types.to_csv(DERIVED / "stage6_citation_types.csv", index=False)
    ranked.to_csv(DERIVED / "stage6_standards.csv", index=False)
    coverage.to_csv(DERIVED / "stage6_standards_coverage.csv", index=False)
    own.to_csv(DERIVED / "stage6_standards_state_numbering.csv", index=False)
    lag.to_csv(DERIVED / "stage6_citation_lag.csv", index=False)
    graver_periods.to_csv(DERIVED / "stage6_graver_share_by_period.csv", index=False)
    graver_changes.to_csv(DERIVED / "stage6_graver_share_differences.csv", index=False)
    note.to_csv(DERIVED / "stage6_one_program_year.csv", index=False)
    by_state.to_csv(DERIVED / "stage6_standards_by_state.csv", index=False)
    draw_share(yearly, periods, note)
    draw_types(types)
    draw_standards(ranked, coverage, by_state)

    print("stage 6: checks passed: deleted citations excluded, activity_nr unique on the inspection "
          "side, every citation linked")
    for item, value in checks.items():
        print(f"  {item}: {value}")
    for table in (overall, yearly, periods, changes, graver_periods, graver_changes, note, types,
                  ranked, coverage, by_state, lag):
        print(table.to_string(index=False))


if __name__ == "__main__":
    main()
