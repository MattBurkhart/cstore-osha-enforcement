-- waits: one row per cited inspection
SELECT
  period,
  median(days)
    FILTER (WHERE program = 'federal')
    AS federal,
  median(days)
    FILTER (WHERE program = 'state_plan')
    AS state_plans
FROM waits
JOIN dim_year USING (fiscal_year)
GROUP BY period
ORDER BY period;
