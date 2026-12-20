"""Unit tests for the multi-year cohort engine (item B), on fakes only."""
from __future__ import annotations

import itertools
from types import SimpleNamespace

import numpy as np
import pytest

from statesim import engine as se
from statesim import results as sr
from uk_ai_study.dynamics import engine as de
from uk_ai_study.dynamics import paths as dp


# ------------------------------------------------------------------ fakes
def toy_people(seed=0):
    """Six households; household 0 has three eligible employees."""
    hh_index = np.array([0, 0, 0, 0, 1, 1, 2, 3, 3, 4, 5, 5])
    eligible = np.array([1, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1, 0], bool)
    rng = np.random.default_rng(seed)
    weight = rng.uniform(500, 1500, len(hh_index))
    age = np.array([30, 22, 55, 70, 40, 17, 62, 28, 5, 45, 33, 8], float)
    return de.People(hh_index=hh_index, weight=weight, eligible=eligible, age=age, n_hh=6)


def toy_p(pp, scale=1.0):
    base = np.array([0.30, 0.10, 0.20, 0, 0.25, 0.15, 0.05, 0.40, 0, 0.12, 0.33, 0])
    return np.where(pp.eligible, base * scale, 0.0)


def fake_runs(n_hh, keys, seed=1):
    rng = np.random.default_rng(seed)
    out = {}
    for k in keys:
        h = rng.uniform(5e3, 6e4, n_hh)
        out[k] = {"gov_balance": rng.normal(0, 5e3, n_hh), "household_benefits": rng.uniform(0, 8e3, n_hh),
                  "hbai_household_net_income": h, "equiv_hbai_household_net_income": h / rng.uniform(1, 2, n_hh),
                  "hbai_household_net_income_ahc": h - rng.uniform(0, 4e3, n_hh),
                  "equiv_hbai_household_net_income_ahc": (h - 2e3) / 1.5,
                  "poverty_threshold_bhc": np.full(n_hh, 18e3), "poverty_threshold_ahc": np.full(n_hh, 15e3)}
    return out


# ------------------------------------------------------------------ dynamics off
def test_dynamics_off_reproduces_statesim_lost_pay_share():
    dyn = de.SpellWeightsDynamics()
    lps = sum(p * st.lost_pay_share for st, p in dyn.year_states("25-49", 0).items())
    assert lps == pytest.approx(se.lost_pay_share(), abs=1e-12)
    assert lps == pytest.approx(0.436, abs=5e-4)
    # one cohort, spells inside the year: engine person-level lost pay = p x 0.436
    pp = toy_people()
    p = toy_p(pp)
    eng = de.CohortEngine(pp, p[None, :], de.rank_by_probability(pp.hh_index, pp.eligible, p), 4, dyn)
    np.testing.assert_allclose(eng.lost_pay_share(0), p * se.lost_pay_share(), atol=1e-12)


def test_hazard_stub_matches_round4_spells():
    dyn = de.HazardDynamics(de.hazard_state_probabilities())
    ys = dyn.year_states("25-49", 0)
    lps = sum(p * st.lost_pay_share for st, p in ys.items())
    assert lps == pytest.approx(0.436, abs=1e-3)
    # tent-binned months out reproduce statesim's spell weights, not just the mean
    by_s = {}
    for st, p in ys.items():
        by_s[st.months_out] = by_s.get(st.months_out, 0.0) + p
    for s, w in se.SPELL_WEIGHTS.items():
        assert by_s[s] == pytest.approx(w, abs=2e-3)
    assert 12 * dyn.unemployed_share("25-49", 0) == pytest.approx(4.48, abs=0.01)
    assert dyn.check("25-49", 0) == 0.0


