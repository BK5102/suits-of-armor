"""Statistics for the primary test (D6), the pilot (D12) and label agreement.

Nothing here runs on real data until the owner has frozen D6 and every label
is final. The primary test function enforces that (see run_primary_test).

Terms used below:
- A matched set is one defense deal plus its comparison deals (D5).
- The indicator for a deal is 1 when buyer_pays_if_blocked is `yes` or
  `conditional`, and 0 when it is `buyer_fee_other_triggers_only` or
  `no_buyer_fee` (D2.2, D6).
"""

from __future__ import annotations

import itertools
import json
import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy.stats import beta

# --- Labels -----------------------------------------------------------------

POSITIVE_VALUES = frozenset({"yes", "conditional"})
NEGATIVE_VALUES = frozenset({"buyer_fee_other_triggers_only", "no_buyer_fee"})
# Only human-checked labels count in a finding (D9).
COUNTING_SOURCES = frozenset({"human_blind", "human_verified"})

DEFAULT_PERMUTATIONS = 100_000
DEFAULT_BOOTSTRAP = 10_000
DEFAULT_ALPHA = 0.05


def indicator(value: str | None, label_source: str | None) -> int | None:
    """Turn one buyer_pays_if_blocked label into 1, 0 or None (missing).

    Missing means the label does not count: no value, `escalated`, `unclear`,
    or a label source other than human_blind or human_verified.
    An unknown value raises, so a typo never silently becomes a 0.
    """
    if value is None or label_source not in COUNTING_SOURCES:
        return None
    if value in POSITIVE_VALUES:
        return 1
    if value in NEGATIVE_VALUES:
        return 0
    if value in {"escalated", "unclear"}:
        return None
    raise ValueError(f"Unknown buyer_pays_if_blocked value: {value!r}")


# --- Matched sets ------------------------------------------------------------


@dataclass(frozen=True)
class MatchedSet:
    """Indicators for one matched set. None means the label is missing."""

    set_id: str
    defense: int | None
    comparisons: tuple[int | None, ...]


@dataclass(frozen=True)
class UsableSets:
    """Sets after applying the missing-label rule, as values per unit.

    values[i] holds the indicators of set i with the defense deal first.
    """

    set_ids: tuple[str, ...]
    values: tuple[tuple[int, ...], ...]
    dropped_sets: tuple[str, ...]
    dropped_comparisons: int


def apply_missing_rule(sets: Iterable[MatchedSet]) -> UsableSets:
    """The missing-label rule (proposed in the agent report, see module docs).

    - A comparison deal with a missing label is removed from its set.
    - A set is dropped entirely if its defense label is missing, or if no
      comparison label is left.
    - Kept sets may therefore have different numbers of comparison deals.
    """
    ids, values, dropped = [], [], []
    dropped_comparisons = 0
    for s in sets:
        for v in (s.defense, *s.comparisons):
            if v not in (0, 1, None):
                raise ValueError(f"Indicator must be 0, 1 or None, got {v!r} in set {s.set_id}")
        comps = [c for c in s.comparisons if c is not None]
        dropped_comparisons += len(s.comparisons) - len(comps)
        if s.defense is None or not comps:
            dropped.append(s.set_id)
            continue
        ids.append(s.set_id)
        values.append((int(s.defense), *[int(c) for c in comps]))
    return UsableSets(tuple(ids), tuple(values), tuple(dropped), dropped_comparisons)


def set_contributions(values: Sequence[Sequence[int]]) -> np.ndarray:
    """Each set's defense indicator minus the mean of its comparison indicators."""
    return np.array([v[0] - np.mean(v[1:]) for v in values], dtype=float)


def statistic(values: Sequence[Sequence[int]]) -> float:
    """The D6 statistic: the average of set contributions, each set weighted equally."""
    if not values:
        raise ValueError("No usable matched sets")
    return float(np.mean(set_contributions(values)))


# --- Permutation test --------------------------------------------------------


def _unit_scores(values: Sequence[Sequence[int]]) -> tuple[np.ndarray, np.ndarray]:
    """For each set and each unit j, the set contribution if unit j were the defense deal.

    If unit j is labeled defense, the contribution is y_j - mean(others)
    = (m * y_j - S) / (m - 1), with m units and sum S in the set.
    Returns a padded (n_sets, max_m) array and the size m of each set.
    """
    sizes = np.array([len(v) for v in values])
    scores = np.zeros((len(values), sizes.max()))
    for i, v in enumerate(values):
        y = np.asarray(v, dtype=float)
        m = len(y)
        scores[i, :m] = (m * y - y.sum()) / (m - 1)
    return scores, sizes


