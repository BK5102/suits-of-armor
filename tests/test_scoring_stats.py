"""Tests for scoring/stats.py, on synthetic data only."""

import json
import math
import time

import numpy as np
import pytest

from suits_of_armor.scoring import stats as st


def _random_sets(rng, n_sets, k, p_def, p_comp):
    return [(int(rng.random() < p_def), *[int(rng.random() < p_comp) for _ in range(k)])
            for _ in range(n_sets)]


# --- labels and missing rule ---

def test_indicator_mapping():
    assert st.indicator("yes", "human_blind") == 1
    assert st.indicator("conditional", "human_verified") == 1
    assert st.indicator("no_buyer_fee", "human_blind") == 0
    assert st.indicator("buyer_fee_other_triggers_only", "human_verified") == 0
    assert st.indicator("yes", "agent_only") is None
    assert st.indicator("escalated", "human_blind") is None
    assert st.indicator(None, "human_blind") is None
    with pytest.raises(ValueError):
        st.indicator("Yes", "human_blind")


def test_missing_rule_drops_and_keeps():
    sets = [
        st.MatchedSet("a", 1, (0, None)),     # keeps one comparison
        st.MatchedSet("b", None, (0, 1)),     # defense missing: dropped
        st.MatchedSet("c", 0, (None, None)),  # no comparisons left: dropped
        st.MatchedSet("d", 1, (1, 0)),
    ]
    u = st.apply_missing_rule(sets)
    assert u.set_ids == ("a", "d")
    assert u.values == ((1, 0), (1, 1, 0))
    assert u.dropped_sets == ("b", "c")
    assert u.dropped_comparisons == 3


def test_statistic_weights_sets_equally():
    # Set 1: 1 - 0 = 1. Set 2: 0 - mean(1, 1) = -1. Average 0.
    assert st.statistic([(1, 0), (0, 1, 1)]) == pytest.approx(0.0)
    assert st.statistic([(1, 0, 0), (1, 1, 0)]) == pytest.approx((1 + 0.5) / 2)


# --- permutation test ---

def test_monte_carlo_p_matches_exact_p_on_small_case():
    values = [(1, 0, 0), (1, 0, 1), (1, 0, 0), (0, 0, 1), (1, 1, 0), (1, 0, 0)]
    exact = st.exact_permutation_p(values)
    mc = st.permutation_test(values, n_permutations=100_000, seed=1).p_value
    assert mc == pytest.approx(exact, abs=0.01)


def test_p_value_never_zero_and_counts_observed():
    values = [(1, 0, 0)] * 30
    r = st.permutation_test(values, n_permutations=1_000, seed=0)
    assert r.p_value >= 1 / 1_001
    assert r.observed == pytest.approx(1.0)


def test_p_values_roughly_uniform_under_null():
    # Same true rate in both groups: about 5% of tests should have p < 0.05.
    rng = np.random.default_rng(123)
    ps = []
    for _ in range(300):
        values = _random_sets(rng, 30, 2, 0.3, 0.3)
        ps.append(st.permutation_test(values, n_permutations=2_000, seed=int(rng.integers(1e9))).p_value)
    ps = np.array(ps)
    assert (ps < 0.05).mean() <= 0.09
    assert 0.35 <= (ps < 0.5).mean() <= 0.65


def test_detects_large_gap():
    rng = np.random.default_rng(7)
    values = _random_sets(rng, 50, 2, 0.8, 0.15)
    r = st.permutation_test(values, n_permutations=20_000, seed=3)
    assert r.p_value < 0.001
    assert r.observed > 0.4


def test_permutation_is_seeded():
    values = [(1, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 1)]
    a = st.permutation_test(values, n_permutations=5_000, seed=42)
    b = st.permutation_test(values, n_permutations=5_000, seed=42)
    assert a == b


def test_default_permutations_run_in_seconds():
    rng = np.random.default_rng(0)
    values = _random_sets(rng, 60, 2, 0.5, 0.3)
    start = time.perf_counter()
    st.permutation_test(values, seed=0)  # 100,000 permutations
    assert time.perf_counter() - start < 10


# --- bootstrap ---

