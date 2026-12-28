"""Multi-year cohort accounting on a statically aged cross-section (item B).

Year t of the path holds the cohorts displaced at the start of years 0..t,
at lags 0..t years. Every outcome is an exact first-order expectation over
household states; there are no random draws. The engine reuses statesim's
rank trick (``state_probabilities`` over displacement masks of a household's
K highest-risk eligible employees) and its expectation, benefit-mix and
take-up conventions, generalised to several cohorts (docs/dynamics/engine.md).

What the engine consumes (frozen interfaces; C is wired through
``spells_state_probabilities``, E through ``CohortEngine.account`` and F
through ``takeup_claim_probability`` and ``key_takeup_inputs``, selected by
``run_path.py --takeup f``; ``--takeup constant`` keeps the round-4 q'):

- C ``state_probabilities(age_band: str, lag_months: float) -> Mapping`` with
  keys "out", "reemployed", "inactive" (probabilities summing to one) for a
  worker ``lag_months`` after displacement, and ``pay_factor(lag_years: int)
  -> float``, pay on re-employment relative to pre-displacement pay.
- E ``account(labour_cost_saved: float, survivor_cost: float, params) ->
  Mapping`` with at least "corporation_tax" and "uk_household_payout" (£).
- F ``claim_probability(entitlement, months_out, base_flag, *, prior=None)
  -> ndarray`` in [0, 1] per household with a displaced benefit unit, where
  ``months_out`` is the spell clock (months since displacement) and ``prior``
  last year's probability. The claim decision is one persistent draw per unit
  across years (PR #41), so the engine never re-mixes take-up each year:
  ``persistent_claim`` chains F over the years with ``prior`` and the
  resulting household array for year t is passed to ``weights(t, claim=...)``.
  In the run-path scoring F is evaluated per (mask, year state) instead
  (``weights(t, claim=callable)``), because entitlement depends on the state:
  ``key_takeup_inputs`` reads it from the paired claim- and flag-mode runs.

What the engine provides: for each year, household weights over keys
(mask b, take-up mode m, YearState j), each household's weights summing to
one; outcome lookups are injected, so the same weights drive the remote run
(analysis/dynamics/run_path.py) and the reproduction of statesim's saved
arrays. Pure numpy: testable without Microcosm.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Iterator, Mapping, Protocol, Sequence

import numpy as np

from statesim import engine as se
from uk_ai_study import shocks

#: run grid for months out of work within a year (statesim's run points)
RUN_GRID = (0, 3, 6, 9, 12)
#: contributory JSA lasts 26 weeks from the start of the claim (6 months)
JSA_MAX_MONTHS = 6
#: ONS UNEM01 age bands (C may refine; the engine only passes the label on)
AGE_BANDS = ((16, "16-17"), (18, "18-24"), (25, "25-49"), (50, "50-64"), (65, "65+"))
MODES = ("flag", "claim")
NONE = None  # state key for households with no displaced member in the mask


# ------------------------------------------------------------------ interfaces
class StateProbabilities(Protocol):
    def __call__(self, age_band: str, lag_months: float) -> Mapping[str, float]: ...


class PayFactor(Protocol):
    def __call__(self, lag_years: int) -> float: ...


class Account(Protocol):
    def __call__(self, labour_cost_saved: float, survivor_cost: float, params: Mapping | None) -> Mapping: ...


class ClaimProbability(Protocol):
    def __call__(self, entitlement: np.ndarray, months_out: np.ndarray, base_flag: np.ndarray,
                 *, prior: np.ndarray | None = None) -> np.ndarray: ...


def statesim_account(labour_cost_saved: float, survivor_cost: float, params: Mapping | None = None) -> dict:
    """Round-4 closed account (stub for item E): statesim.engine.closed_account."""
    return se.closed_account(labour_cost_saved, survivor_cost, uk_share=se.ROUND4_UK_SHARE)


def constant_claim_probability(q: float = se.TAKEUP_Q) -> ClaimProbability:
    """Round-4 take-up mixing (``--takeup constant``): q' for every displaced household."""
    def claim_probability(entitlement, months_out, base_flag, *, prior=None):
        p = np.full(np.shape(base_flag), float(q))
        return p if prior is None else np.maximum(p, prior)
    return claim_probability


def takeup_claim_probability(q: float = se.TAKEUP_Q, elasticity: float = 0.0,
                             ref_entitlement: float | None = None) -> ClaimProbability:
    """Item F's ``takeup.claim_probability`` behind the engine's interface.

    ``q`` is F's q' (``takeup.SETTINGS``), ``elasticity`` and
    ``ref_entitlement`` its entitlement gradient (sensitivity only).
    """
    from functools import partial

    from uk_ai_study.dynamics import takeup

    return partial(takeup.claim_probability, q=q, elasticity=elasticity, ref_entitlement=ref_entitlement)


def uc_year(get: Callable[[str], Mapping], state: "YearState | None") -> np.ndarray:
    """Household UC over the year in ``state`` from one mode's saved runs,
    mixed over months as ``household_outcome`` mixes benefits."""
    if state is None or state.months_out == 0:
        return np.asarray(get("re")["universal_credit"], float)
    return np.asarray(benefit_mix(state.months_out, state.jsa_months, get("out_jsa")["universal_credit"],
                                  get("out")["universal_credit"], get("re")["universal_credit"]), float)


