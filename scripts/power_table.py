"""Power planning table for the primary test (decision D12).

For each assumed comparison rate and group size, find the smallest true
defense rate that gives at least 80% power to detect a difference.

Test: two-sided Fisher's exact test, alpha 0.05, unmatched groups.
The rates are assumptions for planning, not findings.

Power is computed exactly, not by simulation: for each group size we find
every outcome (a defense hits, c comparison hits) that Fisher's test would
reject, then add up the binomial probability of those outcomes.

Run:  uv run python scripts/power_table.py
"""

from __future__ import annotations

from functools import lru_cache
from math import ceil, comb

ALPHA = 0.05
TARGET_POWER = 0.80
# Relative tolerance when comparing table probabilities, as R's fisher.test
# does, so tables with equal probability are not split by rounding error.
TIE_TOLERANCE = 1e-7

ASSUMED_COMPARISON_RATES = (0.15, 0.22, 0.28, 0.40)
# (defense deals, comparison deals)
GROUP_SIZES = ((30, 30), (30, 60), (50, 50))


def fisher_two_sided_p(a: int, n1: int, c: int, n2: int) -> float:
    """Two-sided Fisher's exact p-value for a hits out of n1 vs c hits out of n2.

    Sums the probability of every table with the same margins that is no more
    likely than the observed one.
    """
    m = a + c
    total = comb(n1 + n2, m)
    lo, hi = max(0, m - n2), min(n1, m)
    probs = {x: comb(n1, x) * comb(n2, m - x) / total for x in range(lo, hi + 1)}
    observed = probs[a]
    return sum(p for p in probs.values() if p <= observed * (1 + TIE_TOLERANCE))


@lru_cache(maxsize=None)
def rejection_region(n1: int, n2: int, alpha: float = ALPHA) -> tuple[tuple[int, int], ...]:
    """Every (a, c) outcome that Fisher's test rejects at this alpha.

    The region depends only on the group sizes, not on the true rates, so it
    is computed once per pair of sizes.
    """
    region = []
    for a in range(n1 + 1):
        for c in range(n2 + 1):
            if fisher_two_sided_p(a, n1, c, n2) <= alpha:
                region.append((a, c))
    return tuple(region)


def binomial_pmf(n: int, p: float) -> list[float]:
    return [comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1)]


def power(defense_rate: float, comparison_rate: float, n1: int, n2: int,
          alpha: float = ALPHA) -> float:
    """Chance that Fisher's test rejects, given the true rates."""
    pd = binomial_pmf(n1, defense_rate)
    pc = binomial_pmf(n2, comparison_rate)
    return sum(pd[a] * pc[c] for a, c in rejection_region(n1, n2, alpha))


def required_defense_rate(comparison_rate: float, n1: int, n2: int,
                          target: float = TARGET_POWER, step: float = 0.001) -> float:
    """Smallest defense rate above the comparison rate with power >= target.

    Scans upward in steps of 0.1 percentage points.
    """
    k = 1
    while True:
        rate = round(comparison_rate + k * step, 6)
        if rate >= 1:
            raise ValueError("80% power is not reachable for these sizes")
        if power(rate, comparison_rate, n1, n2) >= target:
            return rate
        k += 1


def whole_percent(rate: float) -> int:
    """Round up to the smallest whole percent that still reaches the target.

    required_defense_rate scans in 0.1 point steps, so rounding its answer up
    gives the first whole percent with enough power.
    """
    return ceil(round(rate * 100, 6))


def main() -> None:
    header = "| Assumed comparison rate | " + " | ".join(
        f"{n1} vs {n2}" for n1, n2 in GROUP_SIZES) + " |"
    print("Defense rate needed for 80% power (Fisher, two-sided, alpha 0.05, unmatched)")
    print("Each cell: smallest whole percent with power >= 80%, then the exact value to 0.1 points.\n")
    print(header)
    print("|" + "---|" * (len(GROUP_SIZES) + 1))
    for p0 in ASSUMED_COMPARISON_RATES:
        cells = []
        for n1, n2 in GROUP_SIZES:
            r = required_defense_rate(p0, n1, n2)
            cells.append(f"{whole_percent(r)}% ({r * 100:.1f}%)")
        print(f"| {round(p0 * 100)}% | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