def permutation_distribution(values: Sequence[Sequence[int]], n_permutations: int, seed: int,
                             chunk: int = 10_000) -> np.ndarray:
    """Statistic under random relabeling within each set.

    In each permutation, every set independently picks which of its units is
    called the defense deal, uniformly at random. That is the only shuffle
    that respects the matching (D6).
    """
    scores, sizes = _unit_scores(values)
    n_sets = len(sizes)
    rng = np.random.default_rng(seed)
    out = np.empty(n_permutations)
    rows = np.arange(n_sets)
    done = 0
    while done < n_permutations:
        b = min(chunk, n_permutations - done)
        picks = (rng.random((b, n_sets)) * sizes).astype(int)
        out[done:done + b] = scores[rows, picks].mean(axis=1)
        done += b
    return out


def exact_permutation_p(values: Sequence[Sequence[int]], max_relabelings: int = 200_000) -> float:
    """Exact two-sided p-value by listing every relabeling. For small checks and tests only.

    The primary test uses the Monte Carlo version, as D6 specifies.
    """
    scores, sizes = _unit_scores(values)
    total = int(np.prod(sizes, dtype=object))
    if total > max_relabelings:
        raise ValueError(f"{total} relabelings is too many to list")
    observed = abs(statistic(values))
    count = 0
    for picks in itertools.product(*[range(m) for m in sizes]):
        t = np.mean([scores[i, j] for i, j in enumerate(picks)])
        if abs(t) >= observed - 1e-12:
            count += 1
    return count / total


@dataclass(frozen=True)
class PermutationResult:
    observed: float
    p_value: float
    n_permutations: int
    seed: int
    n_sets: int
    null_mean: float
    null_sd: float
    null_quantiles: dict[str, float]


def permutation_test(values: Sequence[Sequence[int]], n_permutations: int = DEFAULT_PERMUTATIONS,
                     seed: int = 0) -> PermutationResult:
    """Two-sided permutation test within matched sets.

    p = (number of permuted |statistic| >= observed |statistic|, plus 1) / (permutations + 1).
    The +1 counts the observed labeling as one of the possible labelings. It
    keeps p above zero and keeps the false alarm rate at or below alpha.
    A tiny tolerance stops float rounding from splitting exact ties.
    """
    observed = statistic(values)
    null = permutation_distribution(values, n_permutations, seed)
    extreme = int(np.sum(np.abs(null) >= abs(observed) - 1e-12))
    p = (extreme + 1) / (n_permutations + 1)
    q = np.quantile(null, [0.025, 0.5, 0.975])
    return PermutationResult(
        observed=observed, p_value=p, n_permutations=n_permutations, seed=seed,
        n_sets=len(values), null_mean=float(null.mean()), null_sd=float(null.std()),
        null_quantiles={"2.5%": float(q[0]), "50%": float(q[1]), "97.5%": float(q[2])},
    )


# --- Bootstrap ---------------------------------------------------------------


def bootstrap_interval(values: Sequence[Sequence[int]], n_resamples: int = DEFAULT_BOOTSTRAP,
                       seed: int = 0, level: float = 0.95) -> tuple[float, float]:
    """Percentile bootstrap interval, resampling whole matched sets with replacement.

    Each set's contribution is computed once; a resample averages a random
    draw of set contributions. That keeps each defense deal with its own
    comparison deals.
    """
    contrib = set_contributions(values)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(contrib), size=(n_resamples, len(contrib)))
    means = contrib[idx].mean(axis=1)
    lo, hi = np.quantile(means, [(1 - level) / 2, 1 - (1 - level) / 2])
    return float(lo), float(hi)


# --- Wording rule ------------------------------------------------------------


def describe_result(p_value: float, difference: float, interval: tuple[float, float],
                    alpha: float = DEFAULT_ALPHA) -> str:
    """The sentence the README may use (D6 wording rule).

    If p >= alpha the sentence says "no difference detected with this
    sample". It never says "there is no difference".
    """
    lo, hi = interval
    numbers = (f"difference {difference * 100:+.1f} percentage points, "
               f"95% interval {lo * 100:+.1f} to {hi * 100:+.1f}, p = {p_value:.3g}")
    if p_value < alpha:
        direction = "more" if difference > 0 else "less"
        return (f"A difference was detected with this sample: defense deals had the buyer fee "
                f"{direction} often than matched comparison deals ({numbers}).")
    return f"No difference detected with this sample ({numbers})."


# --- The primary test, with its lock -----------------------------------------


