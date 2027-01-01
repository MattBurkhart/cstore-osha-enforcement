# The data model and the queries

*Written by `scripts/data_model.py` from the SQL files and what they return. Do not edit by hand.*

The SQL in [`sql/`](../sql/) is a second route from the raw files to the published tables. It runs in
DuckDB, inside Python, with no server. `make sql` runs it and stops if one cell differs from the table
the Python pipeline published.

Equal tables show that the two routes agree. Both read the same raw files and follow the same rules, so
this does not test the rules themselves.

## The model

```mermaid
erDiagram
    fact_inspection ||--o{ fact_citation : "activity_nr"
    dim_standard ||--o{ fact_citation : "standard"
    dim_year ||--o{ fact_establishments : "fiscal_year"
    dim_state ||--o{ fact_establishments : "state"
    dim_year ||--o{ fact_inspection : "fiscal_year"
    dim_state ||--o{ fact_inspection : "state"
    dim_standard {
        varchar standard PK
        varchar section
        varchar title
    }
    dim_state {
        varchar state PK
        varchar fips
        varchar private_sector_program
    }
    dim_year {
        integer fiscal_year PK
        varchar period
        boolean is_provisional
        boolean period_includes_provisional_year
        boolean is_pandemic_year
    }
    fact_citation {
        bigint activity_nr PK, FK
        varchar citation_id PK
        varchar standard FK
        varchar citation_type
        date issued_on
    }
    fact_establishments {
        varchar state PK, FK
        integer fiscal_year PK, FK
        integer establishments
        varchar industry_codes
    }
    fact_inspection {
        bigint activity_nr PK
        integer fiscal_year FK
        varchar state FK
        varchar program
        varchar industry_code
        boolean is_private_employer
        date opened_on
        boolean citations_had_time
    }
```

| Table | Grain | Rows |
|---|---|---|
| `dim_year` | One row per fiscal year in the series, with the four-year period it belongs to. | 23 |
| `dim_state` | One row per state or territory. | 55 |
| `dim_standard` | One row per standard as cited, with its section of 29 CFR where the citation uses the federal numbering: '19101200 E01' is 1910.1200. | 1,518 |
| `fact_inspection` | One row per inspection that took place in the series' fiscal years. | 3,657 |
| `fact_citation` | One row per citation on an inspection in the model. | 6,803 |
| `fact_establishments` | One row per state and year with a BLS count: private establishments under the convenience-store codes. | 636 |
| `inspections_in_share` | One row per inspection that counts toward a share, and whether it ended in a citation. | 3,581 |
| `waits` | One row per cited inspection, recent ones included, and its wait in days. | 2,227 |

`fact_inspection.program` is the office that ran the inspection. `dim_state.private_sector_program` is
the program that covers private employers in the state. They differ for a few inspections: federal
OSHA keeps some private-sector work in State Plan states. Those rows were not checked one by one.

Three files build it: [`00_load.sql`](../sql/00_load.sql) reads the raw files with every type stated,
[`10_staging.sql`](../sql/10_staging.sql) applies the rules, and [`20_model.sql`](../sql/20_model.sql)
makes the tables above.

## The queries

Each result is written to `data/sql/` and compared with its published table.

