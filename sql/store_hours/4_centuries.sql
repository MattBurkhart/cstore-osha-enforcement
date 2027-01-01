WITH visits AS (
  SELECT state, fiscal_year, count(*) AS n
  FROM fact_inspection
  WHERE is_private_employer
  GROUP BY state, fiscal_year
)
SELECT
  state,
  round(sum(establishments) / sum(n))
    AS store_years_per_visit
FROM fact_establishments
LEFT JOIN visits USING (state, fiscal_year)
GROUP BY state
HAVING sum(n) >= 20
ORDER BY store_years_per_visit, state;