def test_bootstrap_interval_covers_true_difference_most_of_the_time():
    rng = np.random.default_rng(99)
    true_diff = 0.6 - 0.25
    covered = 0
    trials = 200
    for _ in range(trials):
        values = _random_sets(rng, 40, 2, 0.6, 0.25)
        lo, hi = st.bootstrap_interval(values, n_resamples=2_000, seed=int(rng.integers(1e9)))
        covered += lo <= true_diff <= hi
    # Nominal 95%; percentile intervals on 40 sets can run a little low.
    assert covered / trials >= 0.88


def test_bootstrap_is_seeded_and_ordered():
    values = [(1, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 1), (0, 0, 0)]
    a = st.bootstrap_interval(values, seed=5)
    assert a == st.bootstrap_interval(values, seed=5)
    assert a[0] <= st.statistic(values) <= a[1]


# --- wording rule ---

def test_wording_never_says_there_is_no_difference():
    s = st.describe_result(0.2, 0.05, (-0.1, 0.2))
    assert s.startswith("No difference detected with this sample")
    assert "there is no difference" not in s.lower()
    s2 = st.describe_result(0.01, 0.3, (0.1, 0.5))
    assert s2.startswith("A difference was detected with this sample")
    assert "more often" in s2
    assert st.describe_result(0.05, 0.3, (0.0, 0.5)).startswith("No difference")  # p == alpha


# --- lock on the primary test ---

def _sets():
    return [st.MatchedSet(str(i), 1 if i % 2 else 0, (0, 1 if i % 3 == 0 else 0)) for i in range(12)]


def test_primary_test_requires_frozen_commit(tmp_path):
    with pytest.raises(st.PrimaryTestLocked):
        st.run_primary_test(_sets(), frozen_commit="", labels_final=True,
                            record_path=tmp_path / "r.json", seed=1, n_permutations=100, n_bootstrap=100)
    with pytest.raises(st.PrimaryTestLocked):
        st.run_primary_test(_sets(), frozen_commit="not-a-hash", labels_final=True,
                            record_path=tmp_path / "r.json", seed=1, n_permutations=100, n_bootstrap=100)


def test_primary_test_requires_final_labels(tmp_path):
    with pytest.raises(st.PrimaryTestLocked):
        st.run_primary_test(_sets(), frozen_commit="abc1234", labels_final=False,
                            record_path=tmp_path / "r.json", seed=1, n_permutations=100, n_bootstrap=100)


def test_primary_test_runs_once_and_writes_record(tmp_path):
    path = tmp_path / "primary.json"
    rec = st.run_primary_test(_sets(), frozen_commit="abc1234", labels_final=True,
                              record_path=path, seed=1, n_permutations=500, n_bootstrap=500)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["frozen_commit"] == "abc1234"
    assert saved["p_value"] == rec.p_value
    with pytest.raises(st.PrimaryTestAlreadyRun):
        st.run_primary_test(_sets(), frozen_commit="abc1234", labels_final=True,
                            record_path=path, seed=1, n_permutations=500, n_bootstrap=500)


# --- Clopper-Pearson ---

def test_clopper_pearson_known_value():
    lo, hi = st.clopper_pearson(3, 15)
    assert lo == pytest.approx(0.0433, abs=5e-4)
    assert hi == pytest.approx(0.4809, abs=5e-4)


def test_clopper_pearson_edges():
    lo, hi = st.clopper_pearson(0, 15)
    assert lo == 0.0 and hi == pytest.approx(1 - 0.025 ** (1 / 15))
    lo, hi = st.clopper_pearson(15, 15)
    assert hi == 1.0 and lo == pytest.approx(0.025 ** (1 / 15))
    with pytest.raises(ValueError):
        st.clopper_pearson(16, 15)


# --- kappa ---

def test_kappa_known_value():
    # 2x2 table [[20, 5], [10, 15]]: po = 0.7, pe = 0.5, kappa = 0.4.
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert st.cohen_kappa(a, b) == pytest.approx(0.4)


def test_kappa_perfect_and_undefined():
    assert st.cohen_kappa(["a", "b", "c"], ["a", "b", "c"]) == pytest.approx(1.0)
    assert math.isnan(st.cohen_kappa(["a", "a"], ["a", "a"]))
