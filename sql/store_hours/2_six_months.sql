WITH first_citation AS (
  SELECT activity_nr,
         min(issued_on) AS cited_on
  FROM fact_citation
  GROUP BY activity_nr
)
SELECT
  program,
  count(*) AS cited,
  median(cited_on - opened_on) AS median_days,
  max(cited_on - opened_on) AS longest
FROM fact_inspection
JOIN first_citation USING (activity_nr)
GROUP BY program
ORDER BY program;
