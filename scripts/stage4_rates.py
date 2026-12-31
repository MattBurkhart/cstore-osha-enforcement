"""Stage 4: normalise by establishments, by state.

Rate: inspections of private employers per 1,000 establishment-years, with the
years pooled within each state. An establishment-year is one establishment
counted in one year, so twelve years of about 1,500 establishments is about
18,000 establishment-years.

States are grouped by the program that covers private employers there, because
the two programs are not comparable: federal OSHA, or one of the 22 State
Plans. The states whose plans cover government workers only are in the federal
group. The grouping is OSHA's own list (pipeline/jurisdiction.py).

Denominator: BLS QCEW private establishments in the convenience-store codes
(pipeline/bls.py). BLS has files for 2014 to 2025 only and changes code edition
in 2022, so the join uses both code sets. Calendar-year averages are matched to
fiscal years of the same number, which makes every rate Derived.

Check: every state-year from FY2004 on has a denominator or is listed as
missing, with the reason and the inspections it holds.
Chart: counts beside rates, as a dot plot, grouped by program. No rate is drawn
for a state with fewer than 20 inspections.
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

from pipeline import analysis, bls, dol_api, series, stats  # noqa: E402
from pipeline.common import save_chart  # noqa: E402
from pipeline.jurisdiction import FEDERAL, PROGRAM_LABEL, STATE_PLAN, private_sector_program  # noqa: E402

DERIVED = dol_api.ROOT / "data" / "derived"
CHARTS = dol_api.ROOT / "charts"
COLOUR = {FEDERAL: "#1f6f8b", STATE_PLAN: "#c8662b"}


def state_year_grid(inspections: pd.DataFrame, den: pd.DataFrame, files: pd.DataFrame
                    ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Every state and fiscal year, with its denominator or the reason it has none."""
    states = sorted(set(inspections["site_state"]) | set(bls.QCEW_AREAS))
    years = range(series.SERIES_START_FY, series.last_full_fy() + 1)
    grid = pd.MultiIndex.from_product([states, years], names=["state", "fiscal_year"]).to_frame(index=False)
    private = inspections[inspections["private_employer"]]
    counts = private.groupby(["site_state", "fiscal_year"]).size().rename("inspections").reset_index()
    counts = counts.rename(columns={"site_state": "state"})
    grid = grid.merge(counts, how="left").fillna({"inspections": 0})
    grid["inspections"] = grid["inspections"].astype(int)
    grid = grid.merge(den[["state", "fiscal_year", "establishments", "codes"]], how="left")
    years_with_file = set(files.loc[files["file_found"], "year"])

    def reason(row) -> str:
        if pd.notna(row["establishments"]):
            return ""
        if row["state"] not in bls.QCEW_AREAS:
            return "area is not in the BLS files"
        if row["fiscal_year"] not in years_with_file:
            return f"BLS has no file for {row['fiscal_year']} at this address (HTTP 404)"
        return "state has no row in the BLS file"

    grid["no_denominator_because"] = grid.apply(reason, axis=1)
    missing = grid[grid["no_denominator_because"] != ""].drop(columns=["establishments", "codes"])
    return grid, missing


def pooled_rates(grid: pd.DataFrame, inspections: pd.DataFrame) -> pd.DataFrame:
    have = grid[grid["no_denominator_because"] == ""]
    table = have.groupby("state").agg(
        first_fiscal_year=("fiscal_year", "min"), last_fiscal_year=("fiscal_year", "max"),
        inspections=("inspections", "sum"), establishment_years=("establishments", "sum"),
    ).reset_index()
    table["establishment_years"] = table["establishment_years"].astype(int)
    table["program"] = table["state"].map(private_sector_program)
    pooled = inspections[inspections["private_employer"]
                         & inspections["fiscal_year"].between(have["fiscal_year"].min(),
                                                              have["fiscal_year"].max())]
    by_office = pooled.groupby(["site_state", "program"]).size().unstack(fill_value=0)
    for office in (FEDERAL, STATE_PLAN):
        table[f"by_{office}_offices"] = table["state"].map(
            by_office[office] if office in by_office else {}).fillna(0).astype(int)
    table["rate_drawn"] = table["inspections"].map(stats.drawable)
    table["rate_per_1000_establishment_years"] = (
        1000 * table["inspections"] / table["establishment_years"]).round(2)
    table.loc[~table["rate_drawn"], "rate_per_1000_establishment_years"] = float("nan")
    return table.sort_values(["program", "rate_per_1000_establishment_years", "inspections"],
                             ascending=[True, False, False]).reset_index(drop=True)


