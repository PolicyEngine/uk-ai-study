"""Multi-year benefit take-up for displaced cohorts (dynamics item F).

Pure functions on numpy arrays; no Microcosm calls. Sources, defaults and
sanity checks are in docs/dynamics/takeup.md.

Round-4 take-up (statesim): a displaced benefit unit whose survey flag
``would_claim_uc`` is True keeps claiming; one whose flag is False claims with
probability q' = (r - r0) / (1 - r0), where r = 0.765 is the measured share of
entitled benefit units with an existing unemployed adult that carry the flag
and r0 = 0.517 the share of entitled displaced units carrying it under the
survey flags (docs/referee/phase2-calibration.md). statesim rounds q' to 0.75
(``statesim.engine.TAKEUP_Q``).

This module extends that to many years:

* the claim decision is nested and persistent once made: a unit that claims
  keeps claiming while entitled (``carry_forward``); at defaults the claim
  mode is one persistent draw per unit across years, not a fresh mix each year;
* new-style JSA is paid for at most 182 days (26 weeks) per spell, counted on
  the spell clock, not the calendar year (``jsa_months``);
* an entitlement gradient (larger awards are claimed more often) is a
  sensitivity only, off by default.

The flag itself is not behaviour: the data build seeds ``would_claim_uc`` at
0.55 for every benefit unit and then anchors it on reported receipt (see
docs/dynamics/takeup.md). A logistic fitted on baseline flags would recover
that seed, so none is fitted here. r = 0.765 is usable because for existing
unemployed units the flag is anchored on reported receipt (survey information);
for the newly displaced it sits near the seed (r0 = 0.517).
"""
from __future__ import annotations

import numpy as np

from statesim.engine import TAKEUP_Q

#: measured take-up among entitled existing unemployed benefit units on the
#: certified build uk-frs-calibration-attempt-20261211T015746Z-e735f9c8
#: (results/takeup/takeup_runs.json, existing_unemployed.flag_true_share_entitled;
#: 0.881 on the old build used in round 4)
R_EXISTING_UNEMPLOYED = 0.7653013090635556
#: survey-flag take-up among entitled displaced benefit units on the same build
#: (takeup_runs.json diagnostics.obr.flag_true_share_entitled_after = 0.5169;
#: 0.530 on the old build); rounded as in docs/referee/phase2-calibration.md
R0_DISPLACED_FLAGS = 0.517
#: DWP caseload take-up of UC (or equivalent), FYE 2025, Table UC1 (lower sensitivity)
R_DWP_CASELOAD_FYE2025 = 0.72
#: DWP expenditure take-up of UC (or equivalent), FYE 2025, Table UC2 (external check)
R_DWP_EXPENDITURE_FYE2025 = 0.87
#: elasticity of the take-up rate with respect to benefits, Anderson and Meyer
#: (NBER WP 4787, 1994, abstract: "about 0.46 to 0.78"); US UI, analogy only.
#: In this module the exponent is applied to q' of unflagged units, not to the
#: overall rate r: at E_ref the implied elasticity of r is
#: eps * q' * (1 - r0) / r, about 0.40 * eps (0.18 to 0.31), below the cited range.
ANDERSON_MEYER_ELASTICITY = (0.46, 0.78)

#: new-style JSA, 2026-27 weekly rates (gov.uk benefit and pension rates 2026 to
#: 2027). Defaults only: for later years pass the model's gov.dwp.JSA.contrib
#: values for the simulation year to jsa_weekly_rate, as round 4 does.
JSA_RATE_25_PLUS = 95.55
JSA_RATE_UNDER_25 = 75.65
#: maximum new-style JSA duration per spell: 182 days = 26 weeks = 6 months
JSA_MAX_WEEKS = 26
JSA_MAX_MONTHS = 6.0


