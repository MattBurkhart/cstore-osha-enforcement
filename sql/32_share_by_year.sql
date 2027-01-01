-- Question: what share of inspections ended in at least one citation, in each fiscal year?
--
-- Reproduces data/derived/stage6_citation_share_by_year.csv, all but its column
-- passes_nchs_proportion_standard (39_small_numbers.sql has it).
-- Starts from the full list of years, so a year with no inspection would still have a row.
-- A year with fewer than 20 inspections shows its count and no share.

WITH counts AS (
    SELECT program, fiscal_year, count(*) AS n, count(*) FILTER (WHERE has_citation) AS k
    FROM inspections_in_share
    GROUP BY ALL
),
programs AS (
    SELECT DISTINCT program FROM fact_inspection
)
SELECT
    program,
    y.fiscal_year,
    n AS inspections,
    k AS with_a_citation,
    n >= fewest_inspections_for_a_share AS share_drawn,
    CASE WHEN share_drawn THEN round(100 * k / n, 1) END                  AS share_pct,
    CASE WHEN share_drawn THEN round(100 * wilson_low(k, n, z), 1) END    AS interval_low_pct,
    CASE WHEN share_drawn THEN round(100 * wilson_high(k, n, z), 1) END   AS interval_high_pct,
    y.is_provisional AS provisional
FROM programs
CROSS JOIN dim_year y
CROSS JOIN settings
LEFT JOIN counts USING (program, fiscal_year)
ORDER BY program, fiscal_year;
