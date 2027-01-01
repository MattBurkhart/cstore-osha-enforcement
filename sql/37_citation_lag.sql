-- Question: how many days pass between opening an inspection and its first citation?
--
-- Reproduces data/derived/stage6_citation_lag.csv. The basis of the 210-day rule.
-- Uses every inspection with a citation, recent ones included. The median and the
-- percentile are cut to whole days, not rounded.

WITH first_citation AS (
    SELECT i.program, i.activity_nr, min(c.issued_on) - i.opened_on AS days
    FROM fact_citation c
    JOIN fact_inspection i USING (activity_nr)
    GROUP BY i.program, i.activity_nr, i.opened_on
)
SELECT
    program,
    count(*)                                     AS inspections_with_a_citation,
    floor(median(days))::INTEGER                 AS median_days,
    floor(quantile_cont(days, 0.95))::INTEGER    AS days_95th_percentile,
    max(days)                                    AS longest_days,
    round(100 * count(*) FILTER (WHERE days <= 180) / count(*), 1) AS within_180_days_pct,
    round(100 * count(*) FILTER (WHERE days <= 210) / count(*), 1) AS within_210_days_pct
FROM first_citation
GROUP BY program
ORDER BY program;