def q_from_rates(r: float, r0: float = R0_DISPLACED_FLAGS) -> float:
    """Mixing weight q' that lifts survey-flag take-up r0 to target take-up r."""
    if not 0.0 <= r0 < 1.0:
        raise ValueError("r0 must lie in [0, 1)")
    return float(np.clip((r - r0) / (1.0 - r0), 0.0, 1.0))


def takeup_rate(q: float, r0: float = R0_DISPLACED_FLAGS) -> float:
    """Overall take-up among entitled displaced units implied by q' (inverse of q_from_rates)."""
    return float(r0 + q * (1.0 - r0))


#: named take-up settings (q'): round-4 default, DWP lower sensitivity, bounds
SETTINGS = {
    "round4": TAKEUP_Q,
    "dwp_caseload_fye2025": q_from_rates(R_DWP_CASELOAD_FYE2025),
    "flags_only": 0.0,
    "full": 1.0,
}


def claim_probability(entitlement, months_out, base_flag, *, q: float = TAKEUP_Q,
                      elasticity: float = 0.0, ref_entitlement: float | None = None,
                      prior=None) -> np.ndarray:
    """Probability that each displaced benefit unit claims UC this year.

    Parameters
    ----------
    entitlement : array of the benefit unit's UC entitlement this year if it
        claimed (annual pounds; only its sign matters unless ``elasticity`` > 0).
    months_out : array of cumulative months out of work since displacement
        (spell clock, >= 0). Under round-4 take-up the claim does not depend on
        it: a unit re-employed at once still claims with q' (statesim scores
        every spell length under the same mode mix). It must be finite and
        non-negative (only that is checked).
    base_flag : bool array, the baseline ``would_claim_uc`` flag.
    q : mixing weight for unflagged units (default round-4 0.75; see SETTINGS).
    elasticity : take-up elasticity with respect to entitlement for unflagged
        units (sensitivity only; default 0). q is scaled by
        (entitlement / ref_entitlement) ** elasticity and capped at 1, so q is
        unchanged at the reference entitlement.
    ref_entitlement : reference entitlement (annual pounds) for the gradient:
        the weighted mean entitlement of unflagged entitled displaced units,
        recomputed each year (a fixed nominal value would drift q' upward as
        awards uprate, and ``carry_forward`` would ratchet the drift in).
        Required when elasticity > 0.
    prior : optional array of last year's claim probability for the same units.
        A claim persists while entitled, so the result is never below ``prior``
        where entitlement is positive (see ``carry_forward``).

    Returns
    -------
    Array in [0, 1]: 0 where not entitled, 1 where flagged and entitled, the
    (possibly graded) q' where unflagged and entitled.
    """
    e = np.asarray(entitlement, float)
    m = np.asarray(months_out, float)
    flag = np.asarray(base_flag, bool)
    if np.any(np.isnan(e)):
        raise ValueError("entitlement must not be NaN")
    if np.any(~np.isfinite(m)) or np.any(m < 0):
        raise ValueError("months_out must be finite and non-negative (months since displacement)")
    if not 0.0 <= q <= 1.0:
        raise ValueError("q must lie in [0, 1]")
    if elasticity < 0:
        raise ValueError("elasticity must be non-negative")
    entitled = e > 0
    if elasticity > 0:
        if ref_entitlement is None or ref_entitlement <= 0:
            raise ValueError("ref_entitlement > 0 is required when elasticity > 0")
        q_unit = np.minimum(1.0, q * (np.where(entitled, e, 0.0) / ref_entitlement) ** elasticity)
    else:
        q_unit = np.full(e.shape, q)
    p = np.where(entitled, np.where(flag, 1.0, q_unit), 0.0)
    p = np.broadcast_to(p, np.broadcast_shapes(e.shape, m.shape, flag.shape)).astype(float)
    if prior is not None:
        p = carry_forward(prior, p, e)
    return p


