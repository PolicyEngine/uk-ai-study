"""The dynamics main case against the static one (statesim.evidence). Fakes only."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from statesim import engine as se
from statesim import evidence as ev
from statesim import ni
from uk_ai_study.dynamics import closure as ec
from uk_ai_study.dynamics import engine as de
from uk_ai_study.dynamics import maincase as mc
from uk_ai_study.dynamics import paths as dp


RATES = ni.Rates(primary=12_000, upper=48_000, main=0.08, additional=0.02, secondary=6_000, employer=0.15, upper_secondary=48_000)


def toy(n=400, seed=0):
    """As tests/test_statesim_evidence.py, with a few people who are not employees."""
    rng = np.random.default_rng(seed)
    group = rng.integers(1, 5, n).astype(float)
    expo = np.array([0, .6, .7, -.3, -.7])[group.astype(int)]
    theta = np.array([0, .67, .54, .62, .55])[group.astype(int)]
    employed = rng.random(n) < .9
    earn = np.where(employed, rng.lognormal(10.3, .5, n), 0.0)
    pp = dict(weight=rng.uniform(50, 500, n), group=group, age=rng.uniform(18, 66, n), earnings=earn,
              eligible=employed, sector=np.where(rng.random(n) < .25, "PUBLIC", "PRIVATE"),
              complementarity=theta, dividends=np.full(n, 1e4), employer_ni=.15 * np.clip(earn - 5000, 0, None),
              employer_pension=.05 * earn, pay_change=np.zeros(n))
    return SimpleNamespace(pp=pp, exposure=expo, employed=employed, cfg={"penalty": ev.PENALTY},
                           ni_basis="annual", ni_rates=RATES)


def setup(path=None, dyn=None, K=2, ratio=ev.PUBLIC_RATIO):
    st = toy()
    pp, path = st.pp, path or dp.single_cohort_path()
    risk, private = st.employed, mc.private_employees(st.employed, pp["sector"])
    n = len(risk)
    incl = lambda c: mc.inclusion("exposure", c, public_ratio=ratio, weight=pp["weight"],  # noqa: E731
                                  employed=st.employed, private=private, group=pp["group"], exposure=st.exposure,
                                  age=pp["age"], earnings=pp["earnings"])
    cohorts = de.cohort_probabilities(incl, path.cumulative)
    hh = np.arange(n) // 2
    eng = de.CohortEngine(de.People(hh, pp["weight"], risk, pp["age"], n // 2), cohorts,
                          de.rank_by_probability(hh, risk, cohorts.sum(axis=0)), K, dyn or de.SpellWeightsDynamics(pay_factor=1 - ev.PENALTY))
    return st, eng, private, path


def change(st, eng, private, path, t=0, rule="occupation", **kw):
    pp = st.pp
    return mc.survivor_pay_change(rule, weight=pp["weight"], earnings=pp["earnings"], p_t=eng.displaced_by(t),
                                  exposure=st.exposure, employed=st.employed, complementarity=pp["complementarity"],
                                  group=pp["group"], private=private, **kw)


def acc_of(st, eng, private, chg, t=0, **kw):
    pp = st.pp
    return mc.account(eng, t, earnings=pp["earnings"], employer_ni=pp["employer_ni"],
                      employer_pension=pp["employer_pension"], private=private, pay_change=chg,
                      baseline_dividends=float((pp["weight"] * pp["dividends"]).sum()), **kw)


def test_one_cohort_reproduces_static_probabilities_and_survivor_pay():
    st, eng, private, path = setup()
    p = ev.probabilities(st)
    assert eng.displaced_by(0) == pytest.approx(p, abs=1e-14)
    s = st.exposure - st.exposure[st.employed].min()
    want = ev.pay_pattern(st.pp["weight"], st.pp["earnings"], p, s, st.pp["complementarity"], st.pp["group"], private)
    assert change(st, eng, private, path) == pytest.approx(want, abs=1e-14)
    assert not change(st, eng, private, path, rule="none").any()  # the main case
    assert np.abs(want).max() == pytest.approx(ev.PAY_CAP)


@pytest.mark.parametrize("basis", ni.BASES)
@pytest.mark.parametrize("kappa", ec.MAIN_KAPPAS)
def test_one_cohort_with_dynamics_off_reproduces_every_line_of_the_static_account(kappa, basis):
    st, eng, private, path = setup()
    st.ni_basis = basis
    rates = dict(ni_rates=RATES, period=2027) if basis == "period" else {}
    chg = change(st, eng, private, path)
    for c in (chg, chg + np.where(private, 0.01, 0.0)):  # also with a survivor cost that is not zero
        st.pp["pay_change"] = c
        want = ev.account(st, ev.probabilities(st), kept=kappa)
        got = acc_of(st, eng, private, c, params=ec.MAIN_PARAMS.with_(kappa=kappa), **rates)
        assert want.pop("lost_pay_share") == se.lost_pay_share(penalty=ev.PENALTY)  # an input, not a line
        for k, v in want.items():
            assert got[k] == pytest.approx(v, rel=1e-11, abs=1e-5), k


def test_public_pay_never_becomes_profit():
    st, eng, private, path = setup()
    st.pp["sector"] = np.full(len(private), "PUBLIC")
    a = acc_of(st, eng, np.zeros_like(private), np.zeros(len(private)))
    assert a["profit"] == a["corporation_tax"] == 0 and a["dividend_factor"] == 1
    assert a["public_pay_saved"] > 0 and a["public_employer_ni"] > 0


def test_bases_differ_in_saving_but_not_in_public_employer_ni():
    st, eng, private, path = setup(dp.linear_path())
    chg = change(st, eng, private, path, 4)
    a, b = (acc_of(st, eng, private, chg, 4, saving_base=s) for s in mc.SAVING_BASES)
    assert a["labour_cost_saved"] == a["labour_cost_lost_in_year"] < b["labour_cost_saved"]
    assert b["labour_cost_saved"] == b["labour_cost_displaced_to_date"] == a["labour_cost_displaced_to_date"]
    assert a["public_employer_ni"] == b["public_employer_ni"] and a["public_pay_saved"] < b["public_pay_saved"]
    assert sum(b[k] for k in ec.LINES) == pytest.approx(b["labour_cost_saved"])


@pytest.mark.parametrize("path", [dp.linear_path(), dp.survey_path()])
def test_survivor_pay_nets_to_zero_every_year(path):
    st, eng, private, _ = setup(path)
    for t in range(5):
        chg = change(st, eng, private, path, t)
        assert np.abs(chg).max() == pytest.approx(ev.PAY_CAP) and not chg[~private].any()
        assert abs(acc_of(st, eng, private, chg, t)["survivor_pay_change"]) < 1e-4


def test_rho_scenario_is_closure_c_when_only_private_jobs_go():
    st, _, private, path = setup(dp.linear_path())
    pp = st.pp
    coh = np.tile(np.where(private, .01, 0.0), (len(path), 1))
    hh = np.arange(len(private)) // 2
    eng = de.CohortEngine(de.People(hh, pp["weight"], private, pp["age"], len(hh) // 2), coh,
                          se.within_household_rank(hh, private), 2, de.SpellWeightsDynamics())
    cost = pp["earnings"] + pp["employer_ni"] + pp["employer_pension"]
    chg = change(st, eng, private, path, 3, rule="rho", rho_kappa=.15, labour_cost=cost)
    arr = dict(earnings=pp["earnings"], employer_ni=pp["employer_ni"], employer_pension=pp["employer_pension"],
               complementarity=pp["complementarity"], baseline_dividends=1e9)
    prm = ec.MAIN_PARAMS
    want = eng.account(3, path, closure="c", params=prm, rho=.15, **arr)
    got = acc_of(st, eng, private, chg, 3, saving_base="displaced", params=prm)
    for k in ("profit", "corporation_tax", "labour_cost_saved", "survivor_uplift"):
        assert got[k] == pytest.approx(want[k])


def test_price_pass_through_applies_in_full_every_year():
    st, eng, private, path = setup(dp.linear_path())
    for t in (0, 4):
        a = acc_of(st, eng, private, np.zeros(len(private)), t)
        b = acc_of(st, eng, private, np.zeros(len(private)), t, params=ec.MAIN_PARAMS.with_(pi=.15))
        assert b["profit"] == pytest.approx(.85 * a["profit"])


def test_people_not_hired_differ_from_people_laid_off_in_jsa_only():
    """Two-thirds not hired is the main case with JSA take-up cut to a third, and nothing else."""
    dyn = mc.JSATakeup(de.HazardDynamics(de.spells_state_probabilities(), immediate_share=.244), .21)
    _, base, *_ = setup(dp.linear_path(), dyn)
    low = setup(dp.linear_path(), mc.JSATakeup(dyn.dynamics, .07))[1]
    eng = mc.nonhire_engine(base.pp, base.cohorts, base.rank, base.K, dyn, mc.NONHIRE_SHARE, masks=base.masks, q=base.q)
    assert type(mc.nonhire_engine(base.pp, base.cohorts, base.rank, base.K, dyn, 0.0)) is de.CohortEngine
    for t in (0, 3):
        assert eng.displaced_by(t) == pytest.approx(base.displaced_by(t)) and eng.coverage(t) == pytest.approx(base.coverage(t))
        assert eng.lost_pay_share(t) == pytest.approx(base.lost_pay_share(t))
        assert eng.unemployed(t) == pytest.approx(base.unemployed(t))
        a, b = dict(eng.weights(t)), dict(low.weights(t))
        assert a.keys() == b.keys() and all(a[k] == pytest.approx(b[k]) for k in a)
    with pytest.raises(ValueError):
        mc.nonhire_engine(base.pp, base.cohorts, base.rank, base.K, dyn, 1.5)


def test_negative_survivor_cost_only_on_request():
    with pytest.raises(ValueError):
        ec.account(10.0, -1.0)
    assert ec.account(10.0, -1.0, signed_survivor_cost=True)["profit"] == 11.0
    with pytest.raises(ValueError):
        ec.account(-10.0, 0.0, signed_survivor_cost=True)


@pytest.mark.parametrize("rule", ["exposure", "junior", "uniform", "compression", "top_loaded"])
@pytest.mark.parametrize("ratio", [0.0, 0.3, 0.5, 1.0])
def test_public_odds_follow_the_static_rule_at_7pct_and_hold_the_quota_in_every_cohort(rule, ratio):
    st = toy()
    pp, private = st.pp, mc.private_employees(st.employed, st.pp["sector"])
    f = lambda c: mc.inclusion(rule, c, public_ratio=ratio, weight=pp["weight"], employed=st.employed,  # noqa: E731
                               private=private, group=pp["group"], exposure=st.exposure, age=pp["age"],
                               earnings=pp["earnings"])
    assert f(.07) == pytest.approx(ev.probabilities(st, rule, ratio), abs=1e-14)
    total = pp["weight"][st.employed].sum()
    for path in (dp.linear_path(), dp.survey_path()):
        cohorts = de.cohort_probabilities(f, path.cumulative)
        assert cohorts @ pp["weight"] == pytest.approx(np.array(path.displacement) * total)
        if rule in ("exposure", "uniform"):  # in each cohort, within an occupation (nobody is near certain to go)
            for k in (1, 2, 3):
                g = st.employed & (pp["group"] == k)
                assert cohorts[2][g & ~private] == pytest.approx(ratio * cohorts[2][g & private].max())


def test_public_ratio_outside_0_1_is_refused():
    with pytest.raises(ValueError):
        setup(ratio=1.2)


def test_survey_path_is_the_published_number_then_our_extrapolation():
    p = dp.survey_path()
    assert p.cumulative[2] == pytest.approx(dp.SURVEY_JOB_LOSS) == pytest.approx(.0136)
    assert p.cumulative[4] == pytest.approx(.0136 * 5 / 3) and p.cumulative[4] < dp.linear_path().cumulative[4]


def test_jsa_rates_start_at_the_dwp_ones_and_follow_cpi_to_5p():
    assert mc.jsa_rates(2027) == ev.JSA_WEEKLY
    for y in range(2028, 2032):
        for k, rate in ev.JSA_WEEKLY.items():
            got = mc.jsa_rates(y)[k]
            assert abs(got - rate * dp.CPI[y] / dp.CPI[2027]) <= .025 + 1e-9
            assert (got * 20) == pytest.approx(round(got * 20), abs=1e-9)
    age, ok, pen = np.array([24, 40, 40, 40]), np.array([1, 1, 1, 0], bool), np.array([0, 0, 60 * 52.0, 0])
    assert mc.jsa_weekly(age, ok, pen, 2027) == pytest.approx(ev.jsa_weekly(age, ok, pen))
    up = mc.jsa_rates(2031)["25plus"]
    assert mc.jsa_weekly(age, ok, pen, 2031)[1:3] == pytest.approx([up, up - 10])  # the 50 pounds do not move


# ------------------------------------------------------------------ JSA take-up and runs
def test_jsa_takeup_splits_states_and_keeps_everything_else():
    base = de.HazardDynamics(de.spells_state_probabilities(inactive_share=None), immediate_share=.244)
    dyn = mc.JSATakeup(base, .6)
    for lag in range(5):
        a, b = base.year_states("25-49", lag), dyn.year_states("25-49", lag)
        assert sum(b.values()) == pytest.approx(1, abs=1e-12)
        for f, x in ((lambda s: s.lost_pay_share, 1), (lambda s: s.jsa_months, .6)):
            assert sum(p * f(s) for s, p in b.items()) == pytest.approx(x * sum(p * f(s) for s, p in a.items()))
        if lag:
            # 26 weeks: no JSA after the year of the job loss. Same states; the shares differ by rounding on some machines
            assert b == pytest.approx(a, rel=1e-12, abs=0)
    assert dyn.unemployed_share("25-49", 0) == base.unemployed_share("25-49", 0)
    with pytest.raises(ValueError):
        mc.JSATakeup(base, 1.1)


def test_run_inputs_by_kind():
    mask, e, surv = np.array([True, False]), np.array([1200.0, 1200.0]), np.array([1224.0, 1224.0])
    wk, old = np.array([100.0, 100.0]), np.array([7.0, 9.0])
    f = lambda k: mc.run_inputs(k, mask, e, surv, .1, wk, old)  # noqa: E731
    assert [f(k)["pay"][0] for k in ("re", "tax3", "taxnj9", "tax12", "out")] == pytest.approx([1080, 810, 270, 0, 0])
    assert all(f(k)["pay"][1] == 1224 for k in mc.RUNS)
    jsa = {k: None if f(k)["jsa"] is None else f(k)["jsa"].tolist() for k in mc.RUNS}
    assert jsa == {"re": None, "out": None, "out_jsa": [5200, 9], "tax3": [1300, 9], "tax6": [2600, 9],
                   "tax9": [2600, 9], "tax12": [2600, 9], "taxnj3": None, "taxnj6": None, "taxnj9": None}
    with pytest.raises(ValueError):
        f("taxnj12")


def test_saved_runs_cover_every_state_the_weights_can_ask_for():
    dyn = mc.JSATakeup(de.HazardDynamics(de.spells_state_probabilities(), immediate_share=.244))
    states = {s for lag in range(5) for s in dyn.year_states("all", lag)} | set(
        mc.JSATakeup(de.SpellWeightsDynamics()).year_states("all", 0)) | {None}
    asked = {"lo": set(), "hi": set()}

    def get(which):
        def g(run):
            asked[which].add(run)
            x = np.ones(1)
            return dict.fromkeys(("gov_balance", "household_benefits", "hbai_household_net_income",
                                  "hbai_household_net_income_ahc", "equiv_hbai_household_net_income",
                                  "equiv_hbai_household_net_income_ahc", "poverty_threshold_bhc",
                                  "poverty_threshold_ahc"), x)
        return g
    for s in states:
        mc.outcome(get("lo"), get("hi"), s, .3)
    assert asked["lo"] == set(mc.RUNS) and asked["hi"] == set(mc.RESPONSE_RUNS)
    assert len(mc.runs(de.pair_masks(4))) == 101 and len(mc.runs(de.pair_masks(4), response=True)) == 51


def test_top_three_pairs_lower_the_gap():
    assert de.top3_pair_masks(4) == (0, 1, 2, 3, 4, 5, 6, 8) and de.top3_pair_masks(2) == (0, 1, 2, 3)
    rng = np.random.default_rng(1)
    hh = np.repeat(np.arange(100), 4)
    p = rng.uniform(.02, .2, (1, 400))
    people = de.People(hh, np.ones(400), np.ones(400, bool), np.full(400, 40.0), 100)
    gap = [de.CohortEngine(people, p, de.rank_by_probability(hh, people.eligible, p[0]), 4, de.SpellWeightsDynamics(),
                           masks=m(4)).coverage(0)["gap_share"]
           for m in (de.pair_masks, de.top3_pair_masks, de.full_masks)]
    assert gap[0] > gap[1] > gap[2] == 0


# ---------------------------------------------------------------- National Insurance by pay period
def hh_gap(state, b=0b1, earnings=(36_000.0, 36_000.0), age=(40, 40)):
    """One household; mask 1 displaces its first member, mask 3 both."""
    return mc.household_ni_gap(np.array([0, 1]), b, 2, state, hh_index=np.array([0, 0]), n_hh=1,
                               earnings=np.array(earnings), age=np.array(age), rates=RATES)


def test_ni_gap_of_a_part_year_state_by_hand():
    # back on 32,400 a year (10% less) after 6 months: six pay slips of 2,700
    # by month: employee 6 x 8% x (2,700 - 1,000) = 816; employer 6 x 15% x (2,700 - 500) = 1,980
    # on annual pay of 16,200: 8% x 4,200 = 336; 15% x 10,200 = 1,530
    for lag_jsa in (6, 0):  # the same for a first-year spell and for an earlier cohort without JSA
        ee, er = hh_gap(de.YearState(6, lag_jsa, "re", .9))
        assert (ee[0], er[0]) == pytest.approx((480, 450))
    ee, er = hh_gap(de.YearState(6, 0, "re", .9), b=0b11, age=(40, 70))
    assert (ee[0], er[0]) == pytest.approx((480, 900))  # no employee NI at 70


@pytest.mark.parametrize("state", [None, de.YearState(0, 0, "re", .9), de.YearState(12, 6, "out"), de.YearState(12, 0, "inactive")])
def test_no_ni_gap_for_full_year_states(state):
    """At work all year (earlier cohorts at lower pay), or out all year."""
    assert hh_gap(state) == (0.0, 0.0)


def test_ni_gap_moves_balance_and_income_before_the_floor():
    run = {k: np.array([v]) for k, v in dict(
        gov_balance=0.0, household_benefits=0.0, hbai_household_net_income=300.0, hbai_household_net_income_ahc=300.0,
        equiv_hbai_household_net_income=300.0, equiv_hbai_household_net_income_ahc=300.0, poverty_threshold_bhc=1.0,
        poverty_threshold_ahc=1.0).items()}
    part, full = de.YearState(6, 0, "re", .9), de.YearState(0, 0, "re", .9)
    gap = (np.array([480.0]), np.array([450.0]))
    for alpha in (0.0, .4):
        a, b = (mc.outcome(lambda k: run, lambda k: run, part, alpha, g) for g in ((0.0, 0.0), gap))
        assert (a["gov"][0], b["gov"][0]) == pytest.approx((0, 930)) and (a["eq"][0], b["eq"][0]) == (300, 0)
    assert mc.outcome(lambda k: run, lambda k: run, full, .4, gap)["gov"][0] == 0


def test_employer_ni_lost_by_hand():
    x = dict(earnings=np.array([36_000.0]), age=np.array([40]), rates=RATES)
    part, back = de.YearState(6, 0, "re", .9), de.YearState(0, 0, "re", .9)
    # 15% x 30,000 = 4,500 before; 1,980 after 6 months out; 15% x 26,400 = 3,960 at lower pay all year
    assert mc.employer_ni_lost(part, employer_ni=np.array([4_500.0]), period=2031, **x)[0] == pytest.approx(2_520)
    assert mc.employer_ni_lost(back, employer_ni=np.array([4_500.0]), period=2031, **x)[0] == pytest.approx(540)
    # 200 of NI on salary-sacrificed pension contributions, half of it lost; charged only from 2029-30
    assert mc.employer_ni_lost(part, employer_ni=np.array([4_700.0]), period=2029, **x)[0] == pytest.approx(2_620)
    assert mc.employer_ni_lost(part, employer_ni=np.array([4_700.0]), period=2028, **x)[0] == pytest.approx(2_520)


def test_ni_basis_changes_the_saving_on_pay_lost_but_not_on_every_job_displaced():
    st, eng, private, _ = setup(dp.linear_path())
    zero, per = np.zeros(len(private)), dict(ni_rates=RATES, period=2030)
    a, b = (acc_of(st, eng, private, zero, 3, **k) for k in ({}, per))
    diff = b["labour_cost_saved"] - a["labour_cost_saved"]
    assert diff != 0 and diff == pytest.approx(b["private_employer_ni_saved"] - a["private_employer_ni_saved"])
    a, b = (acc_of(st, eng, private, zero, 3, saving_base="displaced", **k) for k in ({}, per))
    assert a["profit"] == b["profit"] and a["public_employer_ni"] != b["public_employer_ni"]
