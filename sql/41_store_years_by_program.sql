-- Question: how many store-years are there for each inspection, in the states of each program?
--
-- Reproduces the two rows by program of data/derived/stage7_store_years.csv. A store-year is
-- one private establishment in one year. The program is the one that covers private
-- employers in the state, and every state with a count is in, however few its inspections.

WITH visits AS (
    SELECT state, fiscal_year, count(*) AS n
    FROM fact_inspection
    WHERE is_private_employer
    GROUP BY state, fiscal_year
)
SELECT
    s.private_sector_program                               AS program,
    'FY' || min(fiscal_year) || '-FY' || max(fiscal_year)  AS years,
    sum(n)                                                 AS inspections,
    sum(establishments)                                    AS establishment_years,
    round(sum(establishments) / sum(n))::INTEGER           AS store_years_per_inspection
FROM fact_establishments
JOIN dim_state s USING (state)
LEFT JOIN visits USING (state, fiscal_year)
GROUP BY s.private_sector_program
ORDER BY program;