def carry_forward(prior, current, entitlement) -> np.ndarray:
    """Claim persistence: a unit that claimed keeps claiming while entitled.

    Where entitlement is positive the probability is max(prior, current): no
    one who claimed last year stops while still entitled, and an entitled
    non-claimant may still start (current). Where entitlement is zero there is
    no claim.
    """
    prior = np.asarray(prior, float)
    current = np.asarray(current, float)
    entitled = np.asarray(entitlement, float) > 0
    return np.where(entitled, np.maximum(prior, current), 0.0)


def mix_change(p, y_claim_change, y_flag_change):
    """Expected change in an outcome under claim probability p for an unflagged unit.

    With p = q' this equals ``statesim.engine.takeup_mix(q, base_flag, y_flag,
    base_claim, y_claim) - base_flag``.
    """
    p = np.asarray(p, float)
    return p * np.asarray(y_claim_change, float) + (1.0 - p) * np.asarray(y_flag_change, float)


def jsa_months(spell_start_month, months_out_this_year, max_months: float = JSA_MAX_MONTHS):
    """Months of new-style JSA paid this year for a spell.

    ``spell_start_month`` is the spell clock (months already out of work in
    earlier years) at the start of this year; ``months_out_this_year`` is time
    out of work this year. JSA covers the first ``max_months`` (182 days) of
    the spell, so a spell straddling a year end does not get six months twice.
    """
    start = np.asarray(spell_start_month, float)
    dur = np.asarray(months_out_this_year, float)
    if np.any(start < 0) or np.any(dur < 0) or np.any(dur > 12):
        raise ValueError("spell_start_month >= 0 and 0 <= months_out_this_year <= 12 required")
    return np.clip(np.minimum(start + dur, max_months) - start, 0.0, None)


def jsa_weekly_rate(age, rate_25_plus: float = JSA_RATE_25_PLUS,
                    rate_under_25: float = JSA_RATE_UNDER_25) -> np.ndarray:
    """New-style JSA weekly rate by age (pounds).

    Defaults are the 2026-27 rates; pass the model's ``gov.dwp.JSA.contrib``
    ``amount_over_25`` and ``amount_18_24`` for each simulation year so JSA
    uprates with UC.
    """
    return np.where(np.asarray(age, float) >= 25, rate_25_plus, rate_under_25)


#: round 4's JSA age cap (analysis/displaced_takeup_runs.py JSA_MAX_AGE)
JSA_MAX_AGE_ROUND4 = 66


def jsa_upper_age(fiscal_year_start: int, round4: bool = False) -> int:
    """State Pension age used as the JSA age cap (exclusive) in a fiscal year.

    Everyone born on or after 6 March 1961 has SPA 67 (Pensions Act 2014), so
    in 2027-28 most 66-year-olds are below SPA; 67 is used from 2027-28. SPA
    reaches 68 only from 2044, outside the 2027-28 to 2036-37 horizon.
    ``round4=True`` returns 66, for reproducing round 4.
    """
    if round4:
        return JSA_MAX_AGE_ROUND4
    if fiscal_year_start >= 2044:
        raise ValueError("SPA rises towards 68 from 2044; not covered")
    return 67 if fiscal_year_start >= 2027 else 66


def caseload_takeup(p, entitlement, weight) -> float:
    """Weighted share of entitled units that claim."""
    e, w = np.asarray(entitlement, float), np.asarray(weight, float)
    ent = e > 0
    if not np.any(ent):
        raise ValueError("no entitled units")
    return float((np.asarray(p, float) * w)[ent].sum() / w[ent].sum())


def expenditure_takeup(p, entitlement, weight) -> float:
    """Weighted share of entitled pounds that are claimed."""
    e, w = np.clip(np.asarray(entitlement, float), 0.0, None), np.asarray(weight, float)
    if not (e * w).sum() > 0:
        raise ValueError("no entitled pounds")
    return float((np.asarray(p, float) * e * w).sum() / (e * w).sum())
