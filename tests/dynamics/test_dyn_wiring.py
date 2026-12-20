"""Wave-2 wiring: item C in the engine (HazardDynamics), closures (a) and (b),
and the run_path helpers for the two-factor design. Fakes and committed CSVs only."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from statesim import engine as se
from statesim import results as sr
from uk_ai_study.dynamics import closure as ec
from uk_ai_study.dynamics import engine as de
from uk_ai_study.dynamics import paths as dp
from uk_ai_study.dynamics import spells

_PATH = Path(__file__).resolve().parents[2] / "analysis" / "dynamics" / "run_path.py"
_spec = importlib.util.spec_from_file_location("run_path", _PATH)
rp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rp)

X02 = spells.x02_split()["inactive_share"]


def c_dyn(share=None, jsa="unemployed", by_age=False):
    return de.HazardDynamics(de.spells_state_probabilities(by_age=by_age, inactive_share=share), jsa=jsa)


def mean(ys, f):
    return sum(p * f(st) for st, p in ys.items())


# ------------------------------------------------------------------ item C through HazardDynamics
def test_c_without_inactivity_reproduces_statesim_lost_pay():
    ys = c_dyn(0.0).year_states("25-49", 0)
    assert mean(ys, lambda s: s.lost_pay_share) == pytest.approx(se.lost_pay_share(), abs=1e-3)
    by_s: dict = {}
    for st, p in ys.items():
        by_s[st.months_out] = by_s.get(st.months_out, 0.0) + p
    for s, w in se.SPELL_WEIGHTS.items():
        assert by_s[s] == pytest.approx(w, abs=2e-3)


@pytest.mark.parametrize("share", [0.0, None, X02])
@pytest.mark.parametrize("by_age", [False, True])
def test_c_masses_and_unpaid_months_exact_and_nothing_clipped(share, by_age):
    dyn = c_dyn(share, by_age=by_age)
    for band in ("16-17", "18-24", "25-49", "50-64", "65+"):
        for lag in range(10):
            ys = dyn.year_states(band, lag)
            assert sum(ys.values()) == pytest.approx(1.0, abs=1e-12)
            assert dyn.check(band, lag) == 0.0
            # months without pay = 12 - integral of P(re-employed), to the trapezoid rule
            months = 12 - dyn.months_in(band, lag, "reemployed")
            assert mean(ys, lambda s: s.months_out) == pytest.approx(months, abs=1e-9)
            if lag:
                assert all(st.jsa_months == 0 for st in ys)


def test_inactive_share_falls_without_clipping():
    """P(inactive) peaks near 12 months (C's note): the falling stretch is never differenced."""
    dyn = c_dyn(None)
    x, tab = dyn._grid("all", 1)
    assert np.diff(tab[:, 2]).min() < 0  # inactivity falls in year 2
    ys = dyn.year_states("all", 1)
    assert ys[de.YearState(12, 0, "inactive")] == pytest.approx(tab[-1, 2])
    # out at year end, plus jobs found in the last 1.5 months tent-binned onto 12 months
    assert ys[de.YearState(12, 0, "out")] >= tab[-1, 0]


def test_reemployment_must_be_absorbing():
    def sp(band, m):
        r = 0.5 + 0.1 * np.sin(m)
        return {"out": 1 - r, "reemployed": r, "inactive": 0.0}
    with pytest.raises(ValueError, match="absorbing"):
        de.HazardDynamics(sp).year_states("all", 0)


def test_jsa_treatments():
    # no inactivity: both treatments are min(s, 6) for every spell, as round 4
    a, b = c_dyn(0.0, "unemployed").year_states("all", 0), c_dyn(0.0, "round4").year_states("all", 0)
    assert a == b
    for share in (None, X02):
        un, r4 = c_dyn(share, "unemployed"), c_dyn(share, "round4")
        ys_un, ys_r4 = un.year_states("all", 0), r4.year_states("all", 0)
        # the unemployed-months treatment pays the cohort's expected unemployed months in the first six
        assert mean(ys_un, lambda s: s.jsa_months) == pytest.approx(un.months_in("all", 0, "out", 0, 6), abs=1e-9)
        # round 4 pays 6 months to everyone without a job at year end, inactive included
        assert all(st.jsa_months == 6 for st in ys_r4 if st.end == "inactive")
        assert mean(ys_un, lambda s: s.jsa_months) < mean(ys_r4, lambda s: s.jsa_months)
        # same masses and lost pay either way
        assert mean(ys_un, lambda s: s.lost_pay_share) == pytest.approx(mean(ys_r4, lambda s: s.lost_pay_share))
        assert un.check("all", 0) == 0.0
    with pytest.raises(ValueError):
        de.HazardDynamics(de.hazard_state_probabilities(), jsa="none")


def test_round4_jsa_reproduces_rerun_spell_weights():
    rr_spec = importlib.util.spec_from_file_location("rr", _PATH.parent / "spells_round4_rerun.py")
    rr = importlib.util.module_from_spec(rr_spec)
    rr_spec.loader.exec_module(rr)
    for share in (0.0, None, X02):
        ys = c_dyn(share, "round4").year_states("all", 0)
        by_s: dict = {}
        for st, p in ys.items():
            by_s[st.months_out] = by_s.get(st.months_out, 0.0) + p
        for s, w in rr.run_point_weights(share).items():
            assert by_s[s] == pytest.approx(w, abs=5e-4)


def test_steady_state_stock_g5_plumbing():
    """Ten equal cohorts at C's all-ages hazards, no inactivity: stock = cohort x mean spell / 12."""
    pp = de.People(hh_index=np.array([0]), weight=np.array([29.0e6]), eligible=np.array([True]),
                   age=np.array([35.0]), n_hh=1)
    eng = de.CohortEngine(pp, np.full((10, 1), 0.007), np.array([0]), 1, c_dyn(0.0))
    h = spells.hazards("all")
    mean_spell = float(spells._stock_integrals(h).sum())
    assert mean_spell == pytest.approx(5.829, abs=0.01)
    assert eng.unemployed(9) == pytest.approx(203_000 * mean_spell / 12, rel=1e-3)
    assert eng.stock(9, "out") == pytest.approx(eng.unemployed(9))
    shares = eng.unemployed_by_duration(9)["shares"]
    assert sum(shares.values()) == pytest.approx(1.0)
    # start-of-year timing against UNEM01 (59.1/17.8/12.9/10.2): G3's 2-point tolerance
    for k, ref in zip(("lt6", "m6_12", "m12_24", "gt24"), spells.ROUND4_SHARES):
        assert abs(shares[k] - ref) < 0.02, k


# ------------------------------------------------------------------ closures
def fake_people(n=40, seed=4):
    rng = np.random.default_rng(seed)
    hh = np.repeat(np.arange(n // 2), 2)
    pp = de.People(hh_index=hh, weight=rng.uniform(500, 1500, n), eligible=rng.uniform(size=n) < 0.8,
                   age=rng.uniform(18, 64, n), n_hh=n // 2)
    e = rng.uniform(1e4, 8e4, n)
    arr = dict(earnings=e, employer_ni=0.12 * e, employer_pension=0.03 * e,
               complementarity=rng.uniform(0.5, 1.5, n), baseline_dividends=5e6)
    p = np.where(pp.eligible, rng.uniform(0.0, 0.2, n), 0.0)
    return pp, arr, p


def test_e_reference_account_equals_round4():
    for saved, paid in ((5e9, 3e9), (2e9, 3e9)):
        a, b = ec.account(saved, paid), se.closed_account(saved, paid, uk_share=se.ROUND4_UK_SHARE)
        for k in ("profit", "corporation_tax", "uk_household_payout"):
            assert a[k] == pytest.approx(b[k])


def test_closure_a_single_cohort_equals_statesim_with_full_year_spells():
    pp, arr, p = fake_people()
    eng = de.CohortEngine(pp, p[None, :], de.rank_by_probability(pp.hh_index, pp.eligible, p), 2, c_dyn(None))
    got = eng.account(0, dp.single_cohort_path(), closure="a", **arr)
    st = SimpleNamespace(pp={"weight": pp.weight, "earnings": arr["earnings"], "eligible": pp.eligible,
                             "employer_ni": arr["employer_ni"], "employer_pension": arr["employer_pension"],
                             "complementarity": arr["complementarity"],
                             "dividends": np.full(len(p), arr["baseline_dividends"] / pp.weight.sum())},
                         cfg={"wage_uplift": 0.026})
    ref = sr.closed_account(st, p, {12: 1.0}, se.REEMPLOYMENT_PENALTY)
    for k in ("labour_cost_saved", "survivor_uplift_paid", "profit", "corporation_tax", "uk_household_payout",
              "dividend_factor"):
        assert got[k] == pytest.approx(ref[k], rel=1e-12), k


def test_closures_on_a_path():
    pp, arr, p = fake_people()
    path = dp.linear_path()
    cohorts = de.cohort_probabilities(lambda c: p * c / 0.07, path.cumulative)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, cohorts.sum(axis=0))
    dyn = c_dyn(None)
    eng = de.CohortEngine(pp, cohorts, rank, 2, dyn)
    sc = de.CohortEngine(pp, p[None, :], rank, 2, dyn)
    lam = de.closure_lambda(sc, dp.single_cohort_path(), **arr)
    assert 0 < lam < 1
    for t in range(len(path)):
        r4, a, b = (eng.account(t, path, closure=c, lam=lam, **arr) for c in ("round4", "a", "b"))
        assert r4["survivor_uplift_paid"] == pytest.approx(a["survivor_uplift_paid"])
        assert a["labour_cost_saved"] >= r4["labour_cost_saved"]  # lost-pay share 1 at every lag
        assert b["labour_cost_saved"] == pytest.approx(r4["labour_cost_saved"])
        assert b["survivor_uplift_rate"] <= r4["survivor_uplift_rate"] + 1e-15
        assert b["profit"] >= (1 - lam) * b["labour_cost_saved"] * (1 - 1e-12)
        assert b["survivor_uplift_paid"] == pytest.approx(
            min(r4["survivor_uplift_paid"], lam * r4["labour_cost_saved"]))
        assert b["survivor_uplift_paid"] == pytest.approx(b["survivor_uplift_rate"] * b["uplift_base"])
    # at t = 0 of the single-cohort path, (b) binds exactly: U^b = lam S = U
    b0 = sc.account(0, dp.single_cohort_path(), closure="b", lam=lam, **arr)
    assert b0["survivor_uplift_rate"] == pytest.approx(0.026)
    with pytest.raises(ValueError):
        eng.account(0, path, closure="b", **arr)
    with pytest.raises(ValueError):
        eng.account(0, path, closure="z", **arr)


# ------------------------------------------------------------------ run_path helpers
def test_two_factor_interpolation_and_g6():
    assert rp.interpolation_weight(0.95, (0.95, 1.20)) == 0.0
    assert rp.interpolation_weight(1.075, (0.95, 1.20)) == pytest.approx(0.5)
    with pytest.raises(RuntimeError, match="G6"):
        rp.interpolation_weight(1.21, (0.95, 1.20))
    oa, ob = {"gov": np.array([1.0, 2.0])}, {"gov": np.array([3.0, 6.0])}
    np.testing.assert_allclose(rp.blend(oa, ob, 0.25)["gov"], [1.5, 3.0])
    assert rp.blend(oa, None, 0.5) is oa


def test_parse_defaults_and_names():
    a = rp.parse([])
    assert a.dynamics == "hazard" and tuple(a.factors) == rp.FACTORS and a.closure == "round4"
    assert rp.factors_of(a) == (0.95, 1.20)
    # round-4/(a) arrays do not depend on the dynamics; (b) arrays do
    assert rp.run_name(a) == "linear_exposure_pairK4_risk_u4"
    assert rp.run_name(rp.parse(["--dynamics", "off"])) == rp.run_name(a)
    assert rp.run_name(rp.parse(["--closure", "a"])) == rp.run_name(a)
    assert rp.run_name(rp.parse(["--closure", "b"])) == "linear_exposure_pairK4_risk_hazard-idefault-all-jsaunemployed_ub"
    assert rp.plan_name(a) == "linear_exposure_hazard-idefault-all-jsaunemployed_pairK4_risk_u4"
    assert "dyn" not in rp.run_args(a, 0) and "dynamics" not in rp.run_args(a, 0)
    assert rp.run_args(rp.parse(["--closure", "b"]), 0)["dyn"]["inactive_share"] == "default"
    assert len(rp.all_runs(de.pair_masks(4))) == 71
    s = rp.parse(["--smoke"])
    assert rp.run_name(s) == "smoke" and rp.factors_of(s) == (1.0,) and s.dynamics == "off"
    assert set(rp.run_args(s, 0)) == {"K", "masks", "dynamics", "t", "rank", "rule", "path", "dividend_factor"}
    with pytest.raises(SystemExit):
        rp.parse(["--inactive-share", "0", "default"])
    assert rp.parse(["--plan", "--inactive-share", "0", "default"]).inactive_share == ["0", "default"]
    d = rp.dynamics(rp.dyn_settings(rp.parse(["--inactive-share", "0", "--jsa", "round4"])))
    assert isinstance(d, de.HazardDynamics) and d.jsa == "round4"
    assert isinstance(rp.dynamics("off"), de.SpellWeightsDynamics)


def _fake_year(tmp, factors=(0.95, 1.20), seed=7):
    """A saved year (plan, engine and person arrays, baseline, runs at two factors) on fakes."""
    import json

    pp, arr, p = fake_people(seed=seed)
    path = dp.linear_path()
    cohorts = de.cohort_probabilities(lambda c: p * c / 0.07, path.cumulative)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, cohorts.sum(axis=0))
    t = 1
    eng = de.CohortEngine(pp, cohorts, rank, 2, c_dyn(None), masks=de.pair_masks(2))
    plan = {"year": path.years[t], "projection": False, "coverage": {}, "lam": None,
            "account": eng.account(t, path, **arr),
            "args": {"K": 2, "masks": "pair", "t": t, "rank": "risk", "rule": "exposure", "path": "linear",
                     "dividend_factor": None, "uplift": "u4", "factors": list(factors)}}
    (tmp / "plan.json").write_text(json.dumps(plan, default=float))
    np.savez(tmp / "engine.npz", cohorts=cohorts, rank=rank, hh_index=pp.hh_index, weight=pp.weight,
             eligible=pp.eligible, age=pp.age, earnings=arr["earnings"], employer_ni=arr["employer_ni"],
             employer_pension=arr["employer_pension"], complementarity=arr["complementarity"],
             dividends=np.full(len(p), 2e8 / pp.weight.sum()))
    rng = np.random.default_rng(seed)
    n = pp.n_hh
    h = rng.uniform(8e3, 4e4, n)
    np.savez(tmp / "baseline_flag.npz", hh_w=rng.uniform(100, 300, n), hh_n=np.full(n, 2.0),
             gov_balance=rng.normal(0, 3e3, n), equiv_hbai_household_net_income=h / 1.5,
             equiv_hbai_household_net_income_ahc=(h - 3e3) / 1.5, poverty_threshold_bhc=np.full(n, 15e3),
             poverty_threshold_ahc=np.full(n, 12e3))
    for k, f in enumerate(factors):
        d = tmp / f"f{f:.2f}"
        d.mkdir()
        for i, (b, m, rt) in enumerate(rp.all_runs(de.pair_masks(2))):
            r = np.random.default_rng(1000 + i)
            hh = r.uniform(5e3, 5e4, n)
            np.savez(d / f"s{b:02d}_{m}_{rt}.npz", gov_balance=r.normal(0, 4e3, n) + 1e3 * k,
                     household_benefits=r.uniform(0, 6e3, n), hbai_household_net_income=hh,
                     equiv_hbai_household_net_income=hh / 1.5, hbai_household_net_income_ahc=hh - 2e3,
                     equiv_hbai_household_net_income_ahc=(hh - 2e3) / 1.5,
                     poverty_threshold_bhc=np.full(n, 15e3), poverty_threshold_ahc=np.full(n, 12e3))


def test_summarise_two_factors_any_dynamics(tmp_path):
    """One set of round-4 arrays scores round 4 and (a) under any dynamics, by interpolation."""
    _fake_year(tmp_path)
    w = dict(np.load(tmp_path / "baseline_flag.npz"))["hh_w"]
    dyns = [{"dynamics": "hazard", "inactive_share": "default", "age_bands": "all", "jsa": "unemployed"},
            {"dynamics": "hazard", "inactive_share": "0", "age_bands": "all", "jsa": "round4"},
            {"dynamics": "off"}]
    for dyn in dyns:
        r4 = rp.summarise_year(tmp_path, closure="round4", dyn=dyn)
        ra = rp.summarise_year(tmp_path, closure="a", dyn=dyn)
        for r in (r4, ra):
            assert r["alpha"] == pytest.approx((r["dividend_factor"] - 0.95) / 0.25)
        # every run's gov is +1,000 at the upper factor, so cost + corporation tax is linear in alpha
        ct = lambda x: 0.25 * x["profit_bn"]  # noqa: E731
        got = (ra["cost_bn"] + ct(ra)) - (r4["cost_bn"] + ct(r4))
        assert got == pytest.approx(-(ra["alpha"] - r4["alpha"]) * 1e3 * w.sum() / 1e9, rel=1e-6)  # float cancellation
    assert rp.summarise_year(tmp_path, dyn=dyns[0])["dividend_factor"] != \
        rp.summarise_year(tmp_path, dyn=dyns[1])["dividend_factor"]
    with pytest.raises(RuntimeError, match="survivors differently"):
        rp.summarise_year(tmp_path, closure="b", dyn=dyns[0])
