"""Item F wired into the engine and run_path (``--takeup f``). Fakes only, no Microcosm."""
from __future__ import annotations

import importlib.util
import zlib
from pathlib import Path

import numpy as np
import pytest

from statesim import engine as se
from uk_ai_study.dynamics import engine as de
from uk_ai_study.dynamics import paths as dp
from uk_ai_study.dynamics import takeup as tk

_HERE = Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rp = _load("run_path", _HERE.parents[1] / "analysis" / "dynamics" / "run_path.py")
tw = _load("test_dyn_wiring_fixtures", _HERE / "test_dyn_wiring.py")

DYN = {"dynamics": "hazard", "inactive_share": "default", "age_bands": "all", "jsa": "unemployed"}
OUTCOMES = ("gov_balance", "household_benefits", "hbai_household_net_income", "equiv_hbai_household_net_income",
            "hbai_household_net_income_ahc", "equiv_hbai_household_net_income_ahc")


def F(setting="round4", elasticity=0.0):
    return {"takeup": "f", "setting": setting, "q": tk.SETTINGS[setting], "elasticity": elasticity}


def paired_year(tmp, leak=False, seed=7):
    """A fake saved year whose claim-mode runs equal the flag-mode runs except
    for 'unflagged entitled' households, which gain UC by claiming (as in the
    real runs: claim minus flag UC >= 0, identical runs elsewhere). With
    ``leak`` one household has no UC in either mode but loses another benefit
    in claim mode (two such households exist in the pilot arrays)."""
    tw._fake_year(tmp, seed=seed)
    n = len(dict(np.load(tmp / "baseline_flag.npz"))["hh_w"])
    rng = np.random.default_rng(seed + 1)
    unflagged = rng.uniform(size=n) < 0.4
    if leak:
        unflagged[0] = False
    for fdir in sorted(tmp.glob("f*")):
        for fn in sorted(fdir.glob("s*_flag_*.npz")):
            fl = dict(np.load(fn))
            r = np.random.default_rng(zlib.crc32(fn.name.encode()))
            fl["universal_credit"] = np.where(r.uniform(size=n) < 0.5, r.uniform(0, 8e3, n), 0.0)
            fl["universal_credit"][unflagged] = 0.0
            if leak:
                fl["universal_credit"][0] = 0.0
            np.savez(fn, **fl)
            cl = {k: v.copy() for k, v in fl.items()}
            # an unflagged entitled household gains UC in every run (entitled out of work and in the
            # mixed runs alike), so a key's claim and flag runs differ only where its UC differs
            gain = np.where(unflagged, r.uniform(200, 9e3, n), 0.0)
            cl["universal_credit"] += gain
            for k in ("household_benefits", "hbai_household_net_income", "equiv_hbai_household_net_income",
                      "hbai_household_net_income_ahc", "equiv_hbai_household_net_income_ahc"):
                cl[k] = cl[k] + gain
            cl["gov_balance"] = cl["gov_balance"] - gain
            if leak:
                cl["household_benefits"][0] -= 900.0
                cl["gov_balance"][0] += 900.0
            np.savez(fdir / fn.name.replace("_flag_", "_claim_"), **cl)
    return unflagged


def test_key_takeup_inputs():
    ent, flag = de.key_takeup_inputs(np.array([0.0, 500.0, 900.0, 0.0]), np.array([0.0, 500.0, 100.0, 0.0]))
    np.testing.assert_array_equal(flag, [True, True, False, True])
    np.testing.assert_array_equal(ent, [0.0, 500.0, 800.0, 0.0])
    with pytest.raises(ValueError, match="not paired"):
        de.key_takeup_inputs(np.array([100.0]), np.array([200.0]))


def test_f_at_round4_setting_equals_constant_stub(tmp_path):
    """F at its round-4 setting (q' = 0.75, no gradient) reproduces the constant q' exactly:
    F differs from the stub only where the claim and flag runs are identical."""
    paired_year(tmp_path)
    for closure in ("round4", "a"):
        c = rp.summarise_year(tmp_path, closure=closure, dyn=DYN)
        f = rp.summarise_year(tmp_path, closure=closure, dyn=DYN, takeup=F())
        for k in rp.NAMES:
            assert f[k] == pytest.approx(c[k], rel=1e-12, abs=1e-15), k
        for k in ("dividend_factor", "profit_bn", "alpha"):
            assert f[k] == c[k]
        assert f["takeup_diagnostics"]["realised_mean_q"] == pytest.approx(se.TAKEUP_Q)
    assert "takeup" not in c  # constant-mode output keeps its recorded format


def test_f_limits_are_linear_in_q(tmp_path):
    """Outcomes are linear in q': the 0.75 and DWP rows lie on the line through flags_only and full."""
    paired_year(tmp_path)
    r = {s: rp.summarise_year(tmp_path, dyn=DYN, takeup=F(s)) for s in tk.SETTINGS}
    for s in ("round4", "dwp_caseload_fye2025"):
        q = tk.SETTINGS[s]
        assert r[s]["cost_bn"] == pytest.approx(r["flags_only"]["cost_bn"]
                                                + q * (r["full"]["cost_bn"] - r["flags_only"]["cost_bn"]), rel=1e-9)
    assert r["full"]["cost_bn"] > r["round4"]["cost_bn"] > r["flags_only"]["cost_bn"]  # claiming costs more
    assert r["flags_only"]["takeup_diagnostics"]["uc_claimed_by_unflagged_bn"] == 0.0


