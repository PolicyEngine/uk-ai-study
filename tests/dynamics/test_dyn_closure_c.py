"""Settable closed-account parameters (kappa, price phase-in, payout, s) and
closure (c), NOT pre-registered. Fakes only; the defaults must reproduce the
round-4 account exactly."""
from __future__ import annotations

import json
import math
from dataclasses import asdict

import numpy as np
import pytest

from uk_ai_study.dynamics import closure as ec
from uk_ai_study.dynamics import engine as de
from uk_ai_study.dynamics import paths as dp

from test_dyn_wiring import _fake_year, c_dyn, fake_people, rp


# ------------------------------------------------------------------ closure.account
def _old_account(saved, survivor, p):
    """The account as it was before kappa and the phase-in (frozen copy)."""
    net = saved - survivor
    price = p.pi * net
    leakage = (1.0 - p.phi) * (1.0 - p.pi) * net
    profit = p.phi * (1.0 - p.pi) * net
    tax = p.ct_rate * profit
    post_tax = profit - tax
    paid_out = p.payout * post_tax
    uk = p.uk_share * paid_out
    lines = {"survivor_uplift": survivor, "price_pass_through": price, "non_profit_leakage": leakage,
             "corporation_tax": tax, "retained_profit": post_tax - paid_out, "uk_household_dividends": uk,
             "overseas_and_institutional": paid_out - uk}
    per_100 = ({k: 100.0 * v / saved for k, v in lines.items()} if saved > 0 else {k: math.nan for k in lines})
    return {**lines, "per_100": per_100, "labour_cost_saved": saved, "net_saving": net, "profit": profit,
            "uk_household_payout": uk, "memo_wage_shifting": p.wage_shift * tax, "net_saving_negative": net < 0}


@pytest.mark.parametrize("saved,survivor", [(5e9, 3e9), (2e9, 3e9), (6881895533.890976, 3181989215.0776258),
                                            (0.0, 0.0), (1e9, 1e9)])
@pytest.mark.parametrize("case", ["reference", "lower_bound", "upper_bound", "reference_pi_mid"])
def test_account_at_kappa_one_is_byte_identical_to_the_old_formula(saved, survivor, case):
    p = ec.CASES[case]
    got = ec.account(saved, survivor, p)
    got.pop("params")
    # JSON text, so signed zeros and extra keys would show
    assert json.dumps(got, sort_keys=True) == json.dumps(_old_account(saved, survivor, p), sort_keys=True)


def test_kappa_takes_input_cost_off_the_gross_before_the_uplift():
    p = ec.ClosureParams(kappa=0.3, uk_share=0.25)
    a = ec.account(10e9, 0.45e9, p)
    assert a["net_saving"] == pytest.approx(0.3 * 10e9 - 0.45e9)
    assert a["non_profit_leakage"] == pytest.approx(0.7 * 10e9)
    assert a["profit"] == pytest.approx(a["net_saving"])
    assert sum(a[k] for k in ec.LINES) == pytest.approx(10e9, rel=1e-12)
    assert sum(a["per_100"].values()) == pytest.approx(100.0)
    # negative net: survivors cost more than the net rent
    b = ec.account(1e9, 0.5e9, p)
    assert b["net_saving_negative"] and b["corporation_tax"] < 0
    assert sum(b[k] for k in ec.LINES) == pytest.approx(1e9, rel=1e-12)


@pytest.mark.parametrize("kappa", [0.15, 0.3, 0.6, 1.0])
@pytest.mark.parametrize("pi", [0.0, 0.3, 0.75])
def test_conservation_and_monotonicity_in_kappa(kappa, pi):
    p = ec.ClosureParams(kappa=kappa, pi=pi, uk_share=0.25)
    a = ec.account(20e9, 1e9, p)
    assert sum(a[k] for k in ec.LINES) == pytest.approx(20e9, rel=1e-12)
    lo = ec.account(20e9, 1e9, p.with_(kappa=max(0.0, kappa - 0.1)))
    assert lo["profit"] < a["profit"] and lo["non_profit_leakage"] > a["non_profit_leakage"]


