-- Question: how many inspections were there per 1,000 establishments, in each state?
--
-- Reproduces data/derived/stage4_rates_by_state.csv.
-- Private employers only, in the years that have a BLS count, pooled within each state.
-- A state with fewer than 20 inspections shows its count and no rate.

WITH establishments AS (
    SELECT state,
           min(fiscal_year)    AS first_fiscal_year,
           max(fiscal_year)    AS last_fiscal_year,
           sum(establishments) AS establishment_years
    FROM fact_establishments
    GROUP BY state
),
inspected AS (
    SELECT state,
           count(*)                                AS inspections,
           count(*) FILTER (WHERE program = 'federal')    AS by_federal_offices,
           count(*) FILTER (WHERE program = 'state_plan') AS by_state_plan_offices
    FROM fact_inspection
    SEMI JOIN fact_establishments USING (state, fiscal_year)
    WHERE is_private_employer
    GROUP BY state
)
SELECT
    state, e.first_fiscal_year, e.last_fiscal_year,
    coalesce(inspections, 0)           AS inspections,
    establishment_years,
    s.private_sector_program           AS program,
    coalesce(by_federal_offices, 0)    AS by_federal_offices,
    coalesce(by_state_plan_offices, 0) AS by_state_plan_offices,
    coalesce(inspections, 0) >= fewest_inspections_for_a_share AS rate_drawn,
    CASE WHEN rate_drawn
         THEN round(1000 * i.inspections / establishment_years, 2) END AS rate_per_1000_establishment_years
FROM establishments e
JOIN dim_state s USING (state)
LEFT JOIN inspected i USING (state)
CROSS JOIN settings
ORDER BY program, rate_per_1000_establishment_years DESC NULLS LAST, inspections DESC, state;
