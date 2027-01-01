-- Question: how do the federal-OSHA states and the State Plan states compare, as two groups?
--
-- Reproduces data/derived/stage4_rates_by_program.csv.
-- A state is grouped by the program that covers its private employers. The two groups
-- are different programs, so a gap between them is not a gap between stores.

WITH by_state AS (
    SELECT s.private_sector_program AS program,
           s.state,
           (SELECT sum(e.establishments) FROM fact_establishments e WHERE e.state = s.state)
               AS establishment_years,
           (SELECT count(*)
            FROM fact_inspection i
            SEMI JOIN fact_establishments e USING (state, fiscal_year)
            WHERE i.state = s.state AND i.is_private_employer)
               AS inspections
    FROM dim_state s
    WHERE s.state IN (SELECT state FROM fact_establishments)
)
SELECT
    program,
    count(*)                                                       AS states,
    count(*) FILTER (WHERE inspections >= fewest_inspections_for_a_share) AS states_with_a_rate,
    sum(inspections)                                               AS inspections,
    sum(establishment_years)                                       AS establishment_years,
    round(1000 * sum(inspections) / sum(establishment_years), 2)   AS rate_per_1000_establishment_years
FROM by_state CROSS JOIN settings
GROUP BY program
ORDER BY program;
