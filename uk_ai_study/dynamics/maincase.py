"""The dynamics main case aligned with the static model (20 December 2026).

Its sourced numbers are read from ``statesim.evidence``: public-sector odds, JSA
and Universal Credit take-up, the pay cut on re-employment and the JSA rates.

Pure functions on person arrays; no Microcosm. The static reference is
``statesim.evidence``: its probabilities, survivor-pay rule and new-style JSA
amounts are called here, not copied. ``docs/dynamics/LONG_RUN.md``, "Main case
aligned with the static model", has the settings table.

Who is who. ``eligible`` (the engine's word) is everyone who can be displaced:
all employees, public and private. ``private`` is the subset whose saved labour
cost becomes company profit and whose survivors' pay moves. Public pay saved is
a separate line and never enters profit.
"""
from __future__ import annotations


from dataclasses import replace
from typing import Mapping

import numpy as np

from statesim import engine as se
from statesim import evidence as ev
from statesim import ni as pni
from uk_ai_study.dynamics import closure as ec
from uk_ai_study.dynamics import engine as de
from uk_ai_study.dynamics import paths as dp

#: A: firms save only the pay lost in the year (output-neutral); B: the full
#: cost of every job displaced to date, also after the worker is re-employed
SAVING_BASES = ("net", "displaced")
#: "none" is the main case; the others are scenarios
PAY_RULES = ("none", "occupation", "rho")


# ---------------------------------------------------------------- who loses a job
def private_employees(employed, sector) -> np.ndarray:
    return np.asarray(employed, bool) & (np.asarray(sector).astype(str) != "PUBLIC")


def inclusion(rule: str, rate: float, *, public_ratio: float, weight, employed, private, group, exposure, age,
              earnings) -> np.ndarray:
    """Probability of job loss by the time ``rate`` of all employees have lost theirs
    (``statesim.evidence.probabilities`` at any rate)."""
    if not 0 <= public_ratio <= 1:
        raise ValueError("public ratio must lie in [0, 1]")
    return de.rule_probabilities(rule, rate, weight=weight, eligible=employed, employed=employed, group=group,
                                 exposure=exposure, age=age, earnings=earnings,
                                 odds=np.where(private, 1.0, public_ratio))


#: share of AI job cuts that UK firms expecting cuts plan to make by hiring fewer
#: people: about two-thirds (Yotzov et al. 2026, PDF p. 17; all ages, the firm's
#: own cuts, half of the sample). Scenario only.
NONHIRE_SHARE = 2 / 3


def nonhire_engine(people: de.People, cohorts, rank, K: int, dynamics, share: float, masks=None, q=se.TAKEUP_Q):
    """Scoring engine in which ``share`` of all job losses are people not hired.

    The source does not say who they are, so the rule is neutral [assumption]:
    everyone's probability of job loss is split in the same proportion, in every
    occupation and at every age. A person not hired is represented by an
    employee like the one who keeps no job, and differs in one thing only: no
    new-style JSA (``youth.NoJSA``).
    """
    from uk_ai_study.dynamics import youth as yh

    if not 0 <= share <= 1:
        raise ValueError("non-hiring share must lie in [0, 1]")
    if share == 0:
        return de.CohortEngine(people, cohorts, rank, K, dynamics, masks=masks, q=q)
    return yh.TwoChannelEngine(people, (1 - share) * cohorts, share * cohorts, rank, K, dynamics, yh.NoJSA(dynamics),
                               masks=masks, q=q)


# ---------------------------------------------------------------- survivors' pay
def survivor_pay_change(rule: str, *, weight, earnings, p_t, exposure, employed, complementarity, group, private,
                        rho_kappa: float | None = None, labour_cost=None) -> np.ndarray:
    """Proportional pay change of each surviving private employee in one year.

    ``"none"``: no change (main case). ``"occupation"`` is
    ``statesim.evidence.pay_pattern`` at the year's cumulative displacement
    probability ``p_t``: net zero over the private survivors' expected wage
    bill. ``"rho"`` is closure (c)'s uplift, a share rho x kappa of the full
    labour cost of the private jobs displaced to date, spread by complementarity.
    """
    private = np.asarray(private, bool)
    if rule == "none":
        return np.zeros(len(private))
    if rule == "occupation":
        return ev.pay_pattern(weight, earnings, p_t, exposure - exposure[np.asarray(employed, bool)].min(),
                              complementarity, group, private, ev.PAY_CAP)
    if rule == "rho":
        if rho_kappa is None or labour_cost is None:
            raise ValueError("the rho rule needs rho_kappa and labour_cost")
        th_bar = float((complementarity * weight)[private].sum() / weight[private].sum())
        rel = np.where(private, complementarity / th_bar, 0.0)
        bill = float((weight * (1 - p_t) * rel * earnings).sum()) * (1 + se.EMPLOYER_NI_MARGINAL)
        saved = float((weight * p_t * labour_cost)[private].sum())
        return rho_kappa * saved / bill * rel
    raise ValueError(f"unknown survivor-pay rule {rule!r}")


