SELECT
  median(days)
    FILTER (period = 'FY2020-FY2023')
  - median(days)
    FILTER (period = 'FY2004-FY2007')
    AS longer_by_days
FROM waits
JOIN dim_year USING (fiscal_year)
WHERE program = 'federal';
