-- Question: how far is each recent period from the first period, and from the peak?
--
-- Reproduces data/derived/stage6_citation_share_differences.csv.
-- Each of the last two periods is set against each of the first two. The second period
-- is called the peak only where it holds the program's highest share. The interval on a
-- difference is Newcombe's, built from the two Wilson intervals.

WITH counts AS (
    SELECT program, period, count(*) AS n, count(*) FILTER (WHERE has_citation) AS k
    FROM inspections_in_share
    GROUP BY ALL
),
shares AS (
    SELECT program, period, n, k,
           n >= fewest_inspections_for_a_share                     AS drawn,
           CASE WHEN drawn THEN k / n END                          AS p,
           CASE WHEN drawn THEN wilson_low(k, n, z) END            AS low,
           CASE WHEN drawn THEN wilson_high(k, n, z) END           AS high,
           CASE WHEN drawn THEN round(100 * k / n, 1) END          AS share_pct,
           row_number() OVER (PARTITION BY program ORDER BY period)      AS from_start,
           row_number() OVER (PARTITION BY program ORDER BY period DESC) AS from_end
    FROM counts CROSS JOIN settings
),
ranked AS (
    SELECT *, max(share_pct) OVER (PARTITION BY program) AS highest_pct
    FROM shares
),
pairs AS (
    SELECT a.program,
           a.period AS from_period, a.n AS n_from, a.k AS k_from, a.share_pct AS pct_from,
           b.period AS to_period,   b.n AS n_to,   b.k AS k_to,   b.share_pct AS pct_to,
           CASE WHEN a.from_start = 1 THEN 'first period'
                WHEN a.share_pct = a.highest_pct THEN 'peak'
                ELSE 'second period' END                                  AS from_period_is,
           a.drawn AND b.drawn                                            AS drawn,
           b.p - a.p                                                      AS d,
           d - sqrt((b.p - b.low) ** 2 + (a.high - a.p) ** 2)             AS d_low,
           d + sqrt((b.high - b.p) ** 2 + (a.p - a.low) ** 2)             AS d_high,
           round(100 * a.low, 1) <= round(100 * b.high, 1)
               AND round(100 * b.low, 1) <= round(100 * a.high, 1)        AS overlap
    FROM ranked a
    JOIN ranked b ON b.program = a.program AND a.from_start <= 2 AND b.from_end <= 2
)
SELECT
    program, from_period, from_period_is, to_period,
    n_from   AS inspections_from,
    k_from   AS with_a_citation_from,
    pct_from AS share_from_pct,
    n_to     AS inspections_to,
    k_to     AS with_a_citation_to,
    pct_to   AS share_to_pct,
    drawn    AS difference_drawn,
    round(100 * d, 1)       AS difference_points,
    round(100 * d_low, 1)   AS interval_low_points,
    round(100 * d_high, 1)  AS interval_high_points,
    d_low > 0 OR d_high < 0 AS interval_excludes_zero,
    overlap                 AS the_two_periods_intervals_overlap,
    to_period IN (SELECT period FROM dim_year WHERE is_provisional) AS includes_provisional_year
FROM pairs
ORDER BY program, from_period, to_period;
