"""The comparison matching rule (decision D5), done by code so nobody picks convenient deals.

Rule, in order:
1. Pool: deals that meet D3 rules 1, 2, 3, 4, 6 and 7 (`eligible=True`) and
   whose target's defense share is under 10%. Deals with a share from 10% up
   to 25% are in the gap band and are never used in either group.
2. Defense deals are processed from earliest signing date to latest
   (ties by deal_id, so order never depends on input order).
3. Candidates are unused pool deals signed within 365 days of the defense
   deal, before or after, inclusive.
4. Pick the k closest by |ln(candidate value) - ln(defense value)|.
   Ties: closer signing date, then a random order fixed by the seed.
5. Without replacement: a picked deal is never used again.
6. If fewer than k candidates exist, widen to 18 months (548 days) and log it.
   If still fewer than k, take what there is and log the shortfall.

Every choice is written to the log, so a reader can replay the matching.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

import numpy as np

POOL_MAX_SHARE = 0.10      # comparison pool: defense share below this (D5)
DEFENSE_MIN_SHARE = 0.25   # defense group: at least this (D3 clause 5)
WINDOW_DAYS = 365          # D5 step 1
WIDENED_WINDOW_DAYS = 548  # D5 step 5: 18 months, taken as 548 days (18 x 365.25 / 12 = 547.9)
DEFAULT_K = 2              # comparison deals per defense deal; may change after the pilot (D12)


@dataclass(frozen=True)
class Deal:
    deal_id: str
    signing_date: date
    deal_value_usd: float
    defense_share: float | None = None  # from the target's last 10-K before signing
    eligible: bool = True               # meets D3 rules 1, 2, 3, 4, 6 and 7
    ambiguous_usg: bool = False         # reports only total U.S. government revenue (D3)


@dataclass(frozen=True)
class MatchedIds:
    defense_id: str
    comparison_ids: tuple[str, ...]
    window_days: int
    short_by: int  # how many fewer than k were found, after widening


@dataclass
class MatchResult:
    sets: list[MatchedIds]
    log: list[dict] = field(default_factory=list)
    excluded: list[dict] = field(default_factory=list)


def classify_candidate(d: Deal) -> str | None:
    """Why a non-defense deal is kept out of the pool, or None if it is in the pool."""
    if not d.eligible:
        return "fails D3 rules other than defense revenue"
    if d.ambiguous_usg:
        return "ambiguous_usg: defense share unknown"
    if d.defense_share is None:
        return "defense share unknown"
    if d.defense_share >= DEFENSE_MIN_SHARE:
        return "defense share at least 25%: belongs in the defense set, not the pool"
    if d.defense_share >= POOL_MAX_SHARE:
        return "gap band: defense share from 10% up to 25%"
    if not math.isfinite(d.deal_value_usd) or d.deal_value_usd <= 0:
        return "deal value missing or not positive"
    return None


def match(defense_deals: list[Deal], candidates: list[Deal], *, seed: int,
          k: int = DEFAULT_K) -> MatchResult:
    """Apply D5. Deterministic for a given seed, whatever the input order."""
    if k < 1:
        raise ValueError("k must be at least 1")
    defense_ids = {d.deal_id for d in defense_deals}
    if len(defense_ids) != len(defense_deals):
        raise ValueError("Duplicate deal_id among defense deals")
    for d in defense_deals:
        if d.deal_value_usd <= 0 or not math.isfinite(d.deal_value_usd):
            raise ValueError(f"Defense deal {d.deal_id} has no positive deal value")
        if d.defense_share is not None and d.defense_share < DEFENSE_MIN_SHARE:
            raise ValueError(f"Defense deal {d.deal_id} has a defense share under 25%")

    result = MatchResult(sets=[])
    pool: dict[str, Deal] = {}
    for c in sorted(candidates, key=lambda d: d.deal_id):
        if c.deal_id in defense_ids:
            raise ValueError(f"{c.deal_id} is both a defense deal and a candidate")
        if c.deal_id in pool:
            raise ValueError(f"Duplicate candidate deal_id {c.deal_id}")
        reason = classify_candidate(c)
        if reason:
            result.excluded.append({"deal_id": c.deal_id, "reason": reason})
        else:
            pool[c.deal_id] = c

    # Seeded tie-break rank, fixed once per pool deal. Pool deals are sorted by
    # id first, so the rank does not depend on the order deals were passed in.
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(pool))
    tie_rank = {deal_id: int(r) for deal_id, r in zip(sorted(pool), order, strict=True)}

    used: set[str] = set()
    for d in sorted(defense_deals, key=lambda x: (x.signing_date, x.deal_id)):
        log_value = math.log(d.deal_value_usd)

        def candidates_within(days: int, d: Deal = d) -> list[Deal]:
            # d is bound as a default so the helper cannot see a later loop value.
            return [c for c in pool.values() if c.deal_id not in used
                    and abs((c.signing_date - d.signing_date).days) <= days]

        window = WINDOW_DAYS
        found = candidates_within(window)
        if len(found) < k:
            result.log.append({"defense_id": d.deal_id, "event": "widened",
                               "found_in_365_days": len(found), "new_window_days": WIDENED_WINDOW_DAYS})
            window = WIDENED_WINDOW_DAYS
            found = candidates_within(window)

        ranked = sorted(found, key=lambda c: (
            abs(math.log(c.deal_value_usd) - log_value),
            abs((c.signing_date - d.signing_date).days),
            tie_rank[c.deal_id],
        ))
        picked = ranked[:k]
        for rank, c in enumerate(picked, start=1):
            used.add(c.deal_id)
            result.log.append({
                "defense_id": d.deal_id, "event": "picked", "rank": rank,
                "comparison_id": c.deal_id,
                "log_value_gap": abs(math.log(c.deal_value_usd) - log_value),
                "days_apart": abs((c.signing_date - d.signing_date).days),
                "window_days": window,
                "candidates_considered": len(found),
            })
        short_by = k - len(picked)
        if short_by:
            result.log.append({"defense_id": d.deal_id, "event": "short", "short_by": short_by,
                               "window_days": window})
        result.sets.append(MatchedIds(d.deal_id, tuple(c.deal_id for c in picked), window, short_by))
    return result