def test_dynamics_off_weights_equal_statesim_combos():
    """Single 7% cohort with dynamics off reproduces statesim.results on fake saved runs."""
    pp = toy_people()
    p = toy_p(pp)
    K, n_hh = 3, pp.n_hh
    rank = se.within_household_rank(pp.hh_index, pp.eligible)
    keys = [f"s{b:02d}_{m}_{r}" for b in range(2 ** K) for m in ("flag", "claim")
            for r in ("out_jsa", "out", "re", "tax3", "tax6", "tax9", "tax12")]
    runs = fake_runs(n_hh, keys)
    base = fake_runs(n_hh, ["b"])["b"]
    base.update(hh_w=np.linspace(100, 300, n_hh), hh_n=np.arange(1, n_hh + 1, dtype=float))
    st = SimpleNamespace(pp={"hh_index": pp.hh_index, "rank": rank}, K=K, n_hh=n_hh,
                         cfg={"modes": ["flag", "claim"]}, base=base,
                         run=lambda k: runs[k], has=lambda k: k in runs)
    spells = {str(k): v for k, v in se.SPELL_WEIGHTS.items()}
    ref = sr.summarise(st, sr.combos(st, p, spells, se.TAKEUP_Q))
    eng = de.CohortEngine(pp, p[None, :], rank, K, de.SpellWeightsDynamics())
    got = sr.summarise(st, de.outcome_stream(eng.weights(0), lambda b, m, r: runs[f"s{b:02d}_{m}_{r}"]))
    for k in ref:
        assert got[k] == pytest.approx(ref[k], rel=1e-9, abs=1e-12), k


# ------------------------------------------------------------------ probabilities
@pytest.mark.parametrize("masks", ["full", "single", "pair"])
def test_household_weights_sum_to_one(masks):
    pp = toy_people()
    path = dp.linear_path(annual=0.04, years=dp.HORIZON[:4])
    p_ref = toy_p(pp, 4.0)
    cohorts = de.cohort_probabilities(lambda c: toy_p(pp) * c / 0.16, path.cumulative)
    K = 3
    m = {"full": de.full_masks(K), "single": de.single_masks(K), "pair": de.pair_masks(K)}[masks]
    eng = de.CohortEngine(pp, cohorts, de.rank_by_probability(pp.hh_index, pp.eligible, p_ref), K,
                          de.HazardDynamics(de.hazard_state_probabilities()), masks=m,
                          q=0.6)
    claims = de.persistent_claim(lambda e, mo, f, prior=None: np.where(f, 1.0, 0.6) if prior is None
                                 else np.maximum(prior, 0.5), [None] * len(path), [None] * len(path),
                                 np.arange(pp.n_hh) % 2 == 0)
    for t in range(len(path)):
        tot = np.zeros(pp.n_hh)
        for (b, mode, st), w in eng.weights(t, claim=claims[t]):
            assert b in m and np.all(w >= 0)
            tot += w
        np.testing.assert_allclose(tot, 1.0, atol=1e-12)
        ys_tot = sum(de.HazardDynamics(de.hazard_state_probabilities()).year_states("18-24", t).values())
        assert ys_tot == pytest.approx(1.0, abs=1e-12)


def test_cohort_probabilities_partition():
    pp = toy_people()
    cum = dp.logistic_path(total=0.7, years=dp.HORIZON[:5]).cumulative
    coh = de.cohort_probabilities(lambda c: np.minimum(1.0, toy_p(pp) * c / 0.25), cum)
    assert np.all(coh >= 0)
    np.testing.assert_allclose(coh.sum(axis=0), np.minimum(1.0, toy_p(pp) * cum[-1] / 0.25))
    with pytest.raises(ValueError):
        de.cohort_probabilities(lambda c: toy_p(pp) * (1 - c), [0.1, 0.2])


