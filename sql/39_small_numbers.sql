-- Question: which shares would pass the stricter rule for small numbers that NCHS uses?
--
-- Reproduces the column passes_nchs_proportion_standard, which queries 30 and 32 leave out.
-- The rule (National Center for Health Statistics, 2017): at least 30 inspections, and a
-- 95% Clopper-Pearson interval that is under 0.30 wide and, if over 0.05 wide, no wider
-- than 130% of the share.
--
-- That interval has no formula in plain arithmetic. Each end is the rate at which a result
-- at least this far away has a chance of 2.5%. The query finds it by halving the range from
-- 0 to 1 until it closes on the rate.

WITH RECURSIVE cells AS (
    SELECT 'stage6_citation_share_by_period' AS published_table, program, period AS years,
           count(*) AS n, count(*) FILTER (WHERE has_citation) AS k
    FROM inspections_in_share GROUP BY ALL
    UNION ALL
    SELECT 'stage6_citation_share_by_year', program, fiscal_year::VARCHAR,
           count(*), count(*) FILTER (WHERE has_citation)
    FROM inspections_in_share GROUP BY ALL
),
ends AS (       -- the chance of `at_most` citations or fewer falls as the rate rises
    SELECT *, 'high' AS which_end, k     AS at_most, 0.025 AS chance FROM cells
    UNION ALL
    SELECT *, 'low',               k - 1,            0.975           FROM cells
),
halving AS (
    SELECT *, 0::DOUBLE AS low, 1::DOUBLE AS high, 0 AS step FROM ends
    UNION ALL
    SELECT * EXCLUDE (low, high, step, middle, tail),
           CASE WHEN tail > chance THEN middle ELSE low END,
           CASE WHEN tail > chance THEN high ELSE middle END,
           step + 1
    FROM (
        SELECT *, (low + high) / 2 AS middle,
               list_sum(list_transform(range(0, at_most + 1), lambda i:      -- the binomial, term by term
                   exp(lgamma(n + 1) - lgamma(i + 1) - lgamma(n - i + 1)
                       + i * ln((low + high) / 2) + (n - i) * ln(1 - (low + high) / 2)))) AS tail
        FROM halving
        WHERE step < 45
    )
),
intervals AS (
    SELECT published_table, program, years, n, k,
           max((low + high) / 2) FILTER (WHERE which_end = 'high')
               - max((low + high) / 2) FILTER (WHERE which_end = 'low') AS width
    FROM halving
    WHERE step = 45
    GROUP BY ALL
)
SELECT
    published_table, program, years,
    n AS inspections,
    k AS with_a_citation,
    n >= 30 AND width < 0.30 AND (width <= 0.05 OR (k > 0 AND width / (k / n) <= 1.30))
        AS passes_nchs_proportion_standard
FROM intervals
ORDER BY published_table, program, years;
