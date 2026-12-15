"""Unit tests for item I (youth hiring margin), on fakes only."""
from __future__ import annotations

import numpy as np
import pytest

from uk_ai_study.dynamics import engine as de
from uk_ai_study.dynamics import youth as yh


def people(n_hh=400, seed=0):
    rng = np.random.default_rng(seed)
    hh_index = np.repeat(np.arange(n_hh), 3)
    n = len(hh_index)
    age = rng.integers(16, 66, n).astype(float)
    eligible = rng.random(n) < 0.7
    weight = rng.uniform(300, 900, n)
    group = rng.integers(1, 5, n)
    return de.People(hh_index, weight, eligible, age, n_hh), group


def cohorts(pp, group, years=4):
    """Exposure-rule shape: one probability per group, the same every year."""
    p = np.where(pp.eligible, 0.004 * group, 0.0)
    return np.tile(p, (years, 1))


def dyn(**kw):
    return de.HazardDynamics(de.hazard_state_probabilities(), **kw)


@pytest.mark.parametrize("share", yh.SHARES + (0.1,))
@pytest.mark.parametrize("pooled", (False, True))
def test_quota_is_conserved_in_every_year_and_pool(share, pooled):
    pp, group = people()
    p = cohorts(pp, group)
    r = yh.reallocate(p, pp.weight, pp.eligible, yh.is_young(pp.age), share, pool=group if pooled else None)
    w = pp.weight
    np.testing.assert_allclose((r.total * w).sum(axis=1), (p * w).sum(axis=1), rtol=1e-12)
    if pooled:  # the occupation mix of the quota does not move either
        for g in np.unique(group):
            np.testing.assert_allclose((r.total * w)[:, group == g].sum(axis=1), (p * w)[:, group == g].sum(axis=1),
                                       rtol=1e-12)
    assert r.total.sum(axis=0).max() <= 1 + 1e-12
    assert np.all(r.nonhire[:, ~yh.is_young(pp.age)] == 0)
    assert np.all(r.total[:, ~pp.eligible] == 0)
    assert r.realised_share(w) == pytest.approx(share, abs=1e-12)
    # cumulative probabilities stay monotone, so cohorts stay mutually exclusive
    assert np.all(np.diff(np.cumsum(r.total, axis=0), axis=0) >= 0)


def test_share_zero_changes_nothing():
    pp, group = people()
    p = cohorts(pp, group)
    r = yh.reallocate(p, pp.weight, pp.eligible, yh.is_young(pp.age), 0.0, pool=group)
    assert np.array_equal(r.layoff, p) and not r.nonhire.any()


def test_young_risk_scales_by_one_multiple_when_pooled_over_the_economy():
    pp, group = people()
    p = cohorts(pp, group)
    w, yg = pp.weight, yh.is_young(pp.age) & pp.eligible
    r = yh.reallocate(p, w, pp.eligible, yg, 0.5)
    mult = 1 + 0.5 * ((w * p[0]).sum() / (w * p[0])[yg].sum() - 1)
    np.testing.assert_allclose(r.total[0, yg], mult * p[0, yg], rtol=1e-12)
    np.testing.assert_allclose(r.total[0, pp.eligible & ~yg], 0.5 * p[0, pp.eligible & ~yg], rtol=1e-12)


def test_cap_binds_without_adding_to_the_quota():
    pp, group = people()
    p = cohorts(pp, group, years=10) * 2  # enough for the young to run out
    w, yg = pp.weight, yh.is_young(pp.age)
    r = yh.reallocate(p, w, pp.eligible, yg, 1.0)
    assert r.total.sum(axis=0).max() <= 1 + 1e-9
    np.testing.assert_allclose((r.total * w).sum(axis=1), (p * w).sum(axis=1), rtol=1e-12)
    assert r.realised[0, 0] == 1.0 and r.realised[-1, 0] < 1.0  # later years fall back to layoffs
    assert r.realised_share(w) < 1.0
    lower = yh.reallocate(p, w, pp.eligible, yg, 1.0, cap=0.6)
    assert lower.total.sum(axis=0).max() <= 0.6 + 1e-9 and lower.nonhire.any()
    assert lower.realised_share(w) < r.realised_share(w)


def test_rejects_bad_inputs():
    pp, group = people()
    p = cohorts(pp, group)
    with pytest.raises(ValueError):
        yh.reallocate(p, pp.weight, pp.eligible, yh.is_young(pp.age), 1.5)
    with pytest.raises(ValueError):
        yh.reallocate(p + 0.01, pp.weight, pp.eligible, yh.is_young(pp.age), 0.5)
    with pytest.raises(RuntimeError):
        yh.check(yh.Reallocation(p * 1.1, p * 0, np.zeros((4, 1)), (0,)), p, pp.weight)


