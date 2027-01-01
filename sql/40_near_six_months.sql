-- Question: how many first citations come just before six months, and in the days before those?
--
-- Reproduces data/derived/stage7_wait_near_six_months.csv. Two windows of 18 days each,
-- counted from the opening of the inspection. Days 167 to 184 end at about six months.

SELECT
    program,
    count(*)                                   AS cited_inspections,
    count(*) FILTER (WHERE days BETWEEN 149 AND 166) AS first_citations_in_days_149_to_166,
    count(*) FILTER (WHERE days BETWEEN 167 AND 184) AS first_citations_in_days_167_to_184
FROM waits
GROUP BY program
ORDER BY program;
