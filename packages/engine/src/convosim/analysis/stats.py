"""Small, dependency-free statistics helpers."""

import math
import statistics
from collections.abc import Sequence

from pydantic import BaseModel

# How often a check may find a difference that is not there. This is below the usual 5 percent
# because people add runs and look again. Even with six looks, false claims stay near 7 percent.
_FALSE_CLAIMS = 0.015


class NumericSummary(BaseModel):
    n: int
    median: float
    q1: float
    q3: float
    min: float
    max: float
    values: list[float]


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion. Returns (0, 1) when `n` is 0."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    z2 = z * z
    denominator = 1 + z2 / n
    centre = (p + z2 / (2 * n)) / denominator
    margin = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def differs_clearly(a: tuple[int, int], b: tuple[int, int], *, comparisons: int = 1) -> bool:
    """Whether two success rates, each given as (successes, n), are clearly different.

    True when the interval of the difference (Newcombe's, built from Wilson intervals)
    leaves out zero. `comparisons` is how many pairs could have been picked. More pairs give
    chance more openings, so each one has to be clearer (Bonferroni).
    """
    if a[1] == 0 or b[1] == 0:
        return False
    z = statistics.NormalDist().inv_cdf(1 - _FALSE_CLAIMS / (2 * comparisons))
    (high, high_n), (low, low_n) = sorted((a, b), key=lambda rate: rate[0] / rate[1], reverse=True)
    gap = high / high_n - low / low_n
    below = high / high_n - wilson_interval(high, high_n, z)[0]
    above = wilson_interval(low, low_n, z)[1] - low / low_n
    return gap > math.hypot(below, above)


def summarise_numeric(values: Sequence[float]) -> NumericSummary | None:
    """Five-number summary of `values`, or None when there are none."""
    if not values:
        return None
    if len(values) == 1:
        q1 = q3 = float(values[0])
    else:
        q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
    return NumericSummary(
        n=len(values),
        median=statistics.median(values),
        q1=q1,
        q3=q3,
        min=min(values),
        max=max(values),
        values=list(values),
    )
