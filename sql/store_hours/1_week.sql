SELECT
  dayname(opened_on) AS day,
  count(*) FILTER (program = 'federal')
    AS federal,
  count(*) FILTER (program = 'state_plan')
    AS state_plans
FROM fact_inspection
GROUP BY day, isodow(opened_on)
ORDER BY isodow(opened_on);