# ---------------------------------------------------------------- National Insurance by pay period
#: from April 2029 the model charges NI on salary-sacrificed pension contributions above
#: £2,000 a year. The National Insurance Contributions (Employer Pensions Contributions)
#: Act 2026 gives the power; the limit is the government's stated intention. The model's
#: employer NI is then more than NI on pay, and is credited pro rata to months out of work
SACRIFICE_NI_FROM = 2029


def household_ni_gap(rank, b: int, K: int, state, *, hh_index, n_hh: int, earnings, age, rates) -> tuple:
    """Household (employee, employer) NI that the annual charge of the runs leaves
    out when the members in mask ``b`` spend the year in ``state``
    (``statesim.evidence.Setting.ni_gap``). Zero for anyone paid, or out of work,
    all year; in particular for earlier cohorts back at work at lower pay."""
    if state is None or not 0 < state.months_out < 12:
        return 0.0, 0.0
    m = se.state_mask(rank, b, K)
    parts = pni.gap(state.pay_factor * np.asarray(earnings, float), state.months_out, age, rates)
    return tuple(np.bincount(hh_index, weights=np.where(m, g, 0.0), minlength=n_hh) for g in parts)


def employer_ni_lost(state, *, earnings, employer_ni, age, rates, period: int) -> np.ndarray:
    """Employer NI no longer paid on each person who spends the year in ``state``.

    ``statesim.ni.employer_saving`` on pay. NI the model charges on
    salary-sacrificed pension contributions (from 2029-30) also stops for the
    months out of work, as those contributions do in the runs.
    """
    e = np.asarray(earnings, float)
    lost = pni.employer_saving(e, state.pay_factor * e, state.months_out, age, rates)
    if period >= SACRIFICE_NI_FROM:
        lost = lost + state.months_out / 12 * (np.asarray(employer_ni, float) - pni.employer(e, age, rates))
    return lost


# ---------------------------------------------------------------- public accounts
def account(eng: de.CohortEngine, t: int, *, earnings, employer_ni, employer_pension, private, pay_change,
            baseline_dividends: float, saving_base: str = "net", params: ec.ClosureParams | None = None,
            ni_rates: pni.Rates | None = None, period: int | None = None) -> dict:
    """``statesim.evidence.account`` for year ``t`` of a path, under either saving base.

    Employer NI on public pay follows the pay actually lost, because it offsets
    a fall in receipts the household runs already contain; it is the same under
    both bases. It is worked out state by state, as NI has a threshold.

    ``ni_rates`` (with ``period``, the tax year) charges NI on each month's pay
    (``statesim/ni.py``): the employer NI firms save on the pay lost in the year
    is then what the Exchequer loses. None is the annual charge, where it falls
    in proportion to pay. The "displaced" base credits the whole employer NI of
    the job, which the former employer stops paying on either charge.
    """
    if saving_base not in SAVING_BASES:
        raise ValueError(f"unknown saving base {saving_base!r}")
    params = ec.params_for_year(params or ec.MAIN_PARAMS, t)
    w, e, ni = eng.pp.weight, np.asarray(earnings, float), np.asarray(employer_ni, float)
    pen = np.asarray(employer_pension, float)
    # On the "displaced" base, public pay saved is the full pay of every public job displaced to date, while
    # public_employer_ni covers only pay lost in the year: employer NI on former public workers' new private jobs is left out,
    # so the gain after public pay saved is, if anything, understated.
    private = np.asarray(private, bool)
    public = np.asarray(eng.pp.eligible, bool) & ~private
    p_t, lost = eng.displaced_by(t), eng.lost_pay_share(t)
    gone = lost if saving_base == "net" else p_t
    states, q = eng.person_state_distribution(t)
    if ni_rates is None:  # the paper before 27 December 2026
        lost_cost = lost * (e + ni + pen)
        ni_public = p_t * sum(q[:, j] * np.minimum(ni, se.EMPLOYER_NI_MARGINAL * e * st.lost_pay_share)
                              for j, st in enumerate(states))
        ni_private = lost * ni
    else:
        ni_public = ni_private = p_t * sum(
            q[:, j] * employer_ni_lost(st, earnings=e, employer_ni=ni, age=eng.pp.age, rates=ni_rates, period=period)
            for j, st in enumerate(states))
        lost_cost = lost * (e + pen) + ni_private
    job_cost = p_t * (e + ni + pen)
    saved = float((w * (lost_cost if saving_base == "net" else job_cost))[private].sum())
    paid = float((w * (1 - p_t) * pay_change * e * (1 + se.EMPLOYER_NI_MARGINAL))[private].sum())
    acc = ec.account(saved, paid, params, signed_survivor_cost=True)
    used = acc.pop("params")
    acc.update(closure="main", saving_base=saving_base, closure_params=used, survivor_pay_change=paid,
               labour_cost_lost_in_year=float((w * lost_cost)[private].sum()),
               labour_cost_displaced_to_date=float((w * p_t * (e + ni + pen))[private].sum()),
               public_employer_ni=float((w * ni_public)[public].sum()),
               private_employer_ni_saved=float((w * ni_private)[private].sum()),
               public_pay_saved=params.kappa * float((w * gone * e)[public].sum()),
               public_pension_saved=params.kappa * float((w * gone * pen)[public].sum()),
               public_displaced_m=float((w * p_t)[public].sum() / 1e6),
               baseline_dividends=baseline_dividends,
               dividend_factor=1 + acc["uk_household_payout"] / baseline_dividends)
    return acc