def test_cohort_stacking_equals_brute_force():
    """Exact enumeration of every person's (cohort, year state) on a toy table."""
    pp = de.People(hh_index=np.array([0, 1, 1, 2, 2]), weight=np.ones(5),
                   eligible=np.ones(5, bool), age=np.array([30, 20, 52, 40, 66.0]), n_hh=3)
    cohorts = np.array([[0.10, 0.05, 0.20, 0.15, 0.08],
                        [0.07, 0.12, 0.03, 0.10, 0.06],
                        [0.05, 0.02, 0.09, 0.04, 0.11]])

    def sp(band, m):  # band-specific hazards with an inactivity split
        h = {"16-17": 0.3, "18-24": 0.25, "25-49": 0.2, "50-64": 0.1, "65+": 0.08}[band]
        s = np.exp(-h * m)
        return {"out": s, "reemployed": 0.8 * (1 - s), "inactive": 0.2 * (1 - s)}

    dyn = de.HazardDynamics(sp, pay_factor=lambda L: 0.85 + 0.05 * min(L, 1), steps_per_month=2)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, cohorts.sum(axis=0))
    eng = de.CohortEngine(pp, cohorts, rank, 2, dyn)
    band = de.age_band(pp.age)
    g = lambda st: 0.0 if st is None else st.lost_pay_share ** 2 + st.jsa_months  # noqa: E731
    h = lambda st: 0.0 if st is None else np.exp(-st.months_out / 5) * st.pay_factor  # noqa: E731
    for t in range(3):
        # brute force: each person independently none, or (cohort c, state j)
        per = []
        for i in range(5):
            opts = [(None, 1 - cohorts[: t + 1, i].sum())]
            for c in range(t + 1):
                opts += [(st, cohorts[c, i] * pr) for st, pr in dyn.year_states(band[i], t - c).items()]
            per.append(opts)
        brute = np.zeros(3)
        for hh in range(3):
            members = np.flatnonzero(pp.hh_index == hh)
            for combo in itertools.product(*[per[i] for i in members]):
                pr = np.prod([c[1] for c in combo])
                sts = [c[0] for c in combo]
                # nonlinear for one-member households, additive otherwise
                brute[hh] += pr * (h(sts[0]) if len(members) == 1 else sum(g(s) for s in sts))
        got = np.zeros(3)
        for (b, m, st), w in eng.weights(t):
            n_disp = np.array([sum((b >> r) & 1 for r in range(2) if np.any((pp.hh_index == hh) & (rank == r)))
                               for hh in range(3)])
            single = np.array([1, 0, 0], bool)
            got += w * np.where(single, h(st) if st is not None else h(None), n_disp * g(st))
        np.testing.assert_allclose(got, brute, rtol=1e-10, atol=1e-14)


def test_rule_probabilities_equal_statesim_at_rate():
    rng = np.random.default_rng(3)
    n = 400
    hh_index = np.repeat(np.arange(160), 3)[:n]
    earnings = np.where(rng.uniform(size=n) < 0.7, rng.lognormal(10, 0.6, n), 0.0)
    employed = earnings > 0
    sector = np.where(rng.uniform(size=n) < 0.2, "PUBLIC", "PRIVATE")
    eligible = employed & (sector != "PUBLIC")
    group = rng.integers(1, 10, n).astype(float)
    exposure = (group - 5) / 3 + 0.0
    age = rng.integers(16, 66, n).astype(float)
    weight = rng.uniform(800, 1200, n)
    st = SimpleNamespace(pp={"eligible": eligible, "weight": weight, "group": group, "age": age,
                             "earnings": earnings}, exposure=exposure, employed=employed)
    for rule in sr.RULES:
        ref = sr.rule_probabilities(st, rule)
        got = de.rule_probabilities(rule, sr.RATE, weight=weight, eligible=eligible, employed=employed,
                                    group=group, exposure=exposure, age=age, earnings=earnings)
        np.testing.assert_allclose(got, ref, rtol=1e-12, atol=1e-15, err_msg=rule)
        # monotone in the rate, so cohort differences are non-negative
        cum = dp.linear_path().cumulative
        incl = lambda c, rule=rule: de.rule_probabilities(rule, c, weight=weight, eligible=eligible,  # noqa: E731
                                                          employed=employed, group=group, exposure=exposure,
                                                          age=age, earnings=earnings)
        coh = de.cohort_probabilities(incl, cum)
        assert float((coh.sum(axis=0) * weight)[employed].sum()) == pytest.approx(
            0.07 * weight[employed].sum(), rel=1e-9)


