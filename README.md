# OSHA enforcement at U.S. convenience stores

**The question.** How has OSHA enforcement at U.S. convenience stores changed over time, in inspections and in what those inspections found?

**The finding.** For federal OSHA, the share of inspections ending in a citation fell from 64.7% (77 of 119) in FY2004 to FY2007 to 41.0% (82 of 200) in FY2020 to FY2023, and the fall holds in all 14 ways of counting that were tried. For State Plans the figures are 64.2% (316 of 492) and 56.5% (270 of 478), but the change is not settled: it holds in 7 of the 14. For FY2024 to FY2026 it is not settled in either program.

**The measure.** The share records how inspections ended. It is not a compliance rate for stores, and an inspection is not a violation. Shares are pooled over four-year periods, for each program separately.

![Share of convenience-store inspections with at least one citation, by fiscal year, federal OSHA and State Plans](charts/stage6_citation_share.png)

The wide bands are the four-year periods. Read them first: a point is a single year and rests on few inspections. The intervals, the 14 checks and the limits are in the [full results](docs/results.md).

## What it does not say

- **It is not a compliance rate.** OSHA does not inspect a sample of stores. Most of these inspections followed a complaint, a referral, or a fatality or catastrophe, so the share depends on which stores are inspected and why.
- **It does not say why the share fell.** A change in the recorded types of inspection does not explain it. For State Plans, a change in the scope of inspections may account for much of it. No other cause was tested.
- **It does not compare the two programs.** "State Plans" is 22 programs counted as one, and each classifies citations under its own rules.
- **The latest year can still change.** FY2026 is provisional and covers part of a year.

## What this shows

| Skill | What was done | Where |
|---|---|---|
| SQL (DuckDB) | 13 published tables rebuilt from the raw files and compared cell by cell | [`sql/`](sql/), [each query and its result](docs/data_model.md#the-queries) |
| Data modeling | A star: inspections, citations and establishments around state, year and standard, with declared keys | [`sql/20_model.sql`](sql/20_model.sql) |
| Python (pandas, Matplotlib) | The first route to the same tables, and every chart | [`pipeline/`](pipeline/), [`scripts/`](scripts/) |
| Data quality | 16 checks that must find nothing, each tested with a planted error | [`sql/90_quality.sql`](sql/90_quality.sql), [`sql/91_quality_waits.sql`](sql/91_quality_waits.sql), [`tests/`](tests/) |
| Reconciliation | Federal inspections in all industries, within 1% of OSHA's published total in each of the 8 years compared | [`sql/38_reconciliation.sql`](sql/38_reconciliation.sql) |
| Statistics | A 95% interval on each period's share and each difference, and the finding counted 14 ways | [`pipeline/stats.py`](pipeline/stats.py), [the checks](docs/results.md#does-the-fall-hold-under-other-ways-of-counting) |
| Dashboard (Tableau) | "Store Hours": six SQL queries and what each one returns | [The dashboard](https://public.tableau.com/app/profile/matt.burkhart/viz/StoreHours/StoreHours), [its queries](sql/store_hours/) |

An earlier version of this project counted supermarkets by mistake. [What was wrong with it](docs/results.md#4-what-changed-and-why) is written down.

## The dashboard

[**Store Hours**](https://public.tableau.com/app/profile/matt.burkhart/viz/StoreHours/StoreHours) shows six SQL queries and what each one returns. They are the files in [`sql/store_hours/`](sql/store_hours/), word for word, and `make sql` compares what they return with tables made in Python.

One gives the median wait from the opening of an inspection to its first citation: 30 days in FY2004 to FY2007 and 63.5 in FY2020 to FY2023 for federal OSHA, 33 and 57 for State Plans. The rise does not hold for State Plan referrals, California or Washington. The wait covers cited inspections only, and it does not say why it grew. [Every cut, check and limit](docs/results.md#how-long-the-first-citation-takes).

## The finding in SQL

This is [`sql/30_share_by_period.sql`](sql/30_share_by_period.sql), in full. It gives the shares above, with a 95% Wilson interval.

```sql
WITH cited AS (
    SELECT DISTINCT activity_nr FROM fact_citation
),
counts AS (
    SELECT i.program, y.period, y.period_includes_provisional_year,
           count(*)             AS n,
           count(c.activity_nr) AS k,
           k / n                AS p
    FROM fact_inspection i
    JOIN dim_year y USING (fiscal_year)
    LEFT JOIN cited c USING (activity_nr)
    WHERE i.citations_had_time
    GROUP BY ALL
),
wilson AS (
    SELECT *, n >= fewest_inspections_for_a_share AS share_drawn,
           (p + z*z / (2*n)) / (1 + z*z / n)                         AS center,
           z * sqrt(p*(1 - p) / n + z*z / (4*n*n)) / (1 + z*z / n)   AS half_width
    FROM counts CROSS JOIN settings
)
SELECT program, period,
       n AS inspections,
       k AS with_a_citation,
       share_drawn,
       CASE WHEN share_drawn THEN round(100 * k / n, 1) END                             AS share_pct,
       CASE WHEN share_drawn THEN round(100 * greatest(center - half_width, 0), 1) END  AS interval_low_pct,
       CASE WHEN share_drawn THEN round(100 * least(center + half_width, 1), 1) END     AS interval_high_pct,
       period_includes_provisional_year AS includes_provisional_year
FROM wilson
ORDER BY program, period;
```

## The data model

```mermaid
erDiagram
    fact_inspection ||--o{ fact_citation : "activity_nr"
    dim_standard ||--o{ fact_citation : "standard"
    dim_year ||--o{ fact_establishments : "fiscal_year"
    dim_state ||--o{ fact_establishments : "state"
    dim_year ||--o{ fact_inspection : "fiscal_year"
    dim_state ||--o{ fact_inspection : "state"
```

[Every table, column and query](docs/data_model.md) is on one page.

## How to check it

You need Python 3.12 and `make`. No API key is needed, and the network is used only to install the pinned packages.

```bash
make verify
```

It rebuilds the tables and charts from the committed raw files, runs the SQL, runs the tests, and compares every output with a [list of hashes](docs/output_hashes.csv). GitHub [runs the same command](.github/workflows/verify.yml) on Linux on every push. `make sql` runs the SQL alone.

## How it was built

I'm Matt Burkhart. I chose the question, set the rules and made every decision. AI coding agents wrote the code to my briefs, and a separate model reviewed the result blind: it overturned a headline that had already been approved. [How it was built](docs/how_it_was_built.md) has the details.

**More:** [full results](docs/results.md) · [sources](docs/sources.md) · [every figure and its grade](docs/figures.md)
