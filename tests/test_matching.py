"""Tests for scoring/matching.py (decision D5), on synthetic deals only."""

import random
from datetime import date, timedelta

import pytest

from suits_of_armor.scoring.matching import Deal, match

D0 = date(2018, 6, 1)


def dd(i, value, days=0, share=0.4):
    return Deal(f"D{i}", D0 + timedelta(days=days), value, defense_share=share)


def cc(i, value, days=0, share=0.02, **kw):
    return Deal(f"C{i}", D0 + timedelta(days=days), value, defense_share=share, **kw)


def test_picks_closest_on_log_scale():
    # Defense deal $200M. In dollars $120M is closer (80M vs 100M away).
    # On a log scale $300M is closer: ln(300/200) = 0.41 vs ln(200/120) = 0.51.
    r = match([dd(1, 200e6)], [cc(1, 120e6), cc(2, 300e6), cc(3, 5e9)], seed=0, k=1)
    assert r.sets[0].comparison_ids == ("C2",)


def test_k_is_configurable_and_default_two():
    cands = [cc(i, 100e6 * (i + 1)) for i in range(5)]
    assert len(match([dd(1, 250e6)], cands, seed=0).sets[0].comparison_ids) == 2
    assert len(match([dd(1, 250e6)], cands, seed=0, k=3).sets[0].comparison_ids) == 3


def test_ties_broken_by_date_then_seed():
    # Same value gap for all three; C2 is closer in time.
    r = match([dd(1, 100e6)], [cc(1, 100e6, days=200), cc(2, 100e6, days=10), cc(3, 100e6, days=-200)],
              seed=0, k=2)
    assert r.sets[0].comparison_ids[0] == "C2"
    # C1 and C3 tie on value and on days (200 each side): the seed decides, and it is stable.
    second = {match([dd(1, 100e6)], [cc(1, 100e6, days=200), cc(2, 100e6, days=10),
                                      cc(3, 100e6, days=-200)], seed=s, k=2).sets[0].comparison_ids[1]
              for s in range(20)}
    assert second == {"C1", "C3"}


def test_deterministic_and_order_independent():
    defense = [dd(i, 50e6 * (i + 2), days=30 * i) for i in range(6)]
    cands = [cc(i, 40e6 * (i + 1), days=17 * i - 100) for i in range(25)]
    a = match(defense, cands, seed=11)
    shuffled_d, shuffled_c = defense[:], cands[:]
    random.Random(5).shuffle(shuffled_d)
    random.Random(6).shuffle(shuffled_c)
    b = match(shuffled_d, shuffled_c, seed=11)
    assert a.sets == b.sets
    assert a.log == b.log


def test_no_reuse_and_signing_order():
    # Two defense deals compete for the same best candidate; the earlier one wins it.
    defense = [dd(2, 100e6, days=30), dd(1, 100e6, days=0)]
    cands = [cc(1, 100e6, days=15), cc(2, 400e6, days=15), cc(3, 50e6, days=15)]
    r = match(defense, cands, seed=0, k=1)
    assert [s.defense_id for s in r.sets] == ["D1", "D2"]
    assert r.sets[0].comparison_ids == ("C1",)
    assert r.sets[1].comparison_ids != ("C1",)
    used = [c for s in r.sets for c in s.comparison_ids]
    assert len(used) == len(set(used))


def test_window_is_365_days_inclusive():
    r = match([dd(1, 100e6)], [cc(1, 100e6, days=365), cc(2, 100e6, days=-365), cc(3, 100e6, days=366)],
              seed=0, k=2)
    assert set(r.sets[0].comparison_ids) == {"C1", "C2"}
    assert not any(e["event"] == "widened" for e in r.log)


def test_widens_to_18_months_and_logs_it():
    r = match([dd(1, 100e6)], [cc(1, 100e6, days=100), cc(2, 100e6, days=500), cc(3, 100e6, days=600)],
              seed=0, k=2)
    s = r.sets[0]
    assert set(s.comparison_ids) == {"C1", "C2"}
    assert s.window_days == 548 and s.short_by == 0
    widened = [e for e in r.log if e["event"] == "widened"]
    assert widened == [{"defense_id": "D1", "event": "widened", "found_in_365_days": 1,
                        "new_window_days": 548}]


def test_shortfall_is_logged():
    r = match([dd(1, 100e6)], [cc(1, 100e6, days=900)], seed=0, k=2)
    assert r.sets[0].comparison_ids == ()
    assert r.sets[0].short_by == 2
    assert any(e["event"] == "short" and e["short_by"] == 2 for e in r.log)


def test_gap_band_and_other_exclusions():
    cands = [
        cc(1, 100e6, share=0.10),               # gap band (10% is in the gap)
        cc(2, 100e6, share=0.24),               # gap band
        cc(3, 100e6, share=0.30),               # defense level
        cc(4, 100e6, share=None),               # unknown
        cc(5, 100e6, ambiguous_usg=True),       # ambiguous U.S. government revenue
        cc(6, 100e6, eligible=False),           # fails other D3 rules
        cc(7, 100e6, share=0.0999),             # in the pool
    ]
    r = match([dd(1, 100e6)], cands, seed=0, k=2)
    assert r.sets[0].comparison_ids == ("C7",)
    reasons = {e["deal_id"]: e["reason"] for e in r.excluded}
    assert set(reasons) == {"C1", "C2", "C3", "C4", "C5", "C6"}
    assert reasons["C1"].startswith("gap band") and reasons["C2"].startswith("gap band")


def test_rejects_bad_inputs():
    with pytest.raises(ValueError):
        match([dd(1, 100e6, share=0.2)], [], seed=0)   # not a defense deal
    with pytest.raises(ValueError):
        match([dd(1, 100e6)], [Deal("D1", D0, 100e6, 0.01)], seed=0)  # same id in both
    with pytest.raises(ValueError):
        match([dd(1, 100e6)], [], seed=0, k=0)