def test_price_phase_in():
    p = ec.ClosureParams(pi=0.3, pi_phase_years=4)
    assert [ec.price_share(p, t) for t in range(7)] == pytest.approx([0, 0.075, 0.15, 0.225, 0.3, 0.3, 0.3])
    assert ec.price_share(ec.ClosureParams(pi=0.3), 0) == 0.3
    assert ec.params_for_year(ec.ClosureParams(), 3) is not None
    q = ec.ClosureParams(pi=0.3)
    assert ec.params_for_year(q, 2) is q
    assert ec.params_for_year(p, 2) == ec.ClosureParams(pi=0.15)
    with pytest.raises(ValueError, match="params_for_year"):
        ec.account(1e9, 0.0, p)
    with pytest.raises(ValueError):
        ec.price_share(p, -1)


def test_params_validation():
    for bad in (dict(kappa=1.2), dict(kappa=-0.1), dict(pi_phase_years=-1), dict(pi_phase_years=2.5)):
        with pytest.raises(ValueError):
            ec.ClosureParams(**bad)
    assert ec.C_PARAMS.kappa == 0.3 and ec.C_PARAMS.pi == 0.3 and ec.C_PARAMS.uk_share == 0.25
    assert ec.C_PARAMS.payout == 0.5 and ec.C_PARAMS.ct_rate == 0.25 and ec.RHO_C == 0.15
    assert set(asdict(ec.ClosureParams())) >= {"kappa", "pi_phase_years"}


# ------------------------------------------------------------------ CohortEngine.account
def _engine():
    pp, arr, p = fake_people()
    path = dp.linear_path()
    cohorts = de.cohort_probabilities(lambda c: p * c / 0.07, path.cumulative)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, cohorts.sum(axis=0))
    return de.CohortEngine(pp, cohorts, rank, 2, c_dyn(None)), path, arr


def test_closure_c_account():
    eng, path, arr = _engine()
    for t in range(len(path)):
        a = eng.account(t, path, closure="a", **arr)
        c = eng.account(t, path, closure="c", **arr)
        s_a = a["labour_cost_saved"]
        assert c["labour_cost_saved"] == s_a and c["cumulative_pay_displaced"] == s_a
        assert c["survivor_uplift_paid"] == pytest.approx(0.15 * 0.3 * s_a)
        assert c["survivor_uplift_rate"] == pytest.approx(c["survivor_uplift_paid"] / c["uplift_base"])
        pi_t = 0.3 * min(1.0, t / 4)
        r = 0.3 * s_a
        assert c["net_rent"] == pytest.approx(r)
        assert c["price_pass_through"] == pytest.approx(pi_t * (r - c["survivor_uplift_paid"]))
        assert c["profit"] == pytest.approx((1 - pi_t) * (r - c["survivor_uplift_paid"]))
        assert c["non_profit_leakage"] == pytest.approx(0.7 * s_a)
        assert c["corporation_tax"] == pytest.approx(0.25 * c["profit"])
        assert c["uk_household_dividends"] == pytest.approx(0.25 * 0.5 * 0.75 * c["profit"])
        assert c["dividend_factor"] == pytest.approx(1 + c["uk_household_dividends"] / arr["baseline_dividends"])
        assert c["closure_params"]["pi"] == pytest.approx(pi_t) and c["closure_pre_registered"] is False
        assert c["rho"] == 0.15
        assert sum(c[k] for k in ec.LINES) == pytest.approx(s_a, rel=1e-12)
        # the survivor uplift is a fixed share of gross: rho kappa = 0.045, far below round 4's
        assert c["survivor_uplift_paid"] < a["survivor_uplift_paid"]
    # kappa = 1 and rho as given: U = rho S^a
    c1 = eng.account(2, path, closure="c", params=ec.C_PARAMS.with_(kappa=1.0), rho=0.3, **arr)
    assert c1["survivor_uplift_paid"] == pytest.approx(0.3 * c1["labour_cost_saved"])
    with pytest.raises(ValueError, match="rho"):
        eng.account(0, path, closure="c", rho=1.5, **arr)


