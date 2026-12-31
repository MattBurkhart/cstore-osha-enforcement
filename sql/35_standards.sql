-- Question: which ten standards are cited most often, in each program?
--
-- Reproduces data/derived/stage6_standards.csv.
-- Ranks citations that use the federal numbering. A state's own code cannot be placed on
-- the same scale, so the State Plan list leaves those out. A tie goes to the lower section.

SELECT
    i.program,
    rank() OVER (PARTITION BY i.program ORDER BY count(*) DESC, s.section) AS rank,
    s.section,
    s.title,
    count(*)                      AS citations,
    count(DISTINCT c.activity_nr) AS inspections
FROM fact_citation c
JOIN fact_inspection i USING (activity_nr)
JOIN dim_standard s USING (standard)
WHERE i.citations_had_time
  AND s.section IS NOT NULL
GROUP BY i.program, s.section, s.title
QUALIFY rank <= 10
ORDER BY i.program, rank;
