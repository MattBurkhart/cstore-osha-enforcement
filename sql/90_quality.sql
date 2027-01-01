-- Question: does anything in the data break the rules the tables rest on?
--
-- Each check looks for rows that must not exist. `make sql` stops if any check finds one.
-- The checks for repeats and orphans read the raw tables: staging removes a repeat and the
-- model leaves out a citation with no inspection, so neither could be seen later.

SELECT 'an inspection number appears twice' AS check_name,
       count(*) AS rows_found, min(activity_nr)::VARCHAR AS an_example
FROM (SELECT activity_nr FROM raw_inspections GROUP BY activity_nr HAVING count(*) > 1)

UNION ALL
SELECT 'a citation appears twice', count(*), min(activity_nr || ' ' || citation_id)
FROM (SELECT activity_nr, citation_id FROM raw_citations GROUP BY ALL HAVING count(*) > 1)

UNION ALL
SELECT 'a federal inspection number appears twice', count(*), min(activity_nr)::VARCHAR
FROM (SELECT activity_nr FROM raw_federal_inspections GROUP BY activity_nr HAVING count(*) > 1)

UNION ALL
SELECT 'a citation belongs to no inspection', count(*), min(activity_nr)::VARCHAR
FROM raw_citations ANTI JOIN raw_inspections USING (activity_nr)

UNION ALL       -- if the mark were missing from the file, deleted citations would be counted
SELECT 'no citation is marked deleted', count(*), NULL
FROM (SELECT count(*) FILTER (WHERE delete_flag = 'X') AS marked FROM raw_citations)
WHERE marked = 0

UNION ALL
SELECT 'a deletion mark is not one that is known', count(*), min(delete_flag)
FROM raw_citations WHERE delete_flag <> 'X'

UNION ALL
SELECT 'a deleted citation is in the model', count(*), min(c.activity_nr || ' ' || c.citation_id)
FROM fact_citation c
SEMI JOIN raw_citations r
    ON r.activity_nr = c.activity_nr AND r.citation_id = c.citation_id AND r.delete_flag = 'X'

UNION ALL
SELECT 'an industry code is out of scope', count(*), min(industry_code)
FROM fact_inspection WHERE industry_code NOT IN ('445120', '447110', '445131', '457110')

UNION ALL
SELECT 'a citation type is not one that is known', count(*), min(activity_nr || ' ' || citation_id)
FROM fact_citation WHERE citation_type = 'Not recorded'

UNION ALL       -- BLS changed edition in 2022: a year must use one pair of codes, never both
SELECT 'establishments are counted under the wrong codes', count(*), min(state || ' ' || fiscal_year)
FROM fact_establishments
WHERE industry_codes <> CASE WHEN fiscal_year < 2022 THEN '445120+447110' ELSE '445131+457110' END

UNION ALL
SELECT 'two of OSHA''s pages give different totals for a year', count(*), min(fiscal_year)::VARCHAR
FROM (SELECT fiscal_year FROM stg_published_totals
      GROUP BY fiscal_year HAVING count(DISTINCT published) > 1)

UNION ALL       -- records = counted + marked No Inspection + outside the series' years
SELECT 'inspection records that are not accounted for', count(*), NULL
FROM (SELECT (SELECT count(*) FROM raw_inspections)
             - (SELECT count(*) FROM fact_inspection)
             - (SELECT count(*) FROM stg_inspections WHERE NOT took_place)
             - (SELECT count(*) FROM stg_inspections CROSS JOIN settings
                WHERE took_place AND fiscal_year NOT BETWEEN first_fiscal_year AND last_full_fiscal_year)
             AS left_over)
WHERE left_over <> 0

UNION ALL       -- citations = in the model + deleted + on an inspection that is not counted
SELECT 'citations that are not accounted for', count(*), NULL
FROM (SELECT (SELECT count(*) FROM raw_citations)
             - (SELECT count(*) FROM fact_citation)
             - (SELECT count(*) FROM raw_citations WHERE delete_flag = 'X')
             - (SELECT count(*) FROM stg_citations
                SEMI JOIN raw_inspections USING (activity_nr)
                ANTI JOIN fact_inspection USING (activity_nr))
             AS left_over)
WHERE left_over <> 0

UNION ALL
SELECT 'establishments that are not accounted for', count(*), NULL
FROM (SELECT (SELECT sum(annual_avg_estabs) FROM raw_establishments
              WHERE own_code = '5' AND agglvl_code = '58')
             - (SELECT sum(establishments) FROM fact_establishments) AS left_over)
WHERE left_over <> 0;