def test_parameters_on_preregistered_closures():
    eng, path, arr = _engine()
    r4 = eng.account(1, path, closure="round4", **arr)
    assert "closure_params" not in r4 and "rho" not in r4
    same = eng.account(1, path, closure="round4", params=ec.ClosureParams(), **arr)
    assert json.dumps(same, sort_keys=True, default=float) == json.dumps(r4, sort_keys=True, default=float)
    k = eng.account(1, path, closure="round4", params=ec.ClosureParams(kappa=0.3), **arr)
    assert k["survivor_uplift_paid"] == r4["survivor_uplift_paid"]  # survivor pay never moves
    assert k["net_saving"] == pytest.approx(0.3 * r4["labour_cost_saved"] - r4["survivor_uplift_paid"])
    assert k["closure_params"]["kappa"] == 0.3
    s = eng.account(1, path, closure="a", params=ec.ClosureParams(uk_share=0.1), **arr)
    a = eng.account(1, path, closure="a", **arr)
    assert s["profit"] == a["profit"] and s["corporation_tax"] == a["corporation_tax"]
    assert s["dividend_factor"] - 1 == pytest.approx((a["dividend_factor"] - 1) * 0.1 / 0.5)
    # a phase-in that is zero in year 0 still records its parameters
    ph = eng.account(0, path, closure="a", params=ec.ClosureParams(pi=0.3, pi_phase_years=4), **arr)
    assert ph["price_pass_through"] == 0 and "closure_params" in ph


# ------------------------------------------------------------------ run_path
def test_parse_params_and_names():
    a = rp.parse([])
    assert rp.closure_params(a, "round4") == ec.ClosureParams() and rp.params_tag(a) == ""
    c = rp.parse(["--closure", "c"])
    assert rp.closure_params(c, "c") == ec.C_PARAMS and rp.params_tag(c) == ""
    assert rp.run_name(c) == "linear_exposure_pairK4_risk_uc-rk0.045"
    assert rp.run_name(rp.parse(["--closure", "c", "--dynamics", "off"])) == rp.run_name(c)  # dynamics-free
    assert rp.plan_name(c) == "linear_exposure_hazard-idefault-all-jsaunemployed_pairK4_risk_uc-rk0.045"
    assert rp.run_name(rp.parse(["--closure", "c", "--rho", "0.05", "--kappa", "1"])) == \
        "linear_exposure_pairK4_risk_uc-rk0.05"
    # equal products share arrays: survivor pay is rho kappa S^a
    assert rp.run_name(rp.parse(["--closure", "c", "--rho", "0.045", "--kappa", "1"])) == rp.run_name(c)
    # pi, payout and s do not change survivor pay, so not the arrays
    assert rp.run_name(rp.parse(["--closure", "c", "--uk-share", "0.1", "--price-share", "0"])) == rp.run_name(c)
    assert rp.run_args(c, 0)["rho_kappa"] == 0.045
    s = rp.parse(["--uk-share", "0.25", "--payout", "0.36", "--kappa", "0.3"])
    assert rp.run_name(s) == "linear_exposure_pairK4_risk_u4"
    assert rp.params_tag(s) == "_payout0.36_s0.25_k0.3"
    assert rp.closure_params(s, "a") == ec.ClosureParams(uk_share=0.25, payout=0.36, kappa=0.3)
    assert rp.params_tag(rp.parse(["--closure", "c", "--price-share", "0.75"])) == "_pi0.75"
    # the household price gain is a memo item: off by default and visible in the name when on
    assert rp.parse([]).price_household_share == 0.0
    memo = rp.parse(["--closure", "c", "--summarise", "--price-household-share", "1"])
    assert rp.params_tag(memo) == "_pihh1"
    for bad in (["--rho", "0.1"], ["--uk-share", "1.5"], ["--price-phase-years", "-1"],
                ["--hazard-scale", "0.5"], ["--closure", "b", "--summarise", "--hazard-scale", "0.5"],
                ["--price-household-share", "0.5"], ["--closure", "b", "--kappa", "0.3"]):
        with pytest.raises(SystemExit):
            rp.parse(bad)


def test_hazard_scale_only_off_default():
    a = rp.parse(["--summarise"])
    assert "hazard_scale" not in rp.dyn_settings(a)
    h = rp.parse(["--summarise", "--hazard-scale", "0.5"])
    s = rp.dyn_settings(h)
    assert s["hazard_scale"] == 0.5 and rp.dyn_tag(s).endswith("-hs0.5")
    slow, base = rp.dynamics(s), rp.dynamics(rp.dyn_settings(a))
    assert slow.unemployed_share("all", 0) > base.unemployed_share("all", 0)  # longer spells


