-- Question: does any wait break the rules its tables rest on?
--
-- Each check looks for rows that must not exist, as in 90_quality.sql.

SELECT 'a wait is negative' AS check_name,
       count(*) AS rows_found, min(activity_nr)::VARCHAR AS an_example
FROM waits WHERE days < 0

UNION ALL
SELECT 'a wait has no type of inspection', count(*), min(activity_nr)::VARCHAR
FROM waits WHERE insp_type IS NULL;