def key_takeup_inputs(uc_claim: np.ndarray, uc_flag: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """F's (entitlement, base_flag) for one (mask, state) from household UC
    in the claim-mode and flag-mode runs.

    The claim-mode run sets ``would_claim_uc`` for the displaced benefit
    units only, so claim minus flag UC is the UC the displaced unit gets by
    claiming: positive exactly where it is unflagged and entitled; there it
    is F's entitlement and ``base_flag`` is False. Where the two runs give the
    same UC the household is treated as flagged (``base_flag`` True,
    entitlement = claim-mode UC): either the displaced unit already claims
    under its survey flag (both runs identical, so the claim probability does
    not matter) or it is not entitled to UC (F gives 0, flag mode). Household
    level, not benefit unit: a pair mask with two displaced units has one
    entitlement, their sum.
    """
    c, f = np.asarray(uc_claim, float), np.asarray(uc_flag, float)
    gain = c - f
    if np.any(gain < -1e-6 * np.maximum(1.0, np.abs(c))):
        raise ValueError("claim-mode UC below flag-mode UC: the runs are not paired")
    unflagged = gain > 0
    return np.where(unflagged, gain, c), ~unflagged


def persistent_claim(claim_probability: ClaimProbability, entitlement_by_year: Sequence[np.ndarray],
                     months_since_by_year: Sequence[np.ndarray], base_flag: np.ndarray) -> list[np.ndarray]:
    """Household claim-mode probability for each year, one persistent draw per unit.

    Year 0 calls F without a prior; later years pass last year's array as
    ``prior`` (F's ``carry_forward``: a unit that claimed keeps claiming while
    entitled), so take-up is never re-mixed from scratch each year.
    """
    out, prior = [], None
    for ent, months in zip(entitlement_by_year, months_since_by_year):
        cur = np.asarray(claim_probability(ent, months, base_flag, prior=prior), float)
        out.append(np.clip(cur, 0.0, 1.0))
        prior = out[-1]
    return out


def age_band(age: np.ndarray) -> np.ndarray:
    """UNEM01 band label of each (baseline) age; nobody ages in the engine."""
    age = np.asarray(age, float)
    out = np.full(age.shape, AGE_BANDS[0][1], dtype=object)
    for lo, label in AGE_BANDS:
        out[age >= lo] = label
    return out


# ------------------------------------------------------------------ year states
@dataclass(frozen=True, order=True)
class YearState:
    """A displaced worker's year: months out of work, JSA months, how it ends.

    ``months_out`` is on RUN_GRID and counts months with no pay (12 for a
    whole year out or inactive); ``end`` is "re" (re-employed for the rest of
    the year at ``pay_factor``), "out" (unemployed at year end) or
    "inactive" (left the labour force). Non-working states carry pay_factor 1.
    """

    months_out: int
    jsa_months: int
    end: str
    pay_factor: float = 1.0

    @property
    def lost_pay_share(self) -> float:
        """Share of pre-displacement annual pay lost in the year."""
        return self.months_out / 12 + (12 - self.months_out) / 12 * (1 - self.pay_factor)


def tent(x: float, grid: Sequence[float] = RUN_GRID) -> list[tuple[int, float]]:
    """Linear (tent) weights of x on the grid; preserves the mean of linear functions."""
    x = min(max(float(x), grid[0]), grid[-1])
    for lo, hi in zip(grid[:-1], grid[1:]):
        if x <= hi:
            a = (x - lo) / (hi - lo)
            return [(lo, 1 - a), (hi, a)] if 0 < a < 1 else [(hi if a >= 1 else lo, 1.0)]
    return [(grid[-1], 1.0)]  # pragma: no cover


def _add(d: dict, k, v: float) -> None:
    if v:
        d[k] = d.get(k, 0.0) + v


class Dynamics(Protocol):
    def year_states(self, band: str, lag: int) -> Mapping[YearState, float]: ...
    def unemployed_share(self, band: str, lag: int) -> float: ...


@dataclass(frozen=True)
class SpellWeightsDynamics:
    """Dynamics off: statesim's spell distribution in the displacement year,
    everyone re-employed from the next year at a flat pay factor, no
    inactivity. Reproduces statesim's year-one world exactly."""

    spell_weights: Mapping = None
    pay_factor: float = 1 - se.REEMPLOYMENT_PENALTY

    def _w(self):
        return {int(s): float(w) for s, w in (self.spell_weights or se.SPELL_WEIGHTS).items()}

    def year_states(self, band, lag):
        if lag > 0:
            return {YearState(0, 0, "re", self.pay_factor): 1.0}
        return {(YearState(s, min(s, JSA_MAX_MONTHS), "re", self.pay_factor) if s < 12
                 else YearState(12, JSA_MAX_MONTHS, "out")): w for s, w in self._w().items()}

    def unemployed_share(self, band, lag):
        return sum(s / 12 * w for s, w in self._w().items()) if lag == 0 else 0.0


@dataclass(frozen=True)
class HazardDynamics:
    """Adapter from item C's interface to within-year year states.

    Evaluates ``state_probabilities`` on a grid of ``steps_per_month`` points
    a month. Only the re-employment curve is differenced: re-employment is
    absorbing in C, so its increments are the distribution of the time to the
    first job at every lag, and are required to be non-negative (an error,
    never a clip). P(inactive) can fall after about 12 months, as people
    return to work or to unemployment (docs/dynamics/spells.md), so it is
    never differenced. A job found at a step sits at the step midpoint
    (trapezoid rule) and is tent-binned onto RUN_GRID with months without pay
    equal to its time; everyone not re-employed by the end of the year has a
    full year without pay and is split between "out" and "inactive" by the
    end-of-year levels. Masses and months without pay are therefore exact.

    JSA is paid in the lag-0 year only (26 weeks from the start of the claim):

    - ``jsa="unemployed"`` (default): JSA only in months spent unemployed.
      A job found at s carries min(s, 6) JSA months; the unemployed at year
      end carry 6. Those inactive at year end carry the rest of the cohort's
      expected JSA months, ``int_0^6 P(out) dm`` (expected unemployed months
      in the first six, i.e. expected unemployed months capped at 6), as a
      tent-binned mean on (0, 3, 6). Exact in aggregate if unemployment runs
      from displacement to the exit; people re-employed through inactivity
      keep min(s, 6) and the inactive absorb the difference
      (docs/dynamics/engine.md). A negative remainder is clamped and
      reported by ``check``.
    - ``jsa="round4"``: every month without work up to 6 carries JSA,
      including after an exit to inactivity (statesim and
      ``spells_round4_rerun.py``'s ``with_jsa`` rows).
    """

    state_probabilities: StateProbabilities
    pay_factor: PayFactor = lambda lag_years: 1 - se.REEMPLOYMENT_PENALTY  # noqa: E731
    steps_per_month: int = 4
    jsa: str = "unemployed"
    #: share j re-employed at lag 0 (job-to-job moves, notice periods) at
    #: ``pay_factor``, mixed into any ``state_probabilities``:
    #: P = (1 - j) P + j (0, 1, 0). They land in YearState(0, 0, "re") in every
    #: year and draw no JSA. 0 skips the step (earlier results exact). Do not
    #: also pass C's own ``immediate_share``: that would apply j twice.
    immediate_share: float = 0.0

    def __post_init__(self):
        if self.jsa not in ("unemployed", "round4"):
            raise ValueError(f"jsa must be 'unemployed' or 'round4', got {self.jsa!r}")
        if not 0 <= self.immediate_share < 1:
            raise ValueError("immediate_share must lie in [0, 1)")

    def _grid(self, band, lag):
        n = 12 * self.steps_per_month
        months = 12 * lag + np.arange(n + 1) / self.steps_per_month
        keys = ("out", "reemployed", "inactive")
        try:  # C accepts arrays of lags; scalar-only fakes fall back to a loop
            res = self.state_probabilities(band, months)
            tab = np.column_stack([np.broadcast_to(np.asarray(res[k], float), months.shape) for k in keys])
        except (TypeError, ValueError):
            tab = np.array([[float(self.state_probabilities(band, float(m))[k]) for k in keys] for m in months])
        if np.any(np.abs(tab.sum(axis=1) - 1) > 1e-9) or np.any(tab < -1e-12):
            raise ValueError(f"state_probabilities({band!r}, lag {lag}) must be non-negative and sum to one")
        j = self.immediate_share
        if j:  # skipped at j = 0, so earlier results are unchanged bit for bit
            tab = (1 - j) * tab
            tab[:, 1] += j
        return months - 12 * lag, tab

    def _job_flows(self, band, lag):
        x, tab = self._grid(band, lag)
        d_re = np.diff(tab[:, 1])
        if np.any(d_re < -1e-12):
            raise ValueError(f"P(reemployed) falls at lag {lag} ({band!r}): re-employment must be absorbing")
        return x, tab, np.maximum(d_re, 0.0)  # removes float noise below 1e-12 only

    def _inactive_jsa(self, x, tab, d_re) -> tuple[float, float]:
        """(mean JSA months of those inactive at the end of year 0, amount clamped)."""
        in_end = tab[-1, 2]
        if in_end <= 0:
            return 0.0, 0.0
        if self.jsa == "round4":
            return float(JSA_MAX_MONTHS), 0.0
        k = x <= JSA_MAX_MONTHS + 1e-12
        expected = float(np.trapezoid(tab[k, 0], x[k]))  # E[unemployed months in the first 6]
        mid = (x[:-1] + x[1:]) / 2
        re_jsa = float((d_re * np.minimum(mid, JSA_MAX_MONTHS)).sum())
        rest = expected - re_jsa - JSA_MAX_MONTHS * tab[-1, 0]
        mean = rest / in_end
        clamped = min(max(mean, 0.0), float(JSA_MAX_MONTHS))
        return clamped, abs(mean - clamped) * in_end

    def check(self, band, lag) -> float:
        """Total adjustment made: negative re-employment increments (an error
        above 1e-12, so only float noise) plus any clamp of the inactive JSA
        months. Zero for C's probabilities."""
        x, tab = self._grid(band, lag)
        noise = float(-np.minimum(np.diff(tab[:, 1]), 0).sum())
        if lag > 0:
            return noise
        return noise + self._inactive_jsa(x, tab, np.maximum(np.diff(tab[:, 1]), 0.0))[1]

    def year_states(self, band, lag):
        x, tab, d_re = self._job_flows(band, lag)
        pf = float(self.pay_factor(lag))
        lag0 = lag == 0
        jsa_full = JSA_MAX_MONTHS if lag0 else 0
        out: dict = {}
        _add(out, YearState(0, 0, "re", pf), tab[0, 1])
        mid = (x[:-1] + x[1:]) / 2
        for s, d in zip(mid, d_re):
            if d:
                for g, a in tent(s):
                    st = (YearState(g, min(g, JSA_MAX_MONTHS) if lag0 else 0, "re", pf) if g < 12
                          else YearState(12, jsa_full, "out"))
                    _add(out, st, d * a)
        _add(out, YearState(12, jsa_full, "out"), tab[-1, 0])
        if lag0:
            mean, _ = self._inactive_jsa(x, tab, d_re)
            for g, a in tent(mean, (0, 3, 6)):
                _add(out, YearState(12, g, "inactive"), tab[-1, 2] * a)
        else:
            _add(out, YearState(12, 0, "inactive"), tab[-1, 2])
        total = sum(out.values())
        if abs(total - 1) > 1e-9:  # pragma: no cover - guarded by _grid
            raise RuntimeError(f"year states sum to {total}")
        return out

    def months_in(self, band, lag, key: str = "out", m0: float = 0.0, m1: float = 12.0) -> float:
        """Expected months in state ``key`` between months m0 and m1 of the lag year."""
        x, tab = self._grid(band, lag)
        j = ("out", "reemployed", "inactive").index(key)
        k = (x >= m0 - 1e-12) & (x <= m1 + 1e-12)
        return float(np.trapezoid(tab[k, j], x[k]))

    def unemployed_share(self, band, lag):
        return self.months_in(band, lag, "out") / 12

    def inactive_share(self, band, lag):
        return self.months_in(band, lag, "inactive") / 12


def spells_state_probabilities(*, by_age: bool = False, **kw) -> StateProbabilities:
    """Item C's ``spells.state_probabilities`` behind the engine's interface.

    ``by_age=False`` uses C's all-ages band (the round-4 reading and the G3/G5
    references); ``True`` maps the engine's UNEM01 labels onto C's bands
    (16-17 and 18-24 pooled as 16-24 by C; 50-64 and 65+ as 50+). ``kw`` goes to
    C unchanged (``inactive_share``, ``hazard_scale``, ``inactive_returns``,
    ``never_return``, ``window``). C takes one band per call.
    """
    from uk_ai_study.dynamics import spells

    to_c = {"50-64": "50+", "65+": "50+"}

    def state_probabilities(band, lag_months):
        return spells.state_probabilities(to_c.get(band, band) if by_age else "all", lag_months, **kw)
    return state_probabilities


def hazard_state_probabilities(hazards=(0.206, 0.192, 0.068), breaks=(6.0, 12.0)) -> StateProbabilities:
    """Round-4 piecewise-constant exit hazards (UNEM01 2025 fit) as a C stub:
    every exit goes to re-employment (no inactivity split)."""
    def survival(m):
        s, lo = 1.0, 0.0
        for h, hi in zip(hazards, tuple(breaks) + (np.inf,)):
            s *= np.exp(-h * (min(m, hi) - lo))
            if m <= hi:
                break
            lo = hi
        return float(s)

    def state_probabilities(band, lag_months):
        s = survival(lag_months)
        return {"out": s, "reemployed": 1 - s, "inactive": 0.0}
    return state_probabilities


# ------------------------------------------------------------------ displacement
def rule_probabilities(rule: str, rate: float, *, weight, eligible, employed, group, exposure,
                       age, earnings, odds=None) -> np.ndarray:
    """statesim.results.rule_probabilities with the aggregate rate as an argument.

    ``odds`` multiplies each person's odds within an occupation, as
    ``public_ratio`` does in ``statesim.evidence.probabilities`` (equal to it at
    its rate). The quota does not change: lower odds for some raise the others'.

    The quota is ``rate`` times ALL baseline employees in every rule. Equal to
    the frozen statesim function at its RATE (tests/dynamics/test_dyn_engine.py).
    """
    from statesim import results as sr  # constants and the weighted quantile only

    el, w, g = np.asarray(eligible, bool), np.asarray(weight, float), np.asarray(group)
    employed = np.asarray(employed, bool)
    exposure, age, earn = np.asarray(exposure, float), np.asarray(age, float), np.asarray(earnings, float)
    quota = rate * float(w[employed].sum())
    expo = exposure - exposure[employed].min()
    if odds is not None:
        odds = np.asarray(odds, float)
        el = el & (odds > 0)
    p = np.zeros(len(w))
    if rate <= 0:
        return p
    if rule in ("exposure", "junior", "uniform"):
        e = np.ones_like(expo) if rule == "uniform" else expo
        groups = np.unique(g[el])
        emp = {k: float(w[el & (g == k)].sum()) for k in groups}
        mean_e = {k: float(np.average(e[el & (g == k)], weights=w[el & (g == k)])) for k in groups}
        raw = {k: emp[k] * mean_e[k] for k in groups}
        if odds is not None:
            raw = {k: float((w * e * odds)[el & (g == k)].sum()) for k in groups}
        if sum(raw.values()) <= 0:
            raw = dict(emp)
        scale = quota / sum(raw.values())
        tilt = np.where(age < 25, sr.JUNIOR_MULT, 1.0) if rule == "junior" else np.ones(len(w))
        tilt = tilt if odds is None else tilt * odds
        for k in groups:
            m = np.flatnonzero(el & (g == k))
            if raw[k] > 0:
                p[m] = shocks.prescribed_inclusion_probabilities(w[m], raw[k] * scale, tilt[m])
        return p
    idx = np.flatnonzero(el)
    if rule == "compression":
        med_e = sr._weighted_quantile(exposure[el], w[el], 0.5)
        top = sr._weighted_quantile(earn[el], w[el], 2 / 3)
        tilt = np.where((exposure > med_e) & (earn >= top), sr.COMPRESSION_MULT, 1.0)
    elif rule == "top_loaded":
        med = sr._weighted_quantile(earn[el], w[el], 0.5)
        tilt = np.where(expo > 0, expo, 1e-9) * np.where(age < 25, sr.JUNIOR_MULT, 1.0) \
            * np.where(earn >= med, sr.HIGH_WAGE_MULT, sr.LOW_WAGE_MULT)
    else:
        raise ValueError(rule)
    tilt = tilt if odds is None else tilt * odds
    p[idx] = shocks.prescribed_inclusion_probabilities(w[idx], quota, tilt[idx])
    return p


def cohort_probabilities(inclusion: Callable[[float], np.ndarray], cumulative: Sequence[float]) -> np.ndarray:
    """P_i(displaced in cohort c) = pi_i(C_c) - pi_i(C_{c-1}); shape (n_cohorts, n).

    Cohorts are mutually exclusive and sum to pi_i(C_T); quotas are shares of
    baseline employees, and capping at one is respected because pi is
    monotone in the rate (checked).
    """
    levels = [inclusion(c) for c in cumulative]
    prev = np.zeros_like(levels[0])
    out = []
    for lv in levels:
        d = lv - prev
        if np.any(d < -1e-12):
            raise ValueError("inclusion probabilities must be monotone in the cumulative rate")
        out.append(np.maximum(d, 0.0))
        prev = lv
    return np.array(out)


def rank_by_probability(hh_index: np.ndarray, eligible: np.ndarray, p_ref: np.ndarray) -> np.ndarray:
    """Within-household rank of eligible people by descending p_ref (ties: person order).

    Fix p_ref once (inclusion at the path's final cumulative rate) so ranks
    are the same in every year.
    """
    hh_index = np.asarray(hh_index)
    idx = np.flatnonzero(eligible)
    order = idx[np.lexsort((idx, -np.asarray(p_ref, float)[idx], hh_index[idx]))]
    rank = np.full(len(hh_index), -1)
    seen: dict = {}
    for i in order:
        h = hh_index[i]
        rank[i] = seen.get(h, 0)
        seen[h] = rank[i] + 1
    return rank


def single_masks(K: int) -> tuple[int, ...]:
    """b = 0 plus one displaced rank (the 'single displacement' run design)."""
    return (0,) + tuple(1 << r for r in range(K))


def pair_masks(K: int) -> tuple[int, ...]:
    """Single displacement plus the pair of ranks 0 and 1."""
    return single_masks(K) + ((0b11,) if K >= 2 else ())


def top3_pair_masks(K: int) -> tuple[int, ...]:
    """Single displacement plus every pair among ranks 0, 1 and 2. With public
    employees at risk and young people not hired, ``pair_masks`` leaves more
    than 1% of job losses unrepresented by 2031-32 (gate G2); this does not."""
    return tuple(sorted({*single_masks(K), *(b for b in (0b011, 0b101, 0b110) if b < 2 ** K)}))


def full_masks(K: int) -> tuple[int, ...]:
    return tuple(range(2 ** K))


def collapse(b: int, allowed: Iterable[int]) -> int:
    """Map mask b onto an allowed mask by dropping its highest-rank bits.

    Ranks are ordered by descending risk, so a multiply-displaced household
    is represented by the displacement of its highest-risk members, never
    sent to baseline (Fable 5.2 review).
    """
    allowed = set(allowed)
    while b not in allowed:
        b &= ~(1 << (b.bit_length() - 1))
    return b


# ------------------------------------------------------------------ the engine
@dataclass
class People:
    """Person arrays the engine needs (baseline cross-section of one period)."""

    hh_index: np.ndarray
    weight: np.ndarray
    eligible: np.ndarray
    age: np.ndarray
    n_hh: int


class CohortEngine:
    """Household weights over (mask, mode, year state) for each year of a path.

    ``cohorts``: array (n_years, n_people) of P_i(displaced in cohort c);
    ``dynamics``: maps (age band, lag) to a distribution over YearState;
    ``masks``: allowed masks (``single_masks(K)``, ``pair_masks``, ``full_masks``).
    """

    def __init__(self, people: People, cohorts: np.ndarray, rank: np.ndarray, K: int, dynamics: Dynamics,
                 masks: Sequence[int] | None = None, q: float = se.TAKEUP_Q):
        self.pp, self.cohorts, self.rank, self.K = people, np.asarray(cohorts, float), np.asarray(rank), K
        self.dynamics = dynamics
        self.masks = tuple(full_masks(K) if masks is None else masks)
        if 0 not in self.masks:
            raise ValueError("mask 0 must be allowed")
        self.q = q  # round-4 q' used when weights() gets no claim (--takeup constant)
        self.band = age_band(people.age)
        self._ys: dict = {}

    # ---- person level
    def displaced_by(self, t: int) -> np.ndarray:
        return self.cohorts[: t + 1].sum(axis=0)

    def _year_states(self, band, lag):
        if (band, lag) not in self._ys:
            self._ys[(band, lag)] = dict(self.dynamics.year_states(band, lag))
        return self._ys[(band, lag)]

    def person_state_distribution(self, t: int) -> tuple[list, np.ndarray]:
        """(states, Q) with Q[i, j] = P(state j | i displaced by year t)."""
        states: dict = {}
        p_t = self.displaced_by(t)
        rows = []
        for c in range(t + 1):
            for band in np.unique(self.band):
                for st, pr in self._year_states(band, t - c).items():
                    j = states.setdefault(st, len(states))
                    rows.append((c, band, j, pr))
        Q = np.zeros((len(p_t), len(states)))
        safe = np.where(p_t > 0, p_t, 1.0)
        for c, band, j, pr in rows:
            sel = self.band == band
            Q[sel, j] += self.cohorts[c, sel] / safe[sel] * pr
        return list(states), Q

    def lost_pay_share(self, t: int) -> np.ndarray:
        """Expected share of annual pay person i loses in year t (unconditional)."""
        out = np.zeros(len(self.pp.weight))
        for c in range(t + 1):
            for band in np.unique(self.band):
                sel = self.band == band
                lps = sum(pr * st.lost_pay_share for st, pr in self._year_states(band, t - c).items())
                out[sel] += self.cohorts[c, sel] * lps
        return out

    def unemployed(self, t: int) -> float:
        """Expected weighted number of displaced people unemployed, averaged over year t."""
        tot = 0.0
        for c in range(t + 1):
            for band in np.unique(self.band):
                sel = self.band == band
                tot += float((self.pp.weight * self.cohorts[c])[sel].sum()) * self.dynamics.unemployed_share(band, t - c)
        return tot

    # ---- coverage
    def coverage(self, t: int) -> dict:
        """Expected displaced weight not represented exactly in year t.

        ``rank_gap``: held by people ranked K or beyond (treated as survivors);
        ``second_order_gap``: displaced people in households whose mask is
        collapsed onto a smaller allowed mask (multiply-displaced).
        """
        w, p = self.pp.weight, self.displaced_by(t)
        el = self.rank >= 0
        expected = float((w * p)[el].sum())
        rank_gap = se.coverage_gap(p, w, self.rank, self.K)
        probs = se.state_probabilities(p, self.pp.hh_index, self.rank, self.K, self.pp.n_hh)
        member_w = np.zeros((self.K, self.pp.n_hh))
        for r in range(self.K):
            sel = self.rank == r
            member_w[r, self.pp.hh_index[sel]] = w[sel]
        second = 0.0
        for b in range(2 ** self.K):
            dropped = b & ~collapse(b, self.masks)
            for r in range(self.K):
                if (dropped >> r) & 1:
                    second += float((probs[b] * member_w[r]).sum())
        return {"expected_displaced": expected, "rank_gap": rank_gap, "second_order_gap": second,
                "gap_share": (rank_gap + second) / expected if expected else 0.0}

    # ---- household weights
    def weights(self, t: int, claim: np.ndarray | None = None) -> Iterator[tuple[tuple, np.ndarray]]:
        """Yield ((b, mode, state), household weight) for year t.

        Households with no displaced member in mask b carry mode "flag" and
        state NONE. Weights of each household sum to one over all keys.
        ``claim`` is the household probability of the claim mode in year t:
        None (the constant q', ``--takeup constant``), a household array (from
        ``persistent_claim``), or a callable ``claim(b, state) -> household
        array`` for a claim probability that depends on the mask and year state
        (item F through ``key_takeup``, ``--takeup f``). Only the split between
        the two modes changes, so the weights still sum to one.
        """
        n_hh, hh = self.pp.n_hh, self.pp.hh_index
        p_t = self.displaced_by(t)
        probs = se.state_probabilities(p_t, hh, self.rank, self.K, n_hh)
        merged: dict = {}
        for b in range(2 ** self.K):
            kb = collapse(b, self.masks)
            merged[kb] = merged.get(kb, 0.0) + probs[b]
        states, Q = self.person_state_distribution(t)
        Qr = np.zeros((self.K, n_hh, len(states)))
        present = np.zeros((self.K, n_hh), bool)
        for r in range(self.K):
            sel = self.rank == r
            Qr[r, hh[sel]] = Q[sel]
            present[r, hh[sel]] = True
        per_key = callable(claim)
        q = None if per_key else np.clip(np.full(n_hh, self.q) if claim is None else np.asarray(claim, float), 0.0, 1.0)
        for b in sorted(merged):
            pb = merged[b]
            bits = [r for r in range(self.K) if (b >> r) & 1]
            has = np.zeros(n_hh, bool)
            mix = np.zeros((n_hh, len(states)))
            for r in bits:
                has |= present[r]
                mix += Qr[r]
            n_bits = np.zeros(n_hh)
            for r in bits:
                n_bits += present[r]
            mix /= np.maximum(n_bits, 1)[:, None]
            none_w = np.where(has, 0.0, pb)
            if none_w.any():
                yield (b, "flag", NONE), none_w
            if not bits:
                continue
            for j, st in enumerate(states):
                wj = np.where(has, pb * mix[:, j], 0.0)
                if not wj.any():
                    continue
                qk = np.clip(np.asarray(claim(b, st), float), 0.0, 1.0) if per_key else q
                for m, wm in (("flag", wj * (1 - qk)), ("claim", wj * qk)):
                    if wm.any():
                        yield (b, m, st), wm

    # ---- closed account
    def account(self, t: int, path, *, earnings, employer_ni, employer_pension, complementarity,
                baseline_dividends: float, closure: str = "round4", lam: float | None = None,
                account: Account | None = None, params=None, rho: float | None = None,
                saving_base: str = "displaced") -> dict:
        """Closed account for year t, computed ex ante from person arrays.

        Notation (docs/dynamics/GATES.md, "Alternative closures"): L_i = pay +
        employer NI + employer pension of eligible (private) employees, P_i(t)
        = ``displaced_by(t)``, B_t = sum w (1 - P_i(t)) (theta_i / theta_bar) e_i
        x 1.15 and u_t = ``path.survivor_uplift(t)``.

        - ``"round4"``: saved S_t = sum w (expected lost pay share in year t) L_i,
          summed over cohorts; survivor cost U_t = u_t B_t
          (statesim.results.closed_account conventions).
        - ``"a"``: saved S_t^a = sum w P_i(t) L_i (cumulative displaced pay,
          lost-pay share 1 at every lag); U_t unchanged.
        - ``"b"``: S_t as round 4; the uplift rate is cut to
          u_t^b = min(u_t, lam S_t / B_t), so U_t^b = min(U_t, lam S_t) and
          profit >= (1 - lam) S_t. ``lam`` is U/S of the single-cohort 7% path at
          t = 0 (``closure_lambda``).
        - ``"c"`` (NOT pre-registered; literature review 2026-12-09): saved
          S_t^a as (a); net rent R_t = kappa S_t^a; survivor cost U_t = rho R_t
          (``rho`` default ``closure.RHO_C``), so the uplift rate is U_t / B_t.
          ``params`` default ``closure.C_PARAMS`` (kappa 0.3, pi phased to 0.3,
          s 0.25); the account then takes the input cost (1 - kappa) S_t^a off
          first, so profit is (1 - pi_t)(R_t - U_t).

        ``params`` (a ``closure.ClosureParams``) with ``pi_phase_years`` > 0
        is evaluated at year t (``closure.params_for_year``).

        ``saving_base`` (closure c only): ``"displaced"`` (default) is S_t^a,
        the full labour cost of everyone displaced to date, also after they are
        re-employed elsewhere; ``"net"`` is S_t, the labour cost actually lost
        in year t (months out of work and the pay penalty on re-employment).
        ``"net"`` is the output-neutral bound: a re-filled job is not counted
        as a saving (OBR EFO March 2026, Box 2.2, holds GDP fixed; literature
        review 2026-12-12).

        ``account`` splits (saved, survivor cost) into lines; default item E's
        ``closure.account`` (reference parameters reproduce round 4). The
        dividend factor is 1 + UK-household payout / baseline dividends and
        falls below one if profit is negative. ``survivor_uplift_rate`` is the
        rate the simulations must pay survivors (u_t, or u_t^b under "b").
        """
        from uk_ai_study.dynamics import closure as ec

        if account is None:
            account = ec.account
        if closure == "c" and params is None:
            params = ec.C_PARAMS
        # off the round-4 defaults the account records its parameters (in force in year t)
        record = closure == "c" or (isinstance(params, ec.ClosureParams) and params != ec.ClosureParams())
        if isinstance(params, ec.ClosureParams):
            params = ec.params_for_year(params, t)
        w, el = self.pp.weight, np.asarray(self.pp.eligible, bool)
        e = np.asarray(earnings, float)
        cost = e + np.asarray(employer_ni, float) + np.asarray(employer_pension, float)
        p_t = self.displaced_by(t)
        s4 = float((w * self.lost_pay_share(t) * cost)[el].sum())
        s_a = float((w * p_t * cost)[el].sum())
        th = np.asarray(complementarity, float)
        th_bar = float((th * w)[el].sum() / w[el].sum())
        base = float((w * (1 - p_t) * th / th_bar * e * (1 + se.EMPLOYER_NI_MARGINAL))[el].sum())
        rate = path.survivor_uplift(t)
        paid = rate * base
        if closure == "round4":
            saved = s4
        elif closure == "a":
            saved = s_a
        elif closure == "b":
            if lam is None or not 0 <= lam < 1:
                raise ValueError("closure 'b' needs lam in [0, 1)")
            saved = s4
            if paid > lam * s4:
                paid = lam * s4
                rate = paid / base
        elif closure == "c":
            rho = ec.RHO_C if rho is None else rho
            if not 0 <= rho <= 1:
                raise ValueError("closure 'c' needs rho in [0, 1]")
            if not isinstance(params, ec.ClosureParams):
                raise ValueError("closure 'c' needs ClosureParams (kappa sets the net rent)")
            if isinstance(saving_base, str):
                if saving_base not in ("displaced", "net"):
                    raise ValueError(f"unknown saving base {saving_base!r}")
                theta = 1.0 if saving_base == "displaced" else 0.0
            else:  # share theta of re-filled jobs that is new output: s4 + theta (S^a - s4)
                theta = float(saving_base)
                if not 0 <= theta <= 1:
                    raise ValueError("a numeric saving base must lie in [0, 1]")
            saved = s_a if theta == 1 else s4 if theta == 0 else s4 + theta * (s_a - s4)  # ends exact
            paid = rho * params.kappa * saved
            rate = paid / base
        else:
            raise ValueError(f"unknown closure {closure!r}")
        acc = dict(account(float(saved), float(paid), params))
        used = acc.pop("params", None)
        acc.update(closure=closure, lam=lam, labour_cost_saved=saved, survivor_uplift_paid=paid,
                   survivor_uplift_rate=rate, survivor_uplift_rate_round4=path.survivor_uplift(t),
                   lost_pay_saved_round4=s4, cumulative_pay_displaced=s_a, uplift_base=base,
                   baseline_dividends=baseline_dividends,
                   dividend_factor=1 + acc["uk_household_payout"] / baseline_dividends)
        # recorded only off the round-4 defaults, so earlier outputs are unchanged
        if closure == "c":
            acc.update(rho=rho, net_rent=params.kappa * saved, closure_pre_registered=False)
            if saving_base != "displaced":  # recorded only off the default
                acc["saving_base"] = saving_base
        if record:
            acc["closure_params"] = used
        return acc

    def stock(self, t: int, key: str = "out", m0: float = 0.0, m1: float = 12.0, lags=None) -> float:
        """Expected weighted number of displaced people in state ``key``,
        averaged over year t, counting months m0..m1 of cohorts at ``lags``
        (default all). Needs dynamics with ``months_in`` (HazardDynamics)."""
        tot = 0.0
        for c in range(t + 1):
            if lags is not None and t - c not in lags:
                continue
            for band in np.unique(self.band):
                sel = self.band == band
                tot += float((self.pp.weight * self.cohorts[c])[sel].sum()) \
                    * self.dynamics.months_in(band, t - c, key, m0, m1) / 12
        return tot

    def unemployed_by_duration(self, t: int) -> dict:
        """Year-t average unemployed stock by elapsed duration (cohorts displaced
        at the start of their year): <6 and 6-12 months from lag 0, 12-24 from
        lag 1, 24+ from older lags (gate G3)."""
        out = {"lt6": self.stock(t, "out", 0, 6, lags={0}), "m6_12": self.stock(t, "out", 6, 12, lags={0}),
               "m12_24": self.stock(t, "out", lags={1}), "gt24": self.stock(t, "out", lags=set(range(2, t + 1)))}
        tot = sum(out.values())
        return {**out, "shares": {k: v / tot if tot else 0.0 for k, v in out.items()}}


def closure_lambda(eng: "CohortEngine", path, **arrays) -> float:
    """lam = U / S of a single-cohort engine at t = 0 under the round-4 account
    (closure (b), GATES.md). ``eng`` must hold the single 7% cohort with the
    dynamics in use; ``arrays`` are those of ``CohortEngine.account``."""
    acc = eng.account(0, path, closure="round4", **arrays)
    return acc["survivor_uplift_paid"] / acc["labour_cost_saved"]


# ------------------------------------------------------------------ outcomes
def benefit_mix(months_out: int, jsa_months: int, b_out_jsa, b_out, b_re):
    """statesim.engine.benefit_mix with JSA months separate from months out
    (exit to inactivity before JSA runs out; no JSA after the first year)."""
    if not 0 <= jsa_months <= min(months_out, JSA_MAX_MONTHS):
        raise ValueError("JSA months must lie within months out and the 6-month limit")
    j = min(jsa_months, JSA_MAX_MONTHS)
    return (j / 12) * b_out_jsa + ((months_out - j) / 12) * b_out + ((12 - months_out) / 12) * b_re


def run_type(state: YearState | None, nojsa_runs: bool = False) -> str:
    """The simulation run whose taxes represent a year state.

    "re" for no months out; "tax{s}" for s months out then re-employed (and
    "tax12" for a whole year without pay with JSA; "out" without JSA). The
    tax{s} runs carry min(s, 6) JSA months in taxable income, a small bias for
    states with fewer JSA months (docs/dynamics/engine.md). With
    ``nojsa_runs`` (the 2026 main case, which made them) a state without any
    JSA month reads "taxnj{s}", whose taxable income has no JSA in it.
    """
    if state is None or state.months_out == 0:
        return "re"
    if state.months_out == 12 and state.jsa_months == 0:
        return "out"  # a whole year without pay or JSA (lag >= 1): no JSA in taxable income
    return f"tax{'nj' if nojsa_runs and state.jsa_months == 0 else ''}{state.months_out}"


def household_outcome(get: Callable[[str], Mapping], state: YearState | None, nojsa_runs: bool = False,
                      ni_gap: tuple = (0.0, 0.0)) -> dict:
    """gov, equivalised BHC/AHC income and thresholds for one key.

    ``get(run)`` returns the saved arrays of a run ("out_jsa", "out", "re",
    "tax3".."tax12") for the key's mask and mode. Mirrors
    statesim.results._household with the generalised benefit mix. ``ni_gap``:
    household (employee, employer) NI that the runs' annual charge leaves out
    (``maincase.household_ni_gap``); it is read only for a part-year state.
    """
    if state is None or state.months_out == 0:
        t = get("re")
        gov, hbai = t["gov_balance"], t["hbai_household_net_income"]
    else:
        t = get(run_type(state, nojsa_runs))
        # without a JSA month the "out_jsa" run has no weight, and may not exist
        jsa_run = "out" if nojsa_runs and state.jsa_months == 0 else "out_jsa"
        bmix = benefit_mix(state.months_out, state.jsa_months, get(jsa_run)["household_benefits"],
                           get("out")["household_benefits"], get("re")["household_benefits"])
        ee, er = ni_gap
        gov = t["gov_balance"] + t["household_benefits"] - bmix + ee + er
        hbai = np.maximum(0, t["hbai_household_net_income"] - t["household_benefits"] + bmix - ee)
    h0 = t["hbai_household_net_income"]
    fac = np.divide(t["equiv_hbai_household_net_income"], h0, out=np.zeros_like(h0), where=h0 > 0)
    housing = h0 - t["hbai_household_net_income_ahc"]
    ha = t["hbai_household_net_income_ahc"]
    fac_a = np.divide(t["equiv_hbai_household_net_income_ahc"], ha, out=fac.copy(), where=ha > 0)
    return {"gov": gov, "eq": hbai * fac, "eqa": (hbai - housing) * fac_a,
            "thr": t["poverty_threshold_bhc"], "thra": t["poverty_threshold_ahc"]}


def outcome_stream(weights: Iterable[tuple[tuple, np.ndarray]], lookup: Callable[[int, str, str], Mapping]):
    """(weight, outcome) pairs for statesim.results.summarise.

    ``lookup(b, mode, run)`` returns saved run arrays for mask b and mode.
    """
    for (b, m, st), w in weights:
        yield w, household_outcome(lambda run, b=b, m=m: lookup(b, m, run), st)


def runs_needed(keys: Iterable[tuple]) -> set[tuple[int, str, str]]:
    """Distinct (mask, mode, run) simulations a set of weight keys reads."""
    need = set()
    for b, m, st in keys:
        if st is None or st.months_out == 0:
            need.add((b, m, "re"))
        else:
            need |= {(b, m, run_type(st)), (b, m, "out_jsa"), (b, m, "out"), (b, m, "re")}
    return need