class PrimaryTestLocked(RuntimeError):
    """Raised when the primary test is called before D6 is frozen or labels are final."""


class PrimaryTestAlreadyRun(RuntimeError):
    """Raised when a result record already exists. D6 says the test runs once."""


_COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")


@dataclass(frozen=True)
class PrimaryTestRecord:
    frozen_commit: str
    run_at_utc: str
    alpha: float
    seed: int
    n_permutations: int
    n_bootstrap: int
    n_sets_used: int
    dropped_sets: tuple[str, ...]
    dropped_comparisons: int
    observed_difference: float
    p_value: float
    interval_95: tuple[float, float]
    sentence: str
    permutation: dict = field(default_factory=dict)


def run_primary_test(sets: Iterable[MatchedSet], *, frozen_commit: str, labels_final: bool,
                     record_path: Path | str, seed: int, alpha: float = DEFAULT_ALPHA,
                     n_permutations: int = DEFAULT_PERMUTATIONS,
                     n_bootstrap: int = DEFAULT_BOOTSTRAP) -> PrimaryTestRecord:
    """Run the one pre-registered test (D6) and write its record.

    The lock has three parts:
    1. frozen_commit must be a git commit hash: the commit where D6 was frozen.
       It is written into the record so anyone can check the rule used.
    2. labels_final must be True. The caller states that every label is final.
    3. record_path must not exist yet. The first run writes it; a second run
       refuses, because D6 allows one run. Deleting the file to rerun would
       have to be reported as a deviation.
    """
    if not isinstance(frozen_commit, str) or not _COMMIT_RE.match(frozen_commit):
        raise PrimaryTestLocked("frozen_commit must be the git commit hash where D6 was frozen")
    if labels_final is not True:
        raise PrimaryTestLocked("labels_final must be True: every label must be final first")
    record_path = Path(record_path)
    if record_path.exists():
        raise PrimaryTestAlreadyRun(f"{record_path} exists. D6 allows one run.")

    usable = apply_missing_rule(sets)
    perm = permutation_test(usable.values, n_permutations, seed)
    interval = bootstrap_interval(usable.values, n_bootstrap, seed)
    record = PrimaryTestRecord(
        frozen_commit=frozen_commit,
        run_at_utc=datetime.now(UTC).isoformat(timespec="seconds"),
        alpha=alpha, seed=seed, n_permutations=n_permutations, n_bootstrap=n_bootstrap,
        n_sets_used=len(usable.values), dropped_sets=usable.dropped_sets,
        dropped_comparisons=usable.dropped_comparisons,
        observed_difference=perm.observed, p_value=perm.p_value, interval_95=interval,
        sentence=describe_result(perm.p_value, perm.observed, interval, alpha),
        permutation=asdict(perm),
    )
    record_path.parent.mkdir(parents=True, exist_ok=True)
    with open(record_path, "x", encoding="utf-8") as fh:  # "x" fails if the file appeared meanwhile
        json.dump(asdict(record), fh, indent=2)
    return record


# --- Pilot interval (D12) ----------------------------------------------------


def clopper_pearson(successes: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Exact (Clopper-Pearson) interval for a share, from the beta distribution.

    0 successes gives a lower end of 0; n successes gives an upper end of 1.
    """
    if n <= 0 or not 0 <= successes <= n:
        raise ValueError("Need n > 0 and 0 <= successes <= n")
    a = 1 - level
    lo = 0.0 if successes == 0 else float(beta.ppf(a / 2, successes, n - successes + 1))
    hi = 1.0 if successes == n else float(beta.ppf(1 - a / 2, successes + 1, n - successes))
    return lo, hi


# --- Label agreement (milestone 7) ------------------------------------------


def cohen_kappa(labels_a: Sequence[str], labels_b: Sequence[str]) -> float:
    """Cohen's kappa for two labelers on the same items, categories unordered.

    Returns NaN when chance agreement is 1 (both labelers used one and the same
    category for every item): kappa is undefined there, and reporting 1 or 0
    would both mislead.
    """
    if len(labels_a) != len(labels_b) or not labels_a:
        raise ValueError("Need two label lists of the same nonzero length")
    n = len(labels_a)
    cats = sorted(set(labels_a) | set(labels_b))
    po = sum(a == b for a, b in zip(labels_a, labels_b, strict=True)) / n
    pe = sum((labels_a.count(c) / n) * (labels_b.count(c) / n) for c in cats)
    if math.isclose(pe, 1.0):
        return float("nan")
    return (po - pe) / (1 - pe)
