"""Tests for statesim/evidence.py on synthetic data (no Microcosm)."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from statesim import engine, evidence as ev, ni, results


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
    return SimpleNamespace(pp=pp, exposure=expo, employed=np.ones(n, bool), cfg={"penalty": .1}, ni_basis="annual")


@pytest.mark.parametrize("rule", results.RULES)
@pytest.mark.parametrize("ratio", [0.0, 0.5, 1.0])
def test_quota_holds_for_every_rule_and_ratio(rule, ratio):
    st = toy()
    p = ev.probabilities(st, rule, ratio)
    assert p @ st.pp["weight"] == pytest.approx(.07 * st.pp["weight"].sum())
    assert p.min() >= 0 and p.max() <= 1


def test_public_workers_face_half_the_odds_within_an_occupation():
    st = toy()
    p, pub = ev.probabilities(st, public_ratio=0.5), st.pp["sector"] == "PUBLIC"
    for k in (1, 2, 3):
        g = st.pp["group"] == k
        assert p[g & pub].max() == pytest.approx(.5 * p[g & ~pub].max())


def test_ratio_zero_matches_the_private_only_rule():
    st = toy()
    old = SimpleNamespace(pp={**st.pp, "eligible": st.pp["sector"] != "PUBLIC"}, exposure=st.exposure, employed=st.employed)
    for rule in results.RULES:
        assert np.allclose(ev.probabilities(st, rule, 0.0), results.rule_probabilities(old, rule))


def pattern():
    st = toy()
    pp, p = st.pp, ev.probabilities(st)
    s = st.exposure - st.exposure.min()
    priv = pp["sector"] != "PUBLIC"
    d = ev.pay_pattern(pp["weight"], pp["earnings"], p, s, pp["complementarity"], pp["group"], priv)
    return st, p, priv, d


def test_pay_pattern_nets_to_zero_with_the_cap_and_spares_unexposed_and_public():
    st, p, priv, d = pattern()
    bill = st.pp["weight"] * (1 - p) * st.pp["earnings"]
    assert (d * bill).sum() / bill.sum() == pytest.approx(0, abs=1e-10)
    assert np.abs(d).max() == pytest.approx(ev.PAY_CAP)
    g = st.pp["group"]
    assert not d[g == 4].any() and not d[~priv].any()
    assert (d[(g == 1) & priv] > 0).all() and (d[(g == 2) & priv] < 0).all()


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
    st = SimpleNamespace(K=1, n_hh=1, ni_basis="annual", run=runs.__getitem__, pp=dict(hh_index=np.array([0]), rank=np.array([0])),
                         base=dict(hh_w=np.array([1.]), hh_n=np.array([1.]), **out(20)))
    items = list(ev.combos(st, np.array([.5]), {12: 1.0}, q=.75, jsa_q=.6))
    assert sum(w[0] for w, _ in items) == pytest.approx(1)
    r = results.summarise(st, iter(items))
    # JSA is paid for 6 of 12 months: flag (12+4)/2 = 8 poor; claim (15+7)/2 = 11 not poor
    assert r["pov_bhc_pp"] == pytest.approx(100 * .5 * (1 - .6 * .75))


def test_main_case_uses_the_sourced_values():
    """JSA: IFS 2025; UC: DWP FYE 2025; public: Fontaine et al. 2019; penalty: Upward and Wright 2019."""
    assert (ev.JSA_TAKEUP, ev.PUBLIC_RATIO, ev.PENALTY, engine.REEMPLOYMENT_PENALTY) == (.21, .5, .106, .10)
    assert .517 + (1 - .517) * ev.UC_Q == pytest.approx(.72)
    for n in ("src_f100", "src_f115"):
        assert ev.SETTINGS[n]["pay"] == {"kind": "flat", "rate": 0.0} and ev.SETTINGS[n]["penalty"] == .106


def test_round4_defaults_are_untouched():
    assert (engine.TAKEUP_Q, engine.UK_SHARE, engine.CT_RATE, engine.PAYOUT) == (.51, .25, .25, .5)


def test_score_runs_end_to_end_on_synthetic_runs(tmp_path):
    """Every row of the results file is produced, with an expected-cost check."""
    n, rng = 60, np.random.default_rng(3)
    for name, cfg in ev.SETTINGS.items():
        d = tmp_path / name
        d.mkdir()
        (d / "config.json").write_text(json.dumps(cfg))
        (d / "DONE").write_text("x")
        st = toy(n)
        np.savez(d / "persons.npz", hh_index=np.arange(n), rank=np.zeros(n, int),
                 **{**st.pp, "dividends": np.full(n, 1e4)})
        np.save(d / "exposure.npy", st.exposure)
        np.save(d / "employed.npy", st.employed)

        def out(y, gov):
            y = np.full(n, float(y))
            return dict(gov_balance=np.full(n, float(gov)), household_benefits=np.zeros(n),
                        hbai_household_net_income=y, hbai_household_net_income_ahc=y,
                        equiv_hbai_household_net_income=y, equiv_hbai_household_net_income_ahc=y,
                        poverty_threshold_bhc=np.full(n, 10.), poverty_threshold_ahc=np.full(n, 10.))
        np.savez(d / "baseline_flag.npz", hh_w=st.pp["weight"], hh_n=np.ones(n), **out(20, 9000))
        np.savez(d / "s00_all.npz", **out(20, 9000))
        kinds = ["re", "out"] + [f"taxnj{s}" for s in cfg["spells"]]
        if cfg.get("jsa_runs", True):
            kinds += ["out_jsa"] + [f"tax{s}" for s in cfg["spells"]]
        for b in range(1, 2 ** cfg["K"]):
            for m in cfg["modes"]:
                for k in kinds:
                    np.savez(d / f"s{b:02d}_{m}_{k}.npz", **out(5, 0))
    ev.score(str(tmp_path / "r.json"), tmp_path, ni_basis="annual")
    r = json.loads((tmp_path / "r.json").read_text())
    assert list(r["steps"]) == ["initial", "pay_unchanged", "public_half", "jsa_21pct", "uc_72pct", "uk_share_025",
                                "pay_on_return", "ai_costs_70pct"]
    w = toy(n).pp["weight"]
    for lab in ev.KEPT:
        assert {"src_occ", "src_pen145", "stress_12m", "uc_survey_77pct", "rule_exposure_K3"} <= set(r[lab])
        main = r[lab]["rule_exposure"]
        # the spell weights sum to 0.999999, hence the tolerance
        assert main["pov_bhc_pp"] == pytest.approx(7.0, rel=1e-5)
        a = main["account_bn"]
        assert main["household_side_bn"] == pytest.approx(.07 * w.sum() * 9000 / 1e9, rel=1e-5)
        assert main["cost_bn"] == pytest.approx(main["household_side_bn"] - a["corporation_tax"] - a["public_employer_ni"])
    assert r["steps"]["ai_costs_70pct"]["cost_bn"] == pytest.approx(r["ai_costs_70pct"]["rule_exposure"]["cost_bn"])


def test_ratio_one_treats_public_and_private_alike():
    st = toy()
    p = ev.probabilities(st, public_ratio=1.0)
    for k in (1, 2, 3):
        assert np.ptp(p[st.pp["group"] == k]) == pytest.approx(0, abs=1e-12)


def test_self_employed_cut_removes_target_share_and_skips_employees():
    se = np.array([10_000.0, 20_000.0, 30_000.0, 0.0, 5_000.0])
    employed = np.array([False, False, False, True, True])
    exposure = np.array([1.0, 2.0, 0.5, 0.5, 3.0])  # employed minimum is 0.5
    weight = np.array([1.0, 2.0, 1.0, 1.0, 1.0])
    cut = ev.self_employed_cut(se, employed, exposure, weight, 0.05)
    target = (se > 0) & ~employed
    removed = (weight * se * cut)[target].sum()
    assert removed == pytest.approx(0.05 * (weight * se)[target].sum())
    assert cut[4] == 0.0  # employee with self-employment income: not shocked twice
    assert cut[2] == 0.0  # least-exposed occupation: no cut
    assert cut[1] > cut[0] > 0


def test_self_employed_cut_rejects_cut_above_one():
    se = np.array([1.0, 1000.0])
    employed = np.array([False, True])
    exposure = np.array([1.0, 0.0])
    with pytest.raises(ValueError):
        ev.self_employed_cut(se, employed, exposure, np.ones(2), 2.0)


RATES = ni.Rates(primary=12_000, upper=48_000, main=0.08, additional=0.02, secondary=6_000, employer=0.15, upper_secondary=48_000)


def test_pay_period_ni_moves_the_balance_and_income_of_the_displaced_only(tmp_path, monkeypatch):
    """36,000 a year, out 6 months, no pay cut: 480 employee and 450 employer NI more than on annual pay."""
    monkeypatch.setattr(ev.Setting, "ni_rates", RATES)
    d = tmp_path / "s"
    d.mkdir()
    (d / "config.json").write_text(json.dumps({"K": 1, "penalty": 0.0}))
    np.savez(d / "persons.npz", hh_index=np.array([0, 1]), rank=np.array([0, 0]), earnings=np.full(2, 36_000.0),
             age=np.array([40, 70]))
    np.save(d / "exposure.npy", np.zeros(2))
    np.save(d / "employed.npy", np.ones(2, bool))
    y = np.full(2, 10_000.0)
    t = dict(gov_balance=np.zeros(2), household_benefits=np.zeros(2), hbai_household_net_income=y, hbai_household_net_income_ahc=y,
             equiv_hbai_household_net_income=y, equiv_hbai_household_net_income_ahc=y, poverty_threshold_bhc=y, poverty_threshold_ahc=y,
             hh_w=np.ones(2), hh_n=np.ones(2))
    for k in ("baseline_flag", "s01_flag_taxnj6", "s01_flag_out", "s01_flag_re"):
        np.savez(d / f"{k}.npz", **t)
    a, b = (ev.household(ev.Setting("s", tmp_path, basis), 1, "flag", 6, False) for basis in ("annual", "period"))
    assert b["gov"] - a["gov"] == pytest.approx([930, 450])  # no employee NI at 70
    assert b["eq"] - a["eq"] == pytest.approx([-480, 0])
    assert b["eqa"] - a["eqa"] == pytest.approx([-480, 0])


def test_account_charges_corporation_tax_on_the_ni_the_exchequer_loses(monkeypatch):
    st, spells = toy(), {6: 1.0}
    st.ni_basis, st.ni_rates = "period", RATES
    p, pp = ev.probabilities(st), st.pp
    a = ev.account(st, p, spells)
    per_person = (ni.employer(pp["earnings"], pp["age"], RATES) - ni.employer(.45 * pp["earnings"], pp["age"], RATES)
                  - ni.gap(.9 * pp["earnings"], 6, pp["age"], RATES)[1])
    total = (pp["weight"] * p * per_person).sum()
    assert a["private_employer_ni_saved"] + a["public_employer_ni"] == pytest.approx(total)