| Query | Question | Result | Published table |
|---|---|---|---|
| [`30_share_by_period`](../sql/30_share_by_period.sql) | What share of inspections ended in at least one citation, in each four-year period? | federal OSHA: 64.7% in FY2004-FY2007, 41.0% in FY2020-FY2023; State Plans: 64.2% in FY2004-FY2007, 56.5% in FY2020-FY2023 | `stage6_citation_share_by_period.csv` |
| [`31_share_differences`](../sql/31_share_differences.sql) | How far is each recent period from the first period, and from the peak? | 7 of 8 intervals lie wholly below zero | `stage6_citation_share_differences.csv` |
| [`32_share_by_year`](../sql/32_share_by_year.sql) | What share of inspections ended in at least one citation, in each fiscal year? | 45 of 46 program-years have enough inspections for a share | `stage6_citation_share_by_year.csv` |
| [`33_rates_by_state`](../sql/33_rates_by_state.sql) | How many inspections were there per 1,000 establishments, in each state? | 25 of 53 states have enough inspections for a rate | `stage4_rates_by_state.csv` |
| [`33_rates_by_program`](../sql/33_rates_by_program.sql) | How do the federal-OSHA states and the State Plan states compare, as two groups? | federal OSHA: 0.56 per 1,000 establishment-years; State Plans: 2.39 per 1,000 establishment-years | `stage4_rates_by_program.csv` |
| [`33_missing_denominators`](../sql/33_missing_denominators.sql) | Which states and years have no count of establishments, and why? | 629 state-years have no count | `stage4_missing_denominators.csv` |
| [`34_trend`](../sql/34_trend.sql) | How has the number of inspections changed from year to year, in each program? | federal OSHA: 18 to 66 a year; State Plans: 87 to 160 a year | `stage5_trend.csv` |
| [`35_standards`](../sql/35_standards.sql) | Which ten standards are cited most often, in each program? | federal OSHA: 1910.1200, Hazard Communication; State Plans: 1910.1200, Hazard Communication | `stage6_standards.csv` |
| [`36_citation_types`](../sql/36_citation_types.sql) | How serious were the citations, as each program recorded them? | federal OSHA: 67.6% serious; State Plans: 34.9% serious | `stage6_citation_types.csv` |
| [`37_citation_lag`](../sql/37_citation_lag.sql) | How many days pass between opening an inspection and its first citation? | federal OSHA: a median of 45 days, 100.0% within 210 days; State Plans: a median of 39 days, 99.8% within 210 days | `stage6_citation_lag.csv` |
| [`38_reconciliation`](../sql/38_reconciliation.sql) | Does the federal count agree with the totals OSHA publishes? | 8 of 8 years within 1%; the largest difference is +0.73%, FY2018 | `stage3_reconciliation.csv` |
| [`39_small_numbers`](../sql/39_small_numbers.sql) | Which shares would pass the stricter rule for small numbers that NCHS uses? | 42 of 58 cells would pass | one column of `stage6_citation_share_by_period.csv` and `stage6_citation_share_by_year.csv` |
| [`40_near_six_months`](../sql/40_near_six_months.sql) | How many first citations come just before six months, and in the days before those? | federal OSHA: 44 in days 167 to 184, 18 in the days before; State Plans: 65 in days 167 to 184, 43 in the days before | `stage7_wait_near_six_months.csv` |
| [`41_store_years_by_program`](../sql/41_store_years_by_program.sql) | How many store-years are there for each inspection, in the states of each program? | federal OSHA: 1,781 store-years for each inspection; State Plans: 419 store-years for each inspection | the rows by program of `stage7_store_years.csv` |
| [`90_quality`](../sql/90_quality.sql) | Does anything in the data break the rules the tables rest on? | 14 checks; none found a row | none: it must find nothing |
| [`91_quality_waits`](../sql/91_quality_waits.sql) | Does any wait break the rules its tables rest on? | 2 checks; none found a row | none: it must find nothing |

### The queries of the Store Hours dashboard

The files in [`sql/store_hours/`](../sql/store_hours/) are the dashboard's queries, word for word. They
return the numbers in the dashboard's own shape, so each is compared with the cells of its table that it
gives. A test holds the hash of each file.

| Query | Question | Result | Python table |
|---|---|---|---|
| [`0_clock`](../sql/store_hours/0_clock.sql) | On which day was each inspection opened? | 3,657 rows, one for each inspection | none: its rows are counted, and no result is written |
| [`1_week`](../sql/store_hours/1_week.sql) | On which weekday do inspections open? | federal OSHA: most on a Thursday, 226; State Plans: most on a Tuesday, 628 | `stage7_weekday.csv` |
| [`2_six_months`](../sql/store_hours/2_six_months.sql) | How long does the first citation take, and what is the longest wait? | federal OSHA: a median of 45 days, the longest 183; State Plans: a median of 39 days, the longest 260 | `stage6_citation_lag.csv` |
| [`3_years`](../sql/store_hours/3_years.sql) | How has the median wait changed from period to period? | federal OSHA: 30 days in FY2004-FY2007, 63.5 in FY2020-FY2023; State Plans: 33 days in FY2004-FY2007, 57 in FY2020-FY2023 | `stage7_wait_by_period.csv` |
| [`4_centuries`](../sql/store_hours/4_centuries.sql) | How many store-years are there for each inspection, in each state? | 25 states, from 52 (PR) to 3,322 (GA) | `stage7_store_years.csv` |
| [`5_checks`](../sql/store_hours/5_checks.sql) | By how many days did the median wait change, for one cut? Run once for each line of `checks.csv`. | 12 changes, from +0.0 to +40.5 days | `stage7_wait_cuts.csv` |

The SQL gives each change in the median wait. Its 95% range, and whether the change holds, are made in
Python only, in `stage7_wait_cuts.csv`.

**Not in the SQL.** The splits by type and by scope of inspection, the fourteen sensitivity checks, the
second measure, and the ranges, the fourteen ways and the counts by length of the wait are in Python only.
