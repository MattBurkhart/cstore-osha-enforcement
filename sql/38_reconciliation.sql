-- Question: does the federal count agree with the totals OSHA publishes?
--
-- Reproduces data/derived/stage3_reconciliation.csv.
-- Counts federal inspections in every industry and sets them beside the totals read from
-- OSHA's own pages. The count without No Inspection records is the one that is judged.

WITH computed AS (
    SELECT fiscal_year,
           count(*) FILTER (WHERE took_place)     AS computed,
           count(*) FILTER (WHERE NOT took_place) AS no_inspection_rows,
           count(*)                         AS all_federal_rows
    FROM stg_federal_inspections
    GROUP BY fiscal_year
),
published AS (
    SELECT DISTINCT fiscal_year, published      -- several pages repeat the same year
    FROM stg_published_totals
)
SELECT
    fiscal_year,
    p.published,
    computed,
    computed - p.published                               AS difference_rows,
    round(100 * difference_rows / p.published, 2)        AS difference_pct,
    abs(difference_rows) <= reconciliation_tolerance * p.published AS within_tolerance,
    no_inspection_rows,
    all_federal_rows,
    all_federal_rows - p.published                       AS all_rows_difference_rows,
    round(100 * all_rows_difference_rows / p.published, 2) AS all_rows_difference_pct,
    e.published                                          AS published_elsewhere,
    computed - e.published                               AS difference_from_elsewhere_rows
FROM computed
JOIN published p USING (fiscal_year)
LEFT JOIN stg_published_elsewhere e USING (fiscal_year)
CROSS JOIN settings
ORDER BY fiscal_year;
