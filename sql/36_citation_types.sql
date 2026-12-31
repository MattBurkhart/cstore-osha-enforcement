-- Question: how serious were the citations, as each program recorded them?
--
-- Reproduces data/derived/stage6_citation_types.csv.
-- Each program classifies under its own rules, so this is not a comparison of stores.

SELECT
    i.program,
    c.citation_type               AS type,
    count(*)                      AS citations,
    count(DISTINCT c.activity_nr) AS inspections,
    round(100 * count(*) / sum(count(*)) OVER (PARTITION BY i.program), 1) AS share_of_citations_pct
FROM fact_citation c
JOIN fact_inspection i USING (activity_nr)
WHERE i.citations_had_time
GROUP BY i.program, c.citation_type
ORDER BY i.program,
         list_position(['Serious', 'Other-than-serious', 'Repeat', 'Willful', 'Unclassified', 'Not recorded'], type);