def _with_income(tmp):
    b = dict(np.load(tmp / "baseline_flag.npz"))
    b["hbai_household_net_income"] = b["equiv_hbai_household_net_income"] * 1.5
    np.savez(tmp / "baseline_flag.npz", **b)


def test_summarise_account_parameters(tmp_path):
    _fake_year(tmp_path)
    _with_income(tmp_path)
    dyn = {"dynamics": "hazard", "inactive_share": "default", "age_bands": "all", "jsa": "unemployed"}
    ref = rp.summarise_year(tmp_path, closure="a", dyn=dyn)
    assert "closure_params" not in ref and "price_deflator" not in ref
    same = rp.summarise_year(tmp_path, closure="a", dyn=dyn, params=ec.ClosureParams())
    assert json.dumps(same, default=float) == json.dumps(ref, default=float)
    lo = rp.summarise_year(tmp_path, closure="a", dyn=dyn, params=ec.ClosureParams(uk_share=0.1))
    assert lo["profit_bn"] == ref["profit_bn"]
    assert lo["dividend_factor"] - 1 == pytest.approx((ref["dividend_factor"] - 1) * 0.2)
    assert lo["closure_params"]["uk_share"] == 0.1 and lo["closure_pre_registered"] is True
    assert lo["account_bn"]["corporation_tax"] == pytest.approx(0.25 * ref["profit_bn"])
    # price pass-through: Gini scale-free, poverty can only fall, nominal cost moves only through CT
    pi = rp.summarise_year(tmp_path, closure="a", dyn=dyn, params=ec.ClosureParams(pi=0.5),
                           price_household_share=1.0)
    assert pi["price_deflator"] > 0
    assert pi["profit_bn"] == pytest.approx(0.5 * ref["profit_bn"])
    nopi = rp.summarise_year(tmp_path, closure="a", dyn=dyn, params=ec.ClosureParams(pi=0.5))  # default: share 0
    assert nopi["price_deflator"] == 0.0
    assert pi["gini_change_pp"] == nopi["gini_change_pp"] and pi["cost_bn"] == nopi["cost_bn"]
    assert pi["pov_bhc_pp"] <= nopi["pov_bhc_pp"] and pi["pov_ahc_pp"] <= nopi["pov_ahc_pp"]
    with pytest.raises(RuntimeError, match="survivors differently"):
        rp.summarise_year(tmp_path, closure="c", dyn=dyn)


def test_summarise_closure_c_arrays(tmp_path):
    import json as js

    _fake_year(tmp_path)
    _with_income(tmp_path)
    plan = js.loads((tmp_path / "plan.json").read_text())
    pp, arr, p = fake_people(seed=7)
    path = dp.linear_path()
    cohorts = de.cohort_probabilities(lambda c: p * c / 0.07, path.cumulative)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, cohorts.sum(axis=0))
    eng = de.CohortEngine(pp, cohorts, rank, 2, c_dyn(None), masks=de.pair_masks(2))
    arr = {**arr, "baseline_dividends": 2e8}
    plan["account"] = eng.account(1, path, closure="c", **arr)
    plan["args"].update(uplift="uc-rk0.045", closure="c", rho_kappa=0.045)
    (tmp_path / "plan.json").write_text(js.dumps(plan, default=float))
    dyn = {"dynamics": "hazard", "inactive_share": "default", "age_bands": "all", "jsa": "unemployed"}
    c = rp.summarise_year(tmp_path, closure="c", dyn=dyn, rho=0.15)
    assert c["closure"] == "c" and c["closure_pre_registered"] is False and c["rho"] == 0.15
    assert c["price_deflator"] == 0.0  # the household price gain is a memo item, off by default
    memo = rp.summarise_year(tmp_path, closure="c", dyn=dyn, rho=0.15, price_household_share=1.0)
    assert memo["price_deflator"] > 0  # t = 1: pi = 0.075
    assert memo["cost_bn"] == c["cost_bn"]
    assert c["closure_params"]["pi"] == pytest.approx(0.075)
    assert rp.summarise_year(tmp_path, closure="c", dyn=dyn) == c  # rho defaults to RHO_C
    with pytest.raises(RuntimeError, match="survivors differently"):
        rp.summarise_year(tmp_path, closure="c", dyn=dyn, rho=0.3)
    with pytest.raises(RuntimeError, match="survivors differently"):
        rp.summarise_year(tmp_path, closure="a", dyn=dyn)
