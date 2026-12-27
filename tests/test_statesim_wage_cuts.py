"""Tests for statesim/wage_cuts.py on synthetic data (no Microcosm)."""
from types import SimpleNamespace

import numpy as np
import pytest

from statesim import engine, evidence as ev, ni, wage_cuts as wc

RATES = ni.Rates(12_000, 48_000, 0.08, 0.02, 5_000, 0.15, 48_000)


def toy(monkeypatch=None):
    hh = np.array([0, 0, 0, 1, 2])
    earn = np.array([20_000.0, 60_000.0, 10_000.0, 24_000.0, 0.0])
    emp = earn > 0
    pp = {"hh_index": hh, "rank": engine.within_household_rank(hh, emp), "earnings": earn, "age": np.full(5, 40), "weight": np.full(5, 2.0),
          "eligible": emp, "sector": np.array(["PRIVATE", "PUBLIC", "PRIVATE", "PRIVATE", "NONE"]),
          "employer_ni": 0.15 * np.clip(earn - 5_000, 0, None), "employer_pension": 0.03 * earn,
          "dividends": np.array([0, 0, 0, 0, 1e6]), "pay_change": np.zeros(5)}
    st = SimpleNamespace(pp=pp, K=2, n_hh=3, cfg={"penalty": 0.106}, employed=emp, ni_rates=RATES)
    if monkeypatch:
        monkeypatch.setattr(ev, "probabilities", lambda s, rule="exposure", *a: np.array([.1, .05, .1, .2, 0]))
    return st


def test_cut_equals_expected_loss_and_skips_people_not_enumerated(monkeypatch):
    st = toy(monkeypatch)
    lost = engine.lost_pay_share(engine.SPELL_WEIGHTS, 0.106)
    assert wc.cuts(st, wc._V) == pytest.approx(np.array([.1, .05, 0, .2, 0]) * lost)
    assert wc.cuts(st, wc.VARIANTS["full_year"]) == pytest.approx([.1, .05, 0, .2, 0])


def test_expected_loss_matches_the_job_loss_states(monkeypatch):
    """Sum over states and spells of pay lost = the pay cut, household by household."""
    st = toy(monkeypatch)
    pp, p = st.pp, ev.probabilities(st)
    probs = engine.state_probabilities(p, pp["hh_index"], pp["rank"], st.K, st.n_hh)
    lost = np.zeros(st.n_hh)
    for b in range(2 ** st.K):
        m = engine.state_mask(pp["rank"], b, st.K)
        pay = np.bincount(pp["hh_index"], weights=np.where(m, pp["earnings"], 0), minlength=st.n_hh)
        for s, ws in engine.SPELL_WEIGHTS.items():
            lost += probs[b] * ws * pay * (s / 12 + (12 - s) / 12 * 0.106)
    cut = np.bincount(pp["hh_index"], weights=wc.cuts(st, wc._V) * pp["earnings"], minlength=st.n_hh)
    assert cut == pytest.approx(lost)


def test_account_counts_private_saving_only_and_scales_with_kept(monkeypatch):
    st = toy(monkeypatch)
    cut = np.array([.1, .05, 0, .2, 0])
    a = wc.account(st, cut, 1.0)
    assert a["labour_cost_saved"] == pytest.approx(2 * (2_000 * 1.18 + 4_800 * 1.18))
    assert a["public_employer_ni"] == pytest.approx(2 * 0.15 * 3_000)
    assert a["corporation_tax"] == pytest.approx(0.25 * a["labour_cost_saved"])
    assert wc.account(st, cut, 0.0)["dividend_factor"] == 1
    assert wc.account(st, cut, 0.3)["corporation_tax"] == pytest.approx(0.3 * a["corporation_tax"])
    assert wc.account(st, cut, 1.0, "fixed")["labour_cost_saved"] == pytest.approx(2 * (2_000 + 4_800) * 1.15)


def test_pence_split_adds_up():
    z = np.zeros(2)
    base = {"income_tax": z + 100, "national_insurance": z + 50, "ni_employer": z + 40, "household_benefits": z, "gov_balance": z + 190}
    new = {"income_tax": z + 70, "national_insurance": z + 40, "ni_employer": z + 25, "household_benefits": z + 5, "gov_balance": z + 130}
    d = wc.pence(base, new, np.ones(2), 200.0)
    assert (d["income_tax"], d["employee_ni"], d["employer_ni"], d["benefits"], d["total"]) == pytest.approx((30, 10, 15, 5, 60))
    assert d["other"] == pytest.approx(0)
