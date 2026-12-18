"""Tests for statesim/evidence.py on synthetic data (no Microcosm)."""
from types import SimpleNamespace

import numpy as np
import pytest

from statesim import engine, evidence as ev, results


def toy(n=400, seed=0):
    rng = np.random.default_rng(seed)
    group = rng.integers(1, 5, n).astype(float)
    expo = np.array([0, .6, .7, -.3, -.7])[group.astype(int)]
    theta = np.array([0, .67, .54, .62, .55])[group.astype(int)]
    earn = rng.lognormal(10.3, .5, n)
    pp = dict(weight=rng.uniform(50, 500, n), group=group, age=rng.uniform(18, 66, n), earnings=earn,
              eligible=np.ones(n, bool), sector=np.where(rng.random(n) < .25, "PUBLIC", "PRIVATE"),
              complementarity=theta, dividends=np.full(n, 100.0), employer_ni=.15 * np.clip(earn - 5000, 0, None),
              employer_pension=.05 * earn, pay_change=np.zeros(n))
    return SimpleNamespace(pp=pp, exposure=expo, employed=np.ones(n, bool), cfg={"penalty": .1})


@pytest.mark.parametrize("rule", results.RULES)
@pytest.mark.parametrize("ratio", [0.0, 0.5, 1.0])
def test_quota_holds_for_every_rule_and_ratio(rule, ratio):
    st = toy()
    p = ev.probabilities(st, rule, ratio)
    assert p @ st.pp["weight"] == pytest.approx(.07 * st.pp["weight"].sum())
    assert p.min() >= 0 and p.max() <= 1


def test_public_workers_face_half_the_odds_within_an_occupation():
    st = toy()
    p, pub = ev.probabilities(st), st.pp["sector"] == "PUBLIC"
    for k in (1, 2, 3):
        g = st.pp["group"] == k
        assert p[g & pub].max() == pytest.approx(.5 * p[g & ~pub].max())


def test_ratio_zero_matches_the_private_only_rule():
    st = toy()
    old = SimpleNamespace(pp={**st.pp, "eligible": st.pp["sector"] != "PUBLIC"}, exposure=st.exposure, employed=st.employed)
    for rule in results.RULES:
        assert np.allclose(ev.probabilities(st, rule, 0.0), results.rule_probabilities(old, rule))


def pattern(floor):
    st = toy()
    pp, p = st.pp, ev.probabilities(st)
    s = st.exposure - st.exposure.min()
    priv = pp["sector"] != "PUBLIC"
    d = ev.pay_pattern(pp["weight"], pp["earnings"], p, s, pp["complementarity"], pp["group"], priv, floor)
    return st, p, priv, d


def test_pay_pattern_nets_to_zero_with_the_cap_and_spares_unexposed_and_public():
    st, p, priv, d = pattern(np.zeros(400))
    bill = st.pp["weight"] * (1 - p) * st.pp["earnings"]
    assert (d * bill).sum() / bill.sum() == pytest.approx(0, abs=1e-10)
    assert np.abs(d).max() == pytest.approx(ev.PAY_CAP)
    g = st.pp["group"]
    assert not d[g == 4].any() and not d[~priv].any()
    assert (d[(g == 1) & priv] > 0).all() and (d[(g == 2) & priv] < 0).all()


def test_pay_pattern_respects_the_minimum_wage_floor():
    floor = np.full(400, 28000.0)
    st, p, priv, d = pattern(floor)
    e = st.pp["earnings"]
    assert (e * (1 + d) >= np.minimum(e, floor) - 1e-6).all()
    bill = st.pp["weight"] * (1 - p) * e
    assert (d * bill).sum() / bill.sum() == pytest.approx(0, abs=1e-10)


def test_jsa_rates_and_pension_deduction():
    got = ev.jsa_weekly(np.array([24, 25, 40, 40, 40]), np.array([1, 1, 1, 1, 0], bool),
                        np.array([0, 0, 60 * 52, 500 * 52, 0.0]))
    assert got == pytest.approx([78.30, 98.90, 88.90, 0, 0])


def test_account_splits_private_profit_from_public_saving():
    st = toy()
    p = ev.probabilities(st)
    a, b = ev.account(st, p, kept=1.0), ev.account(st, p, kept=.3)
    assert b["corporation_tax"] == pytest.approx(.3 * a["corporation_tax"])
    assert b["public_pay_saved"] == pytest.approx(.3 * a["public_pay_saved"])
    assert b["public_employer_ni"] == a["public_employer_ni"] > 0
    none = ev.account(st, ev.probabilities(st, public_ratio=0.0))
    assert none["public_pay_saved"] == none["public_employer_ni"] == none["public_displaced_m"] == 0
    full = ev.account(st, p, spells={12: 1.0})
    pub = st.pp["sector"] == "PUBLIC"
    assert full["public_employer_ni"] == pytest.approx((st.pp["weight"] * p * st.pp["employer_ni"])[pub].sum())


def test_jsa_and_uc_claims_are_states_not_averages():
    """Poverty counts the claim that lifts income over the line, not mean income."""
    def out(y):
        a = np.array([float(y)])
        return dict(gov_balance=-a, household_benefits=a, hbai_household_net_income=a, hbai_household_net_income_ahc=a,
                    equiv_hbai_household_net_income=a, equiv_hbai_household_net_income_ahc=a,
                    poverty_threshold_bhc=np.array([10.]), poverty_threshold_ahc=np.array([10.]))
    runs = {"s00_all": out(20)}
    for m, extra in (("flag", 0), ("claim", 3)):
        for k in ("re", "out", "taxnj12"):
            runs[f"s01_{m}_{k}"] = out(4 + extra)
        for k in ("out_jsa", "tax12"):
            runs[f"s01_{m}_{k}"] = out(12 + extra)
    st = SimpleNamespace(K=1, n_hh=1, run=runs.__getitem__, pp=dict(hh_index=np.array([0]), rank=np.array([0])),
                         base=dict(hh_w=np.array([1.]), hh_n=np.array([1.]), **out(20)))
    items = list(ev.combos(st, np.array([.5]), {12: 1.0}, q=.75, jsa_q=.6))
    assert sum(w[0] for w, _ in items) == pytest.approx(1)
    r = results.summarise(st, iter(items))
    # JSA is paid for 6 of 12 months: flag (12+4)/2 = 8 poor; claim (15+7)/2 = 11 not poor
    assert r["pov_bhc_pp"] == pytest.approx(100 * .5 * (1 - .6 * .75))


def test_round4_defaults_are_untouched():
    assert (engine.TAKEUP_Q, engine.UK_SHARE, engine.CT_RATE, engine.PAYOUT) == (.75, .5, .25, .5)
