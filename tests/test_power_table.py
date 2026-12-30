"""Checks for scripts/power_table.py.

The Fisher p-values are checked against SciPy, an independent implementation,
so the power table does not rest only on our own code.
"""

import pytest
from scipy.stats import fisher_exact

import power_table as pt


@pytest.mark.parametrize(
    "a,n1,c,n2",
    [(3, 4, 1, 4), (10, 10, 0, 10), (5, 30, 12, 60), (20, 50, 8, 50), (0, 30, 0, 30), (9, 30, 6, 30)],
)
def test_fisher_p_matches_scipy(a, n1, c, n2):
    _, expected = fisher_exact([[a, n1 - a], [c, n2 - c]], alternative="two-sided")
    assert pt.fisher_two_sided_p(a, n1, c, n2) == pytest.approx(expected, rel=1e-9, abs=1e-12)


def test_classic_tea_tasting_value():
    # 3 of 4 vs 1 of 4: two-sided p = 34/70.
    assert pt.fisher_two_sided_p(3, 4, 1, 4) == pytest.approx(34 / 70)


@pytest.mark.parametrize("n1,n2", pt.GROUP_SIZES)
@pytest.mark.parametrize("rate", pt.ASSUMED_COMPARISON_RATES)
def test_no_difference_means_false_alarm_rate_at_most_alpha(rate, n1, n2):
    # When both groups share the same true rate, Fisher's test must reject
    # at most 5% of the time.
    assert pt.power(rate, rate, n1, n2) <= pt.ALPHA + 1e-12


def test_power_grows_with_the_gap():
    values = [pt.power(r, 0.22, 30, 60) for r in (0.30, 0.40, 0.50, 0.60, 0.70)]
    assert values == sorted(values)


def test_required_rate_reaches_target_and_previous_step_does_not():
    r = pt.required_defense_rate(0.22, 30, 60)
    assert pt.power(r, 0.22, 30, 60) >= pt.TARGET_POWER
    assert pt.power(round(r - 0.001, 6), 0.22, 30, 60) < pt.TARGET_POWER


def test_whole_percent_cell_is_the_first_whole_percent_with_enough_power():
    r = pt.required_defense_rate(0.15, 30, 30)
    w = pt.whole_percent(r)
    assert pt.power(w / 100, 0.15, 30, 30) >= pt.TARGET_POWER
    assert pt.power((w - 1) / 100, 0.15, 30, 30) < pt.TARGET_POWER