def test_no_jsa_keeps_spells_and_drops_jsa():
    base = dyn(immediate_share=0.244)
    for lag in (0, 1, 3):
        a, b = base.year_states("18-24", lag), yh.NoJSA(base).year_states("18-24", lag)
        assert sum(b.values()) == pytest.approx(1.0, abs=1e-12)
        assert all(st.jsa_months == 0 for st in b)
        lps = lambda d: sum(pr * st.lost_pay_share for st, pr in d.items())  # noqa: E731
        assert lps(a) == pytest.approx(lps(b), abs=1e-12)
        for end in ("re", "out", "inactive"):
            assert sum(pr for st, pr in a.items() if st.end == end) == pytest.approx(
                sum(pr for st, pr in b.items() if st.end == end), abs=1e-12)
    assert yh.NoJSA(base).unemployed_share("18-24", 0) == base.unemployed_share("18-24", 0)


def engines(share, t_years=3, pooled=True):
    pp, group = people()
    p = cohorts(pp, group, years=t_years)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, p.sum(axis=0))  # the rank saved with the runs
    r = yh.reallocate(p, pp.weight, pp.eligible, yh.is_young(pp.age), share, pool=group if pooled else None)
    d = dyn(immediate_share=0.244)
    one = de.CohortEngine(pp, p, rank, 3, d, masks=de.pair_masks(3))
    two = yh.TwoChannelEngine(pp, r.layoff, r.nonhire, rank, 3, d, yh.NoJSA(d), masks=de.pair_masks(3))
    return pp, p, r, one, two


def test_two_channel_engine_with_share_zero_is_the_engine():
    pp, p, r, one, two = engines(0.0)
    for t in range(3):
        a, b = dict(one.weights(t)), dict(two.weights(t))
        assert a.keys() == b.keys()
        for k in a:
            np.testing.assert_allclose(a[k], b[k], atol=1e-13)
        np.testing.assert_allclose(one.lost_pay_share(t), two.lost_pay_share(t), atol=1e-13)
        assert one.unemployed(t) == pytest.approx(two.unemployed(t), rel=1e-12)


@pytest.mark.parametrize("share", (0.5, 1.0))
def test_two_channel_engine_weights_and_stocks(share):
    pp, p, r, one, two = engines(share)
    w = pp.weight
    for t in range(3):
        total = np.zeros(pp.n_hh)
        jsa_mass = 0.0
        for (b, m, st), hw in two.weights(t):
            total += hw
            if st is not None and st.jsa_months:
                jsa_mass += hw.sum()
        np.testing.assert_allclose(total, 1.0, atol=1e-12)  # gate U1
        # same head count displaced and, with the same spells, the same unemployed stock
        assert (w * two.displaced_by(t)).sum() == pytest.approx((w * one.displaced_by(t)).sum(), rel=1e-12)
        assert two.unemployed(t) == pytest.approx(one.unemployed(t), rel=1e-9)
        assert two.stock(t, "inactive") == pytest.approx(one.stock(t, "inactive"), rel=1e-9)
        # the saved runs it reads are a subset of the ones the main case reads
        assert de.runs_needed(k for k, _ in two.weights(t)) <= set(
            (b, m, rt) for b in two.masks for m in de.MODES for rt in ("out_jsa", "out", "re", "tax3", "tax6", "tax9", "tax12"))
        if share == 1.0:  # every displaced person is a non-hire: nobody draws JSA
            assert jsa_mass == 0.0
    # JSA months paid fall in proportion to the share moved (lag-0 cohort only)
    states, Q = two.person_state_distribution(0)
    states1, Q1 = one.person_state_distribution(0)
    jsa = lambda S, QQ, e: float((w * e.displaced_by(0) * (QQ @ np.array([s.jsa_months for s in S]))).sum())  # noqa: E731
    assert jsa(states, Q, two) == pytest.approx((1 - share) * jsa(states1, Q1, one), rel=1e-9)


def test_person_states_mix_the_two_channels():
    pp, p, r, one, two = engines(0.5, pooled=False)
    states, Q = two.person_state_distribution(1)
    np.testing.assert_allclose(Q[two.displaced_by(1) > 0].sum(axis=1), 1.0, atol=1e-12)
    old = pp.eligible & ~yh.is_young(pp.age) & (p[0] > 0)
    s1, Q1 = one.person_state_distribution(1)
    for j, st in enumerate(states):  # people over 24 are layoffs only: their states are the main case's
        ref = Q1[old, s1.index(st)] if st in s1 else 0.0
        np.testing.assert_allclose(Q[old, j], ref, atol=1e-12)


def test_rho_that_holds_survivor_pay():
    rate, base, saved, kappa = 0.0015, 9.0e11, 9.0e9, 1.0
    assert yh.rho_holding_survivor_pay(rate, base, saved, kappa) == pytest.approx(0.15)
    # lower-paid young workers: less pay displaced, so a higher share keeps the same survivor pay
    assert yh.rho_holding_survivor_pay(rate, base, 0.8 * saved, kappa) == pytest.approx(0.15 / 0.8)
    with pytest.raises(ValueError):
        yh.rho_holding_survivor_pay(rate, base, 0.0, kappa)