# ------------------------------------------------------------------ coverage, account, outcomes
def test_coverage_gaps():
    pp = toy_people()
    p = toy_p(pp)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, p)
    assert rank[0] == 0 and rank[2] == 1 and rank[1] == 2  # descending p within household 0
    eng = de.CohortEngine(pp, p[None, :], rank, 2, de.SpellWeightsDynamics(), masks=de.single_masks(2))
    cov = eng.coverage(0)
    assert cov["rank_gap"] == pytest.approx(pp.weight[1] * p[1])
    # second-order: households 0, 1 and 3 (two ranked eligible members) both displaced
    expect = 0.0
    for a, b in [(0, 2), (4, 5)]:
        expect += p[a] * p[b] * pp.weight[b]
    assert cov["second_order_gap"] == pytest.approx(expect)
    full = de.CohortEngine(pp, p[None, :], rank, 2, de.SpellWeightsDynamics()).coverage(0)
    assert full["second_order_gap"] == 0.0


def test_account_dynamics_off_matches_statesim_closed_account():
    pp = toy_people()
    p = toy_p(pp)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, p)
    e = np.linspace(1e4, 6e4, 12)
    ni, pen, th = 0.1 * e, 0.03 * e, np.linspace(0.5, 1.5, 12)
    eng = de.CohortEngine(pp, p[None, :], rank, 4, de.SpellWeightsDynamics())
    acc = eng.account(0, dp.single_cohort_path(), earnings=e, employer_ni=ni, employer_pension=pen,
                      complementarity=th, baseline_dividends=1e6)
    el, w = pp.eligible, pp.weight
    saved = float((w * p * se.lost_pay_share() * (e + ni + pen))[el].sum())
    th_bar = float((th * w)[el].sum() / w[el].sum())
    paid = float((w * (1 - p) * 0.026 * th / th_bar * e * 1.15)[el].sum())
    ref = se.closed_account(saved, paid, uk_share=se.ROUND4_UK_SHARE)
    assert acc["labour_cost_saved"] == pytest.approx(saved)
    assert acc["survivor_uplift_paid"] == pytest.approx(paid)
    assert acc["corporation_tax"] == pytest.approx(ref["corporation_tax"])
    assert acc["dividend_factor"] == pytest.approx(1 + ref["uk_household_payout"] / 1e6)


def test_benefit_mix_generalises_statesim():
    for s in (0, 3, 6, 9, 12):
        assert de.benefit_mix(s, min(s, 6), 1.0, 2.0, 5.0) == pytest.approx(se.benefit_mix(s, 1.0, 2.0, 5.0))
    assert de.benefit_mix(12, 0, 1.0, 2.0, 5.0) == pytest.approx(2.0)
    with pytest.raises(ValueError):
        de.benefit_mix(3, 6, 1.0, 2.0, 5.0)


def test_runs_needed_per_mask():
    keys = [(1, m, st) for m in ("flag", "claim") for st in de.SpellWeightsDynamics().year_states("x", 0)]
    need = de.runs_needed(keys + [(0, "flag", None)])
    assert len(need) == 1 + 2 * 7  # out_jsa, out, re, tax3/6/9/12 per mode, plus the b=0 run


# ------------------------------------------------------------------ paths and magnitudes
def test_paths():
    lin = dp.linear_path()
    assert lin.displacement == pytest.approx((0.007,) * 10)
    assert lin.cumulative[-1] == pytest.approx(0.07)
    assert lin.survivor_uplift(0) == pytest.approx(0.0026)
    assert lin.survivor_uplift(9) == pytest.approx(0.026)
    assert lin.simulation_period(9) == 2032 and lin.simulation_period(2) == 2029
    assert not lin.is_projection(4) and lin.is_projection(5)
    lg = dp.logistic_path()
    assert lg.cumulative[-1] == pytest.approx(0.07)
    assert sum(lg.displacement[:5]) == pytest.approx(0.0562, abs=1e-4)  # 80% done by year 5
    assert max(lg.displacement) == pytest.approx(0.01394, abs=1e-5)  # peak 1.4% in years 3-4
    assert all(d >= 0 for d in lg.displacement)
    sc = dp.single_cohort_path()
    assert sc.survivor_uplift(0) == pytest.approx(0.026)


