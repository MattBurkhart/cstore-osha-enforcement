-- Question: how has the number of inspections changed from year to year, in each program?
--
-- Reproduces data/derived/stage5_trend.csv.
-- Inspections of private employers, by the office that ran them. The rate divides by the
-- establishments in the states where the program covers private employers.

WITH inspected AS (
    SELECT i.program, i.fiscal_year,
           count(*)                                               AS inspections,
           count(*) FILTER (WHERE i.program <> s.private_sector_program) AS in_the_other_programs_states
    FROM fact_inspection i
    JOIN dim_state s USING (state)
    WHERE i.is_private_employer
    GROUP BY ALL
),
establishments AS (
    SELECT s.private_sector_program  AS program, e.fiscal_year,
           sum(e.establishments)     AS establishments,
           any_value(industry_codes) AS industry_codes
    FROM fact_establishments e
    JOIN dim_state s USING (state)
    GROUP BY ALL
),
programs AS (
    SELECT DISTINCT program FROM fact_inspection
)
SELECT
    program,
    y.fiscal_year,
    coalesce(i.inspections, 0)                  AS inspections,
    coalesce(i.in_the_other_programs_states, 0) AS of_which_in_the_other_programs_states,
    e.establishments,
    e.industry_codes                            AS bls_codes,
    e.establishments IS NOT NULL
        AND coalesce(i.inspections, 0) >= fewest_inspections_for_a_share AS rate_drawn,
    CASE WHEN rate_drawn
         THEN round(1000 * i.inspections / e.establishments, 3) END      AS rate_per_1000_establishments,
    y.is_provisional                            AS provisional,
    y.is_pandemic_year                          AS pandemic_year
FROM programs
CROSS JOIN dim_year y
CROSS JOIN settings
LEFT JOIN inspected i USING (program, fiscal_year)
LEFT JOIN establishments e USING (program, fiscal_year)
ORDER BY program, fiscal_year;