# ---------------------------------------------------------------- new-style JSA
def jsa_rates(period: int) -> dict:
    """Weekly rates: the 2027-28 ones in ``statesim.evidence``, raised with the
    CPI index of ``paths`` afterwards and rounded to 5p."""
    k = dp.CPI[period] / dp.CPI[min(dp.CPI)]
    return {name: round(round(rate * k / 0.05) * 0.05, 2) for name, rate in ev.JSA_WEEKLY.items()}


def jsa_weekly(age, qualifies, pension_income, period: int) -> np.ndarray:
    """``statesim.evidence.jsa_weekly`` at the rates of ``period``. The pension
    disregard is a cash amount fixed in the regulations, so it is not raised."""
    rates = jsa_rates(period)
    rate = np.where(np.asarray(age) >= 25, rates["25plus"], rates["under25"])
    cut = np.clip(np.asarray(pension_income) / 52 - ev.JSA_PENSION_DISREGARD, 0, None)
    return np.where(qualifies, np.clip(rate - cut, 0, None), 0.0)


class JSATakeup:
    """A ``Dynamics`` in which only a share of those entitled claim new-style JSA.

    Each state with JSA months splits into a claim and a no-claim state, as in
    ``statesim.evidence.combos``: poverty then counts the people who do and do
    not claim, not an average of the two.
    """

    def __init__(self, dynamics, share: float = ev.JSA_TAKEUP):
        if not 0 <= share <= 1:
            raise ValueError("JSA take-up must lie in [0, 1]")
        self.dynamics, self.share = dynamics, share

    def year_states(self, band, lag) -> Mapping[de.YearState, float]:
        out: dict = {}
        for st, pr in self.dynamics.year_states(band, lag).items():
            for key, x in ((st, self.share), (replace(st, jsa_months=0), 1 - self.share)):
                de._add(out, key, pr * x)
        return out

    def __getattr__(self, name):  # unemployed_share, months_in, check, ...
        if name == "dynamics":  # not set yet (copying)
            raise AttributeError(name)
        return getattr(self.dynamics, name)


# ---------------------------------------------------------------- the simulation runs
#: runs at the first dividend factor, for each displaced mask and UC claim mode
RUNS = ("re", "out", "out_jsa", "tax3", "tax6", "tax9", "tax12", "taxnj3", "taxnj6", "taxnj9")
#: runs at the second factor: the response to dividends is taken without a JSA
#: claim, as in the static model (``ev_occ_f115``)
RESPONSE_RUNS = ("re", "out", "taxnj3", "taxnj6", "taxnj9")


#: displaced people earn nothing in these runs, so the pay cut on re-employment
#: does not enter them and sets that differ only in it can share them
NO_PAY_RUNS = ("out", "out_jsa", "tax12")


def runs(masks, response: bool = False) -> list[tuple[int, str, str]]:
    """Every (mask, UC claim mode, run type) made at one dividend factor."""
    kinds = RESPONSE_RUNS if response else RUNS
    return [(0, "flag", "re")] + [(b, m, k) for b in sorted(masks) if b for m in de.MODES for k in kinds]


def run_inputs(kind: str, mask, earnings, survivor_pay, penalty: float, jsa_weekly, jsa_reported) -> dict:
    """Pay, share of the year worked and new-style JSA of one run (as ``evidence.run_setting``)."""
    if kind not in RUNS:
        raise ValueError(f"unknown run {kind!r}")
    months = int(kind.lstrip("taxnj")) if kind.startswith("tax") else 0 if kind == "re" else 12
    work = (12 - months) / 12
    jsa = 12 if kind == "out_jsa" else min(months, de.JSA_MAX_MONTHS) if kind.startswith("tax") \
        and not kind.startswith("taxnj") else 0
    return {"pay": np.where(mask, work * (1 - penalty) * earnings, survivor_pay), "work": work,
            "jsa": np.where(mask, jsa_weekly * 52 * jsa / 12, jsa_reported) if jsa else None}


def outcome(lo, hi, state, alpha: float, ni_gap: tuple = (0.0, 0.0)) -> dict:
    """Household outcome at the account's dividend factor.

    ``lo`` and ``hi`` read a run at the two factors. The level comes from
    ``lo``; ``alpha`` times the dividend response of the same state without a
    JSA claim is added, as ``statesim.evidence.combos`` does. ``ni_gap``:
    ``household_ni_gap`` of the state.
    """
    o = de.household_outcome(lo, state, nojsa_runs=True, ni_gap=ni_gap)
    if not alpha:
        return o
    nj = state if state is None else replace(state, jsa_months=0)
    a, b = (de.household_outcome(x, nj, nojsa_runs=True, ni_gap=ni_gap) for x in (lo, hi))
    return {k: o[k] + alpha * (b[k] - a[k]) for k in o}
