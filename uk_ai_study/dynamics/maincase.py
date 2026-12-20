"""The dynamics main case aligned with the static model (20 December 2026).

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


import numpy as np

from statesim import engine as se
from statesim import evidence as ev
from uk_ai_study.dynamics import closure as ec
from uk_ai_study.dynamics import engine as de

#: A: firms save only the pay lost in the year (output-neutral); B: the full
#: cost of every job displaced to date, also after the worker is re-employed
SAVING_BASES = ("net", "displaced")
PAY_RULES = ("occupation", "rho")
#: "constant": the static rule as it is, largest group change 2% every year;
#: "cumulative": the 2% is reached only at 7% displaced, as round 4's uplift was
CAP_PATHS = ("constant", "cumulative")


# ---------------------------------------------------------------- who loses a job
def at_risk(employed, sector, public_ratio: float = ev.PUBLIC_RATIO) -> tuple[np.ndarray, np.ndarray]:
    """(everyone who can be displaced, private employees)."""
    employed = np.asarray(employed, bool)
    private = employed & (np.asarray(sector).astype(str) != "PUBLIC")
    if public_ratio not in (0.0, 1.0):
        raise ValueError("public ratio must be 0 or 1 here; other ratios are static-only")
    return (employed if public_ratio else private), private


# ---------------------------------------------------------------- survivors' pay
def survivor_pay_change(rule: str, *, weight, earnings, p_t, exposure, employed, complementarity, group, private,
                        phase: float = 1.0, cap_path: str = "constant", rho_kappa: float | None = None,
                        labour_cost=None) -> np.ndarray:
    """Proportional pay change of each surviving private employee in one year.

    ``"occupation"`` is ``statesim.evidence.pay_pattern`` at the year's
    cumulative displacement probability ``p_t``: net zero over the private
    survivors' expected wage bill. ``"rho"`` is closure (c)'s uplift, a share
    rho x kappa of the full labour cost of the private jobs displaced to date,
    spread by complementarity (scenario only).
    """
    private = np.asarray(private, bool)
    if rule == "occupation":
        if cap_path not in CAP_PATHS:
            raise ValueError(f"unknown cap path {cap_path!r}")
        cap = ev.PAY_CAP * (phase if cap_path == "cumulative" else 1.0)
        return ev.pay_pattern(weight, earnings, p_t, exposure - exposure[np.asarray(employed, bool)].min(),
                              complementarity, group, private, cap)
    if rule == "rho":
        if rho_kappa is None or labour_cost is None:
            raise ValueError("the rho rule needs rho_kappa and labour_cost")
        th_bar = float((complementarity * weight)[private].sum() / weight[private].sum())
        rel = np.where(private, complementarity / th_bar, 0.0)
        bill = float((weight * (1 - p_t) * rel * earnings).sum()) * (1 + se.EMPLOYER_NI_MARGINAL)
        saved = float((weight * p_t * labour_cost)[private].sum())
        return rho_kappa * saved / bill * rel
    raise ValueError(f"unknown survivor-pay rule {rule!r}")


# ---------------------------------------------------------------- public accounts
def account(eng: de.CohortEngine, t: int, *, earnings, employer_ni, employer_pension, private, pay_change,
            baseline_dividends: float, saving_base: str = "net", params: ec.ClosureParams | None = None) -> dict:
    """``statesim.evidence.account`` for year ``t`` of a path, under either saving base.

    Employer NI on public pay follows the pay actually lost, because it offsets
    a fall in receipts the household runs already contain; it is the same under
    both bases. It is worked out state by state, as NI has a threshold.
    """
    if saving_base not in SAVING_BASES:
        raise ValueError(f"unknown saving base {saving_base!r}")
    params = ec.params_for_year(params or ec.MAIN_PARAMS, t)
    w, e, ni = eng.pp.weight, np.asarray(earnings, float), np.asarray(employer_ni, float)
    pen = np.asarray(employer_pension, float)
    private = np.asarray(private, bool)
    public = np.asarray(eng.pp.eligible, bool) & ~private
    p_t, lost = eng.displaced_by(t), eng.lost_pay_share(t)
    gone = lost if saving_base == "net" else p_t
    saved = float((w * gone * (e + ni + pen))[private].sum())
    paid = float((w * (1 - p_t) * pay_change * e * (1 + se.EMPLOYER_NI_MARGINAL))[private].sum())
    acc = ec.account(saved, paid, params, signed_survivor_cost=True)
    used = acc.pop("params")
    states, q = eng.person_state_distribution(t)
    ni_lost = sum(q[:, j] * np.minimum(ni, se.EMPLOYER_NI_MARGINAL * e * st.lost_pay_share)
                  for j, st in enumerate(states))
    acc.update(closure="main", saving_base=saving_base, closure_params=used, survivor_pay_change=paid,
               labour_cost_lost_in_year=float((w * lost * (e + ni + pen))[private].sum()),
               labour_cost_displaced_to_date=float((w * p_t * (e + ni + pen))[private].sum()),
               public_employer_ni=float((w * p_t * ni_lost)[public].sum()),
               public_pay_saved=params.kappa * float((w * gone * e)[public].sum()),
               public_pension_saved=params.kappa * float((w * gone * pen)[public].sum()),
               public_displaced_m=float((w * p_t)[public].sum() / 1e6),
               baseline_dividends=baseline_dividends,
               dividend_factor=1 + acc["uk_household_payout"] / baseline_dividends)
    return acc
