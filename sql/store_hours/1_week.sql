SELECT
  dayname(opened_on) AS day,
  count(*) FILTER (WHERE program = 'federal')
    AS federal,
  count(*) FILTER (WHERE program = 'state_plan')
    AS state_plans
FROM fact_inspection
GROUP BY day, isodow(opened_on)
ORDER BY isodow(opened_on);
