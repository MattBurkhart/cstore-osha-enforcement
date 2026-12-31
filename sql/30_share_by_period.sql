-- Question: what share of inspections ended in at least one citation, in each four-year period?
--
-- The finding. Reproduces data/derived/stage6_citation_share_by_period.csv, all but its
-- column passes_nchs_proportion_standard, which needs a different interval.
-- The interval here is Wilson's, at 95%. The two programs are never added together.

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
