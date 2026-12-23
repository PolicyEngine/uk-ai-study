"""Item I: move part of the displacement quota from layoffs to jobs not filled by 16-24s.

Design: docs/dynamics/youth_hiring.md. Nothing here runs a simulation; the
functions work on the person arrays the engine already holds (``engine.npz``).

The quota never grows. Each year's cohort is split into two channels:

- ``layoff``: (1 - s) x the cohort the path already has (every age);
- ``nonhire``: s x the cohort's head count, placed on eligible 16-24s in
  proportion to their own layoff probability.

Both channels are baseline private employees. A young employee stands in for
the entrant who would have filled the job (nobody enters the cross-section, so
a baseline non-employee has no pay to lose and would score zero). The channels
differ in the state, not the person: a job never held builds no National
Insurance record, so the non-hire channel draws no contributory JSA.

Only for the ``exposure`` rule: ``junior`` and ``top_loaded`` already tilt
towards under-25s, and adding this channel to them would count the age
gradient twice (PLAN.md, conservation rule I / age tilt).
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Mapping, Sequence

import numpy as np

from uk_ai_study.dynamics import engine as de

#: ages whose hiring is reduced [issue #37]
YOUNG_AGES = (16, 25)
#: shares of the yearly quota moved to non-hiring: PLAN.md grid (0, 0.5, 1) plus the central value [choice]
SHARES = (0.0, 0.25, 0.5, 1.0)
#: central share [choice, proposed; docs/dynamics/youth_hiring.md, "The share"]: with one pool
#: for the economy it lowers 16-24 employment in the most exposed groups by 13% in three years
CENTRAL_SHARE = 0.25
#: rules the channel may be combined with (the others already tilt by age)
ALLOWED_RULES = ("exposure",)


def is_young(age, ages: tuple[float, float] = YOUNG_AGES) -> np.ndarray:
    age = np.asarray(age, float)
    return (age >= ages[0]) & (age < ages[1])


@dataclass(frozen=True)
class Reallocation:
    """Two cohort arrays of shape (n_years, n_people) that sum to the quota."""

    layoff: np.ndarray
    nonhire: np.ndarray
    #: share of each (year, pool) head count actually moved (<= the share asked for)
    realised: np.ndarray
    pools: tuple

    @property
    def total(self) -> np.ndarray:
        return self.layoff + self.nonhire

    def realised_share(self, weight, t: int | None = None) -> float:
        """Non-hires as a share of everyone displaced (in year t, or by the end)."""
        w = np.asarray(weight, float)
        n = self.nonhire if t is None else self.nonhire[t]
        a = self.total if t is None else self.total[t]
        tot = float((a * w).sum())
        return float((n * w).sum()) / tot if tot else 0.0


def reallocate(cohorts, weight, eligible, young, share: float, *, pool=None, cap: float = 1.0) -> Reallocation:
    """Split each year's cohort into layoffs and non-hires of the young.

    ``cohorts`` (n_years, n) are the path's cohort probabilities. In each
    pool (``pool`` labels people, e.g. the occupation group; ``None`` is one
    pool for the whole economy) and year, a share s of the pool's head count
    q = sum w p moves to the young of that pool, in proportion to w p:

        layoff_i  = (1 - s) p_i                    for everyone,
        nonhire_i = s p_i q / q_young              for the young.

    So sum w (layoff + nonhire) = q exactly: the quota never grows, in any
    pool or year. s is ``share`` unless a young person would run out of
    room: each keeps room for the layoff probability the path gives them over
    all its years, so non-hire probabilities may add up to at most ``cap``
    minus that. s is then the largest value that fits and the rest of the
    pool's quota stays as layoffs (``realised`` records s; the rule is
    cautious, because layoffs shrink as s grows). A pool with no young at
    risk keeps s = 0.
    """
    p = np.asarray(cohorts, float)
    if p.ndim != 2:
        raise ValueError("cohorts must have shape (n_years, n_people)")
    if not 0 <= share <= 1:
        raise ValueError("share must lie in [0, 1]")
    if not 0 < cap <= 1:
        raise ValueError("cap must lie in (0, 1]")
    w, el = np.asarray(weight, float), np.asarray(eligible, bool)
    yg = np.asarray(young, bool) & el
    if np.any(p[:, ~el] != 0):
        raise ValueError("cohort probabilities outside the eligible universe")
    labels = np.zeros(p.shape[1], int) if pool is None else np.asarray(pool)
    pools = tuple(np.unique(labels[el]))
    layoff, nonhire = p.copy(), np.zeros_like(p)
    realised = np.zeros((p.shape[0], len(pools)))
    cum, reserve = np.zeros(p.shape[1]), p.sum(axis=0)
    for c in range(p.shape[0]):
        for k, g in enumerate(pools):
            m = el & (labels == g)
            my = m & yg & (p[c] > 0)
            q, qy = float((w * p[c])[m].sum()), float((w * p[c])[my].sum())
            if share == 0 or q <= 0 or qy <= 0:
                continue
            mult = q / qy  # >= 1
            # non-hire probability so far + s p mult <= cap - (layoff probability over the whole path)
            room = cap - reserve[my] - cum[my]
            s = max(min(share, float(np.min(room / (p[c, my] * mult)))), 0.0)
            layoff[c, m] = (1 - s) * p[c, m]
            nonhire[c, my] = s * p[c, my] * mult
            realised[c, k] = s
        cum += nonhire[c]
    out = Reallocation(layoff, nonhire, realised, pools)
    check(out, p, w, cap=cap)
    return out


def check(r: Reallocation, cohorts, weight, *, cap: float = 1.0, tol: float = 1e-9) -> None:
    """Conservation rules of item I; raises on any breach."""
    p, w = np.asarray(cohorts, float), np.asarray(weight, float)
    if np.any(r.layoff < 0) or np.any(r.nonhire < 0):
        raise RuntimeError("negative cohort probability")
    before, after = (p * w).sum(axis=1), (r.total * w).sum(axis=1)
    if np.any(np.abs(after - before) > tol * np.maximum(before, 1.0)):
        raise RuntimeError("the reallocation changed a year's quota")
    if np.any(r.total.sum(axis=0) > max(cap, float(p.sum(axis=0).max(initial=0.0))) + tol):
        raise RuntimeError("cumulative probability above the cap")


class NoJSA:
    """A ``Dynamics`` with the contributory JSA months removed from every state.

    The non-hire channel: same spell lengths and endings as the wrapped
    dynamics, no National Insurance record and therefore no JSA.
    """

    def __init__(self, dynamics):
        self.dynamics = dynamics

    def year_states(self, band, lag) -> Mapping[de.YearState, float]:
        out: dict = {}
        for st, pr in self.dynamics.year_states(band, lag).items():
            k = replace(st, jsa_months=0)
            out[k] = out.get(k, 0.0) + pr
        return out

    def __getattr__(self, name):  # unemployed_share, months_in, check, ...
        return getattr(self.dynamics, name)


class TwoChannelEngine(de.CohortEngine):
    """``CohortEngine`` whose displaced are layoffs or non-hires.

    Masks, household state probabilities, coverage and the closed account
    read the total (layoff + nonhire), so the saved runs are read exactly as
    before; only the mix of year states of each person changes. ``rank`` must
    be the one saved with the runs (``engine.npz``): the masks of the saved
    arrays name people by that rank, so it is never recomputed from the new
    probabilities.
    """

    def __init__(self, people: de.People, layoff, nonhire, rank, K: int, dynamics, nonhire_dynamics,
                 masks: Sequence[int] | None = None, q: float | None = None):
        kw = {} if q is None else {"q": q}
        layoff, nonhire = np.asarray(layoff, float), np.asarray(nonhire, float)
        super().__init__(people, layoff + nonhire, rank, K, dynamics, masks=masks, **kw)
        self.channels = (de.CohortEngine(people, layoff, rank, K, dynamics, masks=masks, **kw),
                         de.CohortEngine(people, nonhire, rank, K, nonhire_dynamics, masks=masks, **kw))

    def person_state_distribution(self, t: int):
        states: dict = {}
        parts = []
        for ch in self.channels:
            st, Q = ch.person_state_distribution(t)
            parts.append((ch.displaced_by(t), [states.setdefault(s, len(states)) for s in st], Q))
        p_t = self.displaced_by(t)
        safe = np.where(p_t > 0, p_t, 1.0)
        out = np.zeros((len(p_t), len(states)))
        for p_ch, idx, Q in parts:
            out[:, idx] += (p_ch / safe)[:, None] * Q
        return list(states), out

    def lost_pay_share(self, t: int) -> np.ndarray:
        return sum(ch.lost_pay_share(t) for ch in self.channels)

    def unemployed(self, t: int) -> float:
        return sum(ch.unemployed(t) for ch in self.channels)

    def stock(self, t: int, key: str = "out", m0: float = 0.0, m1: float = 12.0, lags=None) -> float:
        return sum(ch.stock(t, key, m0, m1, lags) for ch in self.channels)


def rho_holding_survivor_pay(rate_run: float, uplift_base: float, cumulative_pay_displaced: float,
                             kappa: float) -> float:
    """Worker share rho at which closure (c) pays survivors the rate the saved runs used.

    Closure (c) pays survivors rho x kappa x S / B. Moving the quota to
    lower-paid young workers lowers S, so at a fixed rho the saved runs would
    overpay survivors. Scoring at this rho instead holds survivor pay at the
    main case's level; the result reports it.
    """
    if kappa <= 0 or cumulative_pay_displaced <= 0:
        raise ValueError("kappa and the pay displaced must be positive")
    return rate_run * uplift_base / (kappa * cumulative_pay_displaced)