def group_rates(table: pd.DataFrame) -> pd.DataFrame:
    out = table.groupby("program").agg(states=("state", "size"),
                                       states_with_a_rate=("rate_drawn", "sum"),
                                       inspections=("inspections", "sum"),
                                       establishment_years=("establishment_years", "sum")).reset_index()
    out["rate_per_1000_establishment_years"] = (
        1000 * out["inspections"] / out["establishment_years"]).round(2)
    return out


def one_state_year(inspections: pd.DataFrame, first_fy: int, last_fy: int) -> pd.DataFrame:
    """Puerto Rico's FY2019 program, as this stage counts it: private employers, in
    the pooled years."""
    pooled = inspections[inspections["private_employer"]
                         & inspections["fiscal_year"].between(first_fy, last_fy)]
    note = analysis.one_state_in_one_year(pooled, "state_program")
    return pd.DataFrame(list(note.items()), columns=["item", "value"])


def one_state_year_text(note: pd.DataFrame) -> str:
    item = note.set_index("item")["value"]
    return (f"{item['inspections_in_the_state_that_year']} of the "
            f"{item['inspections_in_the_state_all_years']} were in FY{item['fiscal_year']} alone")


def draw_chart(table: pd.DataFrame, groups: pd.DataFrame, first_fy: int, last_fy: int,
               note: pd.DataFrame) -> None:
    noted_state = note.set_index("item")["value"]["state"]
    rows, labels = [], []
    for program in (FEDERAL, STATE_PLAN):
        part = table[table["program"] == program]
        drawn = part[part["rate_drawn"]].sort_values("rate_per_1000_establishment_years", ascending=False)
        rest = part[~part["rate_drawn"]].sort_values(["inspections", "state"], ascending=[False, True])
        rows.append(("header", program, None))
        rows += [("state", program, r) for _, r in pd.concat([drawn, rest]).iterrows()]
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 13.5), sharey=True,
                                      gridspec_kw={"width_ratios": [1, 1.25]})
    y_positions = []
    max_count = table["inspections"].max()
    max_rate = table["rate_per_1000_establishment_years"].max()
    for y, (kind, program, row) in enumerate(rows):
        if kind == "header":
            group = groups[groups["program"] == program].iloc[0]
            left.text(max_count * 0.015, y,
                      {FEDERAL: "Federal OSHA covers private employers",
                       STATE_PLAN: "A State Plan covers private employers"}[program],
                      fontsize=10, fontweight="bold", color=COLOUR[program], va="center")
            right.text(0.0, y, f"group: {group['inspections']:,} inspections, "
                               f"{group['rate_per_1000_establishment_years']:.2f} per 1,000",
                       fontsize=9, color=COLOUR[program], va="center")
            labels.append("")
        else:
            left.barh(y, row["inspections"], color=COLOUR[program], height=0.62)
            left.text(row["inspections"] + max_count * 0.015, y, f"{row['inspections']:,}",
                      va="center", fontsize=8)
            if row["rate_drawn"]:
                right.plot([0, row["rate_per_1000_establishment_years"]], [y, y],
                           color=COLOUR[program], linewidth=1, alpha=0.5)
                right.plot(row["rate_per_1000_establishment_years"], y, "o", color=COLOUR[program],
                           markersize=5.5)
                label = f"{row['rate_per_1000_establishment_years']:.2f}"
                if row["state"] == noted_state:
                    label += f"   {one_state_year_text(note)}"
                right.text(row["rate_per_1000_establishment_years"] + max_rate * 0.015, y, label,
                           va="center", fontsize=8)
            else:
                right.text(0.0, y, f"fewer than {stats.MIN_CELL}: no rate", va="center",
                           fontsize=7.5, color="#777777")
            labels.append(row["state"])
        y_positions.append(y)
    left.set_yticks(y_positions)
    left.set_yticklabels(labels, fontsize=8.5)
    left.set_ylim(len(rows) - 0.4, -0.8)
    left.set_xlim(0, max_count * 1.15)
    right.set_xlim(0, max_rate * 1.5)
    right.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5))
    left.set_title(f"Inspections, FY{first_fy} to FY{last_fy}", fontsize=10.5, loc="left")
    right.set_title("Inspections per 1,000 establishment-years", fontsize=10.5, loc="left")
    for ax in (left, right):
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    fig.suptitle("Stage 4: convenience-store inspections by state, counts beside rates",
                 fontsize=13, x=0.01, ha="left")
    fig.text(0.01, 0.008,
             f"Inspections of private employers that took place, fiscal years {first_fy} to {last_fy} pooled, "
             "by state of the site.\nEstablishment-years: BLS QCEW private establishments in the "
             "convenience-store codes, calendar-year averages summed over the same years (Derived).\n"
             "The two groups are not comparable: they are different programs. Sources: OSHA inspection "
             "table (DOL Open Data Portal); BLS QCEW.",
             fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.045, 1, 0.965))
    save_chart(fig, CHARTS / "stage4_rates_by_state.png")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="pull again")
    args = parser.parse_args()

    inspections = analysis.inspections(args.refresh)
    den, files = analysis.denominators(args.refresh)
    grid, missing = state_year_grid(inspections, den, files)

    # The check: every state-year has a denominator or is listed as missing, never both.
    with_denominator = grid["no_denominator_because"] == ""
    assert with_denominator.sum() + len(missing) == len(grid)
    assert grid.loc[with_denominator, "establishments"].notna().all()
    assert not grid.duplicated(["state", "fiscal_year"]).any()

    table = pooled_rates(grid, inspections)
    groups = group_rates(table)
    first_fy = int(grid.loc[with_denominator, "fiscal_year"].min())
    last_fy = int(grid.loc[with_denominator, "fiscal_year"].max())

    DERIVED.mkdir(parents=True, exist_ok=True)
    files.to_csv(DERIVED / "stage4_denominator_files.csv", index=False)
    den.drop(columns=["national_row"]).sort_values(["state", "fiscal_year"]).to_csv(
        DERIVED / "stage4_establishments_by_state_year.csv", index=False)
    missing.to_csv(DERIVED / "stage4_missing_denominators.csv", index=False)
    table.to_csv(DERIVED / "stage4_rates_by_state.csv", index=False)
    groups.to_csv(DERIVED / "stage4_rates_by_program.csv", index=False)
    note = one_state_year(inspections, first_fy, last_fy)
    note.to_csv(DERIVED / "stage4_one_state_year.csv", index=False)
    draw_chart(table, groups, first_fy, last_fy, note)

    not_private = int((~inspections["private_employer"]).sum())
    print(f"stage 4: check passed, {len(grid):,} state-years: {int(with_denominator.sum()):,} with a "
          f"denominator, {len(missing):,} listed as missing")
    print(missing.groupby("no_denominator_because").agg(state_years=("state", "size"),
                                                         inspections=("inspections", "sum")).to_string())
    print(f"stage 4: rates pool FY{first_fy} to FY{last_fy}; {int(table['rate_drawn'].sum())} of "
          f"{len(table)} states have {stats.MIN_CELL} or more inspections and a rate; "
          f"{not_private} inspections of government-owned sites are left out of the rates")
    print(groups.to_string(index=False))
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
