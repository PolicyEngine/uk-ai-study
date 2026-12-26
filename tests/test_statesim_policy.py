"""Tests for statesim/policy.py on synthetic data (no Microcosm)."""
from types import SimpleNamespace

import numpy as np
import pytest

from statesim import engine, evidence as ev, policy


def toy():
    # three households: two workers, one worker, none
    hh = np.array([0, 0, 1, 2])
    earn = np.array([20_000.0, 60_000.0, 24_000.0, 0.0])
    emp = earn > 0
    pp = {"hh_index": hh, "rank": engine.within_household_rank(hh, emp), "earnings": earn}
    y = np.array([50_000.0, 18_000.0, 9_000.0])
    base = {"hh_w": np.ones(3), "hh_n": np.array([2.0, 1.0, 1.0]), "hbai_household_net_income": y,
            "equiv_hbai_household_net_income": y / [1.5, 1, 1], "hbai_household_net_income_ahc": y - 5_000,
            "equiv_hbai_household_net_income_ahc": (y - 5_000) / [1.4, 1, 1]}
    return SimpleNamespace(pp=pp, base=base, K=2, n_hh=3, run=lambda key: base)


def test_transfer_is_half_of_pay_capped_and_prorated():
    st = toy()
    assert policy.r1_transfer(st, 0, 12) == pytest.approx([0, 0, 0])
    assert policy.r1_transfer(st, 1, 12) == pytest.approx([10_000, 12_000, 0])
    assert policy.r1_transfer(st, 2, 12) == pytest.approx([15_000, 0, 0])  # capped
    assert policy.r1_transfer(st, 3, 6) == pytest.approx([12_500, 6_000, 0])
    assert policy.r1_transfer(st, 3, 0) == pytest.approx([0, 0, 0])


def test_transfer_costs_and_raises_income_pound_for_pound():
    st = toy()
    fac, fac_a = policy.factors(st)
    assert fac == pytest.approx([1 / 1.5, 1, 1])
    o = {"gov": np.zeros(3), "eq": np.ones(3), "eqa": np.ones(3)}
    r = policy.add_transfer(o, np.array([300.0, 10, 0]), fac, fac_a)
    assert r["gov"] == pytest.approx([-300, -10, 0])
    assert r["eq"] == pytest.approx([201, 11, 1])


def test_states_line_up_with_evidence_combos(monkeypatch):
    """The transfer for each yielded outcome must belong to that state and spell."""
    st, seen = toy(), []
    monkeypatch.setattr(ev, "household", lambda s, b, m, sp, j: {"gov": np.zeros(3), "eq": np.full(3, 100.0 * b + sp), "eqa": np.zeros(3)})
    monkeypatch.setattr(policy, "r1_transfer", lambda s, b, sp: seen.append((b, sp)) or np.zeros(3))
    p = np.array([.1, .2, .3, 0])
    total = 0
    for wt, o, _ in policy.paired(st, None, p, engine.SPELL_WEIGHTS, None, 0.0):
        b, sp = seen[-1]
        assert o["eq"][0] == 100 * b + sp
        total = total + wt
    assert total == pytest.approx(np.ones(3))


def test_reform_is_passed_on_and_restored(monkeypatch):
    calls = []
    fake = lambda *a, reform=None, **k: calls.append(reform)  # noqa: E731
    monkeypatch.setattr(policy.shocks, "build_shocked_simulation", fake)
    with policy.with_reform({"x": 1}):
        policy.shocks.build_shocked_simulation(None)
    assert calls == [{"x": 1}] and policy.shocks.build_shocked_simulation is fake