def test_leak_household_is_the_only_difference(tmp_path):
    """A household with no UC in either mode whose claim run still differs: F says it is not
    entitled (p = 0, flag mode), the stub gives it q'. That is the whole F-minus-stub gap."""
    paired_year(tmp_path, leak=True)
    c = rp.summarise_year(tmp_path, dyn=DYN)
    f = rp.summarise_year(tmp_path, dyn=DYN, takeup=F())
    assert f["cost_bn"] > c["cost_bn"]  # flag mode keeps the £900 benefit
    w0 = dict(np.load(tmp_path / "baseline_flag.npz"))["hh_w"][0]
    assert f["cost_bn"] - c["cost_bn"] <= se.TAKEUP_Q * 900.0 * w0 / 1e9 * (1 + 1e-9)


@pytest.mark.parametrize("setting,eps", [("round4", 0.0), ("full", 0.0), ("flags_only", 0.0),
                                         ("round4", 0.46), ("round4", 0.78), ("dwp_caseload_fye2025", 2.0)])
def test_weights_sum_to_one_and_probabilities_bounded(tmp_path, setting, eps):
    """Gate U1 with F's per-key claim probability, and p in [0, 1] for every key."""
    paired_year(tmp_path)
    plan_t = 1
    z = dict(np.load(tmp_path / "engine.npz"))
    n_hh = len(dict(np.load(tmp_path / "baseline_flag.npz"))["hh_w"])
    pp = de.People(z["hh_index"], z["weight"], z["eligible"].astype(bool), z["age"], n_hh)
    eng = de.CohortEngine(pp, z["cohorts"], z["rank"], 2, rp.dynamics(DYN), masks=de.pair_masks(2))
    fdir = tmp_path / "f0.95"
    get = lambda b, m, r: dict(np.load(fdir / f"s{b:02d}_{m}_{r}.npz"))  # noqa: E731
    uc = lambda b, m, st: de.uc_year(lambda r: get(b, m, r), st)  # noqa: E731
    claim, diag = rp.f_takeup(eng, plan_t, uc, np.ones(n_hh), F(setting, eps))
    tot = np.zeros(n_hh)
    seen = 0
    for (b, m, st), w in eng.weights(plan_t, claim=claim):
        assert np.all(w >= 0)
        tot += w
        if st is not None:
            p = claim(b, st)
            assert np.all((p >= 0) & (p <= 1))
            seen += 1
    assert seen > 0
    np.testing.assert_allclose(tot, 1.0, atol=1e-12)
    assert 0 <= diag["caseload_takeup_proxy"] <= 1 and 0 <= diag["expenditure_takeup_proxy"] <= 1
    if eps > 0:
        if 0 < F(setting, eps)["q"] < 1:
            assert diag["realised_mean_q"] == pytest.approx(F(setting, eps)["q"], abs=1e-9)
        # Expenditure >= caseload take-up is gate F1, an empirical property judged on the
        # real arrays; on these random fake households it held at q' 0.75 by chance and
        # does not hold at the new-build q' 0.51, so only e_ref is checked here.
        assert diag["e_ref"] > 0
    # the whole summary also re-checks U1 (it raises otherwise)
    rp.summarise_year(tmp_path, dyn=DYN, takeup=F(setting, eps))


def test_per_key_claim_equal_to_constant_array_reproduces_weights():
    """weights(t, claim=callable) with q' everywhere equals weights(t) bit for bit."""
    pp, arr, p = tw.fake_people()
    path = dp.linear_path()
    cohorts = de.cohort_probabilities(lambda c: p * c / 0.07, path.cumulative)
    rank = de.rank_by_probability(pp.hh_index, pp.eligible, cohorts.sum(axis=0))
    eng = de.CohortEngine(pp, cohorts, rank, 2, tw.c_dyn(None), masks=de.pair_masks(2))
    for t in (0, 2):
        a = list(eng.weights(t))
        b = list(eng.weights(t, claim=lambda b, st: np.full(pp.n_hh, se.TAKEUP_Q)))
        assert [k for k, _ in a] == [k for k, _ in b]
        for (_, wa), (_, wb) in zip(a, b):
            np.testing.assert_array_equal(wa, wb)


def test_takeup_claim_probability_adapter_matches_f():
    ent = np.array([0.0, 300.0, 5000.0, 20000.0])
    flag = np.array([False, True, False, False])
    got = de.takeup_claim_probability(q=0.4, elasticity=0.46, ref_entitlement=4000.0)(ent, np.zeros(4), flag)
    np.testing.assert_array_equal(got, tk.claim_probability(ent, np.zeros(4), flag, q=0.4, elasticity=0.46,
                                                            ref_entitlement=4000.0))
    unflagged = np.zeros(4, bool)
    stub = de.constant_claim_probability()(ent, np.zeros(4), unflagged)
    f = de.takeup_claim_probability()(ent, np.zeros(4), unflagged)
    np.testing.assert_array_equal(f[ent > 0], stub[ent > 0])  # equal wherever the unit is entitled and unflagged
    assert np.all(f[ent == 0] == 0.0)


def test_parse_takeup_flags():
    a = rp.parse(["--summarise"])
    assert a.takeup == "constant" and rp.takeup_settings(a) is None and rp.takeup_tag(None) == ""
    a = rp.parse(["--summarise", "--takeup", "f", "--takeup-setting", "dwp_caseload_fye2025"])
    s = rp.takeup_settings(a)
    assert s["q"] == tk.SETTINGS["dwp_caseload_fye2025"] and rp.takeup_tag(s) == "_takeupf-dwp_caseload_fye2025"
    a = rp.parse(["--plan", "--takeup", "f", "--takeup-elasticity", "0.46"])
    assert rp.takeup_tag(rp.takeup_settings(a)) == "_takeupf-round4-e0.46"
    for bad in (["--summarise", "--takeup-setting", "full"], ["--takeup", "f"],
                ["--summarise", "--takeup", "f", "--takeup-elasticity", "-1"]):
        with pytest.raises(SystemExit):
            rp.parse(bad)
