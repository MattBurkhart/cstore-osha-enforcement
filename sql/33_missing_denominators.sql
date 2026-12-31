-- Question: which states and years have no count of establishments, and why?
--
-- Reproduces data/derived/stage4_missing_denominators.csv.
-- Every state and year that the rates cannot use, with the inspections it holds.

WITH inspected AS (
    SELECT state, fiscal_year, count(*) AS inspections
    FROM fact_inspection
    WHERE is_private_employer
    GROUP BY ALL
)
SELECT
    s.state,
    y.fiscal_year,
    coalesce(i.inspections, 0) AS inspections,
    CASE
        WHEN s.fips IS NULL
            THEN 'area is not in the BLS files'
        WHEN y.fiscal_year NOT IN (SELECT fiscal_year FROM fact_establishments)
            THEN 'BLS has no file for ' || y.fiscal_year || ' at this address (HTTP 404)'
        ELSE 'state has no row in the BLS file'
    END AS no_denominator_because
FROM dim_state s
CROSS JOIN dim_year y
ANTI JOIN fact_establishments e ON e.state = s.state AND e.fiscal_year = y.fiscal_year
LEFT JOIN inspected i ON i.state = s.state AND i.fiscal_year = y.fiscal_year
ORDER BY s.state, y.fiscal_year;