def test_magnitudes_steady_state_stock():
    employees = 29.0e6
    assert 0.007 * employees == pytest.approx(203_000)
    pp = de.People(hh_index=np.array([0]), weight=np.array([employees]), eligible=np.array([True]),
                   age=np.array([35.0]), n_hh=1)
    cohorts = np.full((10, 1), 0.007)
    eng = de.CohortEngine(pp, cohorts, np.array([0]), 1, de.HazardDynamics(de.hazard_state_probabilities()))
    stock = eng.unemployed(9)
    mean_months = 4.479 + np.exp(-0.206 * 6 - 0.192 * 6) / 0.068  # integral of S to infinity
    assert stock == pytest.approx(203_000 * mean_months / 12, rel=0.02)  # ~98,000
    assert 90_000 < stock < 100_000
    assert stock / 33.9e6 * 100 == pytest.approx(0.3, abs=0.05)  # ~+0.3pt on the labour force


def test_persistent_claim_never_remixes():
    calls = []

    def f(ent, months, flag, prior=None):
        calls.append(prior is None)
        cur = np.where(ent > 0, np.where(flag, 1.0, 0.75 * (1 - 0.1 * months / 12)), 0.0)
        return cur if prior is None else np.where(ent > 0, np.maximum(prior, cur), 0.0)

    flag = np.array([True, False, False])
    ent = [np.array([1.0, 1.0, 0.0]), np.array([1.0, 1.0, 1.0]), np.array([1.0, 0.0, 1.0])]
    months = [np.zeros(3), np.full(3, 12.0), np.full(3, 24.0)]
    q = de.persistent_claim(f, ent, months, flag)
    assert calls == [True, False, False]
    np.testing.assert_allclose(q[0], [1.0, 0.75, 0.0])
    np.testing.assert_allclose(q[1], [1.0, 0.75, 0.675])  # carried forward, not re-mixed down
    np.testing.assert_allclose(q[2], [1.0, 0.0, 0.675])


def test_hazard_year_states_by_lag():
    dyn = de.HazardDynamics(de.hazard_state_probabilities())
    y1 = dyn.year_states("25-49", 1)
    assert all(st.jsa_months == 0 for st in y1)  # JSA exhausted after the first year
    s12 = np.exp(-0.206 * 6 - 0.192 * 6)
    assert y1[de.YearState(0, 0, "re", 0.9)] >= 1 - s12  # re-employed at the start, plus early exits
    mean_out = sum(p * st.months_out for st, p in y1.items())
    assert mean_out == pytest.approx(s12 * (1 - np.exp(-0.068 * 12)) / 0.068, rel=2e-3)
    assert de.run_type(de.YearState(12, 0, "out")) == "out"
    assert de.run_type(de.YearState(12, 6, "out")) == "tax12"
    keys = [(1, m, st) for m in ("flag", "claim") for lag in range(3) for st in dyn.year_states("x", lag)]
    assert {r for _, _, r in de.runs_needed(keys)} <= {"out_jsa", "out", "re", "tax3", "tax6", "tax9", "tax12"}


def test_dynamics_off_weights_sum_to_spell_total():
    """Dynamics off keeps statesim's raw SPELL_WEIGHTS (sum 0.999999): U1's tolerance must allow it."""
    pp = toy_people()
    p = toy_p(pp)
    eng = de.CohortEngine(pp, p[None, :], de.rank_by_probability(pp.hh_index, pp.eligible, p), 3,
                          de.SpellWeightsDynamics(), masks=de.pair_masks(3))
    tot = np.zeros(pp.n_hh)
    for _, w in eng.weights(0):
        tot += w
    gap = abs(1 - sum(se.SPELL_WEIGHTS.values()))
    assert gap > 1e-12
    assert np.abs(tot - 1).max() <= 1e-12 + gap
