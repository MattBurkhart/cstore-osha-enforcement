"""Stage 5: the inspection trend, federal and State Plan kept separate.

Two series, one per program, split by the office that ran the inspection
(pipeline/jurisdiction.py). They are never added together: the federal series
is the one reconciled at stage 3, and the State Plan series is not reconciled
in any year.

Count: inspections of private employers that took place, by fiscal year.
Rate: that count per 1,000 private establishments in the states where the
program covers private employers (BLS QCEW, calendar-year average matched to
the fiscal year of the same number; Derived). Rates exist for FY2014 to FY2025
only, because BLS has no file at the address used here before 2014 or for 2026.

Known breaks, marked on the chart:
- the pandemic years, FY2020 and FY2021;
- the 2022 change of industry-code edition, which BLS makes and OSHA does not;
- the latest fiscal year, which is provisional.

Check: every inspection is in exactly one of the two series.
Chart: counts above, rate below, by fiscal year.

Reads the cache only; stages 2 and 4 do the pulling.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import analysis, dol_api, series, stats  # noqa: E402
from pipeline.common import leader, save_chart  # noqa: E402
from pipeline.jurisdiction import FEDERAL, PROGRAM_LABEL, STATE_PLAN  # noqa: E402

DERIVED = dol_api.ROOT / "data" / "derived"
CHARTS = dol_api.ROOT / "charts"
COLOUR = {FEDERAL: "#1f6f8b", STATE_PLAN: "#c8662b"}


def trend_table(inspections: pd.DataFrame, den: pd.DataFrame) -> pd.DataFrame:
    private = inspections[inspections["private_employer"]]
    years = range(series.SERIES_START_FY, series.last_full_fy() + 1)
    index = pd.MultiIndex.from_product([analysis.PROGRAMS, years], names=["program", "fiscal_year"])
    table = private.groupby(["program", "fiscal_year"]).size().reindex(index, fill_value=0)
    table = table.rename("inspections").reset_index()
    cross = private[private["program"] != private["state_program"]]
    table = table.merge(cross.groupby(["program", "fiscal_year"]).size()
                        .rename("of_which_in_the_other_programs_states").reset_index(), how="left")
    table["of_which_in_the_other_programs_states"] = (
        table["of_which_in_the_other_programs_states"].fillna(0).astype(int))
    establishments = (den.groupby(["state_program", "fiscal_year"])["establishments"].sum()
                      .rename("establishments").reset_index()
                      .rename(columns={"state_program": "program"}))
    codes = den.groupby("fiscal_year")["codes"].first().rename("bls_codes").reset_index()
    table = table.merge(establishments, how="left").merge(codes, how="left")
    table["establishments"] = table["establishments"].astype("Int64")
    table["rate_drawn"] = table["establishments"].notna() & table["inspections"].map(stats.drawable)
    table["rate_per_1000_establishments"] = (
        1000 * table["inspections"] / table["establishments"].astype(float)).round(3)
    table.loc[~table["rate_drawn"], "rate_per_1000_establishments"] = float("nan")
    table["provisional"] = table["fiscal_year"] == series.provisional_fy()
    table["pandemic_year"] = table["fiscal_year"].isin(series.PANDEMIC_FYS)
    return table


def check_separate(inspections: pd.DataFrame, table: pd.DataFrame) -> None:
    """Each inspection is in exactly one series, and no row of the table combines them."""
    private = inspections[inspections["private_employer"]]
    if not private["program"].isin(analysis.PROGRAMS).all():
        raise ValueError("an inspection belongs to neither series")
    if set(table["program"]) != set(analysis.PROGRAMS):
        raise ValueError("the trend table must hold the two programs and nothing else")
    if int(table["inspections"].sum()) != len(private):
        raise ValueError("an inspection is counted twice or not at all")
    # A label is not enough: each row must hold its own program's inspections and no others.
    own = private.groupby(["program", "fiscal_year"]).size()
    counts = table.set_index(["program", "fiscal_year"])["inspections"]
    if not counts.eq(own.reindex(counts.index, fill_value=0)).all():
        raise ValueError("a row of the trend table holds inspections of more than its own program; "
                         "the two programs must be kept apart")


def one_state_year(inspections: pd.DataFrame) -> pd.DataFrame:
    """Puerto Rico's FY2019 program, as this stage counts it: private employers, by
    the office that ran the inspection."""
    note = analysis.one_state_in_one_year(inspections[inspections["private_employer"]], "program")
    return pd.DataFrame(list(note.items()), columns=["item", "value"])


def one_state_year_text(note: pd.DataFrame) -> str:
    item = note.set_index("item")["value"]
    return (f"FY{item['fiscal_year']}: {item['inspections_in_the_state_that_year']} of the "
            f"{item['program_inspections_that_year']}\nwere in Puerto Rico")


def draw_chart(table: pd.DataFrame, note: pd.DataFrame) -> None:
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(11, 8.2), sharex=True,
                                      gridspec_kw={"height_ratios": [1, 1]})
    first, last = int(table["fiscal_year"].min()), int(table["fiscal_year"].max())
    for ax in (top, bottom):
        ax.axvspan(series.PANDEMIC_FYS[0] - 0.5, series.PANDEMIC_FYS[-1] + 0.5, color="#000000",
                   alpha=0.07, linewidth=0)
        ax.axvline(2021.5, color="#555555", linestyle="--", linewidth=1)
        ax.axvspan(last - 0.5, last + 0.5, facecolor="none", linewidth=0, hatch="///",
                   edgecolor="#bbbbbb")
        ax.spines[["top", "right"]].set_visible(False)
    for program in analysis.PROGRAMS:
        part = table[table["program"] == program].sort_values("fiscal_year")
        settled = part[~part["provisional"]]
        top.plot(settled["fiscal_year"], settled["inspections"], "-o", color=COLOUR[program],
                 markersize=4.5, linewidth=1.6, label=PROGRAM_LABEL[program])
        tail = part.tail(2)
        top.plot(tail["fiscal_year"], tail["inspections"], ":", color=COLOUR[program], linewidth=1.6)
        provisional = part[part["provisional"]]
        top.plot(provisional["fiscal_year"], provisional["inspections"], "o", markerfacecolor="white",
                 markeredgecolor=COLOUR[program], markersize=6)
        for _, row in part.iterrows():
            top.annotate(f"{row['inspections']}", (row["fiscal_year"], row["inspections"]),
                         textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7.5,
                         color=COLOUR[program],
                         bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.7, "pad": 0.5})
        rated = part[part["rate_drawn"]]
        bottom.plot(rated["fiscal_year"], rated["rate_per_1000_establishments"], "-o",
                    color=COLOUR[program], markersize=4.5, linewidth=1.6,
                    label=PROGRAM_LABEL[program])
        for _, row in rated.iterrows():
            bottom.annotate(f"{row['rate_per_1000_establishments']:.2f}",
                            (row["fiscal_year"], row["rate_per_1000_establishments"]),
                            textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7.5,
                            color=COLOUR[program],
                            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.7, "pad": 0.5})
    top.set_ylim(0, table["inspections"].max() * 1.22)
    bottom.set_ylim(0, table["rate_per_1000_establishments"].max() * 1.25)
    top.set_ylabel("Inspections")
    bottom.set_ylabel("Inspections per 1,000 establishments")
    top.set_title("Inspections of private employers that took place (the number on each point)",
                  fontsize=10.5, loc="left")
    bottom.set_title("Rate per 1,000 private establishments in the program's states",
                     fontsize=10.5, loc="left")
    top.legend(loc="upper left", frameon=False, ncol=2)
    y_top = top.get_ylim()[1]
    top.text(2020.5, y_top * 0.97, "pandemic\nyears", ha="center", va="top", fontsize=8, color="#444444")
    top.text(last, y_top * 0.97, f"FY{last}\nprovisional", ha="center", va="top", fontsize=8,
             color="#444444")
    item = note.set_index("item")["value"]
    noted = table[(table["program"] == item["program"])
                  & (table["fiscal_year"] == int(item["fiscal_year"]))].iloc[0]
    top.text(noted["fiscal_year"] - 1.6, y_top * 0.97, one_state_year_text(note), ha="right", va="top",
             fontsize=8, color="#444444")
    leader(top, (noted["fiscal_year"] - 1.5, y_top * 0.875),
           (noted["fiscal_year"] - 0.28, noted["inspections"] + y_top * 0.012))
    y_bottom = bottom.get_ylim()[1]
    bottom.text(2021.6, y_bottom * 0.97, " BLS changes code edition\n (OSHA's table does not)",
                ha="left", va="top", fontsize=8, color="#444444")
    first_rate = int(table.loc[table["establishments"].notna(), "fiscal_year"].min())
    last_rate = int(table.loc[table["establishments"].notna(), "fiscal_year"].max())
    bottom.text((first + first_rate - 1) / 2, y_bottom * 0.5,
                f"no BLS file before {first_rate}:\ncounts only", ha="center", va="center",
                fontsize=8.5, color="#777777")
    bottom.set_xticks(range(first, last + 1))
    bottom.set_xticklabels([f"FY{str(y)[2:]}" for y in range(first, last + 1)], fontsize=8.5)
    bottom.set_xlim(first - 0.6, last + 0.6)
    fig.suptitle("Stage 5: convenience-store inspections by fiscal year, federal and State Plan apart",
                 fontsize=13, x=0.01, ha="left")
    fig.text(0.01, 0.01,
             "The two series are different programs and are not added together. Only the federal series "
             "is reconciled with OSHA's published totals (FY2018 to FY2025, all industries).\n"
             f"Establishments: BLS QCEW calendar-year averages, {first_rate} to {last_rate}, matched to "
             "the fiscal year of the same number (Derived). Sources: OSHA inspection table; BLS QCEW.",
             fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.05, 1, 0.955))
    save_chart(fig, CHARTS / "stage5_trend.png")
    plt.close(fig)


def main() -> None:
    inspections = analysis.inspections()
    den, _ = analysis.denominators()
    table = trend_table(inspections, den)
    check_separate(inspections, table)
    DERIVED.mkdir(parents=True, exist_ok=True)
    table.to_csv(DERIVED / "stage5_trend.csv", index=False)
    note = one_state_year(inspections)
    note.to_csv(DERIVED / "stage5_one_state_year.csv", index=False)
    draw_chart(table, note)
    print("stage 5: check passed, every inspection is in exactly one of the two series")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
