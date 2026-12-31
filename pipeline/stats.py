"""The small-cell threshold and the interval drawn on every share.

Threshold (grade: Sourced convention, Judgment to adopt it here). No rate or
share is drawn for a cell with fewer than 20 inspections; the cell shows its
count instead. The convention is the one the National Center for Health
Statistics applies to death rates, as stated in CDC WONDER's documentation
(wonder.cdc.gov/wonder/help/ucd.html, read 2026-11-21): rates are marked
unreliable when the count is less than 20, because the relative standard error
is then 23 percent or more.

The convention is borrowed. It was written for a count of events (deaths), and
it is applied here to the number of inspections under a share, which is the
denominator. A share drawn on 20 or more inspections can still rest on fewer
than 20 inspections with a citation; the tables carry both counts.

For a share, NCHS has a stricter standard (Parker JD and others, National
Center for Health Statistics data presentation standards for proportions,
Vital Health Stat 2(175), 2017, read 2026-11-21). As read there: a share is
not shown if its denominator is under 30; or if its 95% Clopper-Pearson
interval is 0.30 wide or wider; or if that width is over 0.05 and is more than
130% of the share itself. It was written for sample surveys, where the
denominator is an effective sample size; for a complete count the denominator
is the count. This project keeps the owner's threshold of 20 and draws the
interval on every share, so a reader sees how wide it is.
`meets_nchs_proportion_standard` reports which shares would also pass the
stricter rule, using that rule's own interval (`clopper_pearson`), not the
Wilson interval drawn on the charts. The standard's footnote for a share whose
complement fails is not applied: the column answers for the share only.

Interval (grade: Derived). The Wilson score interval at 95%. Inspections are a
complete count, not a sample, so the interval is not sampling error. It shows
how far a share built on that many inspections could move by chance alone.

Interval on a difference between two shares (grade: Derived). Newcombe's score
method for the difference of two independent proportions, which is built from
the two Wilson intervals, so it is consistent with the interval on each share:

    low  = d - sqrt((p_a - low_a)^2  + (high_b - p_b)^2)
    high = d + sqrt((high_a - p_a)^2 + (p_b - low_b)^2)        with d = p_a - p_b

Source: Newcombe RG, Interval estimation for the difference between independent
proportions: comparison of eleven methods, Statistics in Medicine 17(8), 1998,
873-890 (method 10 there). What was checked, 2026-11-21: the citation, in
Crossref. The paper itself was not read. The formula and a worked example were
read in NCSS, PASS documentation, chapter 216, "Confidence Intervals for the
Difference Between Two Proportions" (ncss.com), which gives the formula as
"Wilson's Score as Modified by Newcombe" with a reference to page 876 of the
paper, and a validation example it takes from page 877: 9 of 10 against 3 of
10 gives 0.1705 to 0.8090. tests/test_stage4_to_6.py reproduces that example.
Two shares whose own intervals overlap a little can still differ; this
interval answers that question directly.
"""
from __future__ import annotations

import math

MIN_CELL = 20
Z_95 = 1.959964


def drawable(n) -> bool:
    return n >= MIN_CELL


def wilson(k: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval for k of n, as proportions."""
    if n <= 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def _binomial_cdf(k: int, n: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p), summed term by term."""
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 1.0 if k >= n else 0.0
    log_p, log_q = math.log(p), math.log1p(-p)
    total = 0.0
    for i in range(0, k + 1):
        total += math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                          + i * log_p + (n - i) * log_q)
    return min(1.0, total)


def _solve(function, target: float) -> float:
    """The p in [0, 1] at which a function that falls as p rises equals target."""
    low, high = 0.0, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        if function(middle) > target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def clopper_pearson(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """The exact (Clopper-Pearson) interval for k of n, as proportions.

    The lower limit is the p at which seeing k or more has probability
    (1 - level) / 2; the upper limit is the p at which seeing k or fewer has
    that probability. Found by bisection on the binomial distribution, so no
    statistics package is needed.

    Source: the definition above is the standard one and is how the NCHS report
    describes the interval. Clopper and Pearson's paper (Biometrika 26(4), 1934)
    was not read. The tests check the function against the definition (the tail
    probability at each limit, summed separately) and against the cases with a
    closed form (0 of n, n of n). 10 of 20 gives 0.2720 to 0.7280.
    """
    if n <= 0:
        return (float("nan"), float("nan"))
    tail = (1 - level) / 2
    low = 0.0 if k == 0 else _solve(lambda p: _binomial_cdf(k - 1, n, p), 1 - tail)
    high = 1.0 if k == n else _solve(lambda p: _binomial_cdf(k, n, p), tail)
    return (low, high)


NCHS_MIN_DENOMINATOR = 30
NCHS_MAX_WIDTH = 0.30
NCHS_NARROW_WIDTH = 0.05
NCHS_MAX_RELATIVE_WIDTH = 1.30


def nchs_proportion_verdict(k: int, n: int) -> str:
    """"passes", or the first reason the NCHS standard for proportions would not
    show the share k of n. The interval is Clopper-Pearson, as the standard says."""
    if n < NCHS_MIN_DENOMINATOR:
        return f"denominator under {NCHS_MIN_DENOMINATOR}"
    low, high = clopper_pearson(k, n)
    width = high - low
    if width >= NCHS_MAX_WIDTH:
        return f"interval {NCHS_MAX_WIDTH:.2f} wide or wider"
    if width > NCHS_NARROW_WIDTH and (k == 0 or width / (k / n) > NCHS_MAX_RELATIVE_WIDTH):
        return f"interval more than {NCHS_MAX_RELATIVE_WIDTH:.0%} of the share"
    return "passes"


def meets_nchs_proportion_standard(k: int, n: int) -> bool:
    return nchs_proportion_verdict(k, n) == "passes"


def newcombe_difference(k_a: int, n_a: int, k_b: int, n_b: int, z: float = Z_95) -> tuple[float, float, float]:
    """(difference, low, high) for the share k_a/n_a minus the share k_b/n_b, as
    proportions: Newcombe's score interval, from the two Wilson intervals."""
    if n_a <= 0 or n_b <= 0:
        return (float("nan"), float("nan"), float("nan"))
    p_a, p_b = k_a / n_a, k_b / n_b
    low_a, high_a = wilson(k_a, n_a, z)
    low_b, high_b = wilson(k_b, n_b, z)
    d = p_a - p_b
    return (d,
            d - math.sqrt((p_a - low_a) ** 2 + (high_b - p_b) ** 2),
            d + math.sqrt((high_a - p_a) ** 2 + (p_b - low_b) ** 2))
