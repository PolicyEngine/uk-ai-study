"""Gate UW: displaced workers' pay-loss profile against Upward and Wright (2019).

Not circular, unlike G3: item C's hazards are fitted to UNEM01 stocks of all
unemployed people, while the target is the earnings path of displaced BHPS
workers (Upward and Wright 2019, accepted manuscript, Tables 4 and 7,
col. 1: monthly pay including zeros, as a share of the treated's pay at r = 0).
The one exception is year 1 when the immediate re-employment share j has been
calibrated to it (``spells.immediate_share_for_loss``); then that window is
circular and only years 1-10 test the model.

Windows: Upward and Wright's relative time r groups first interviews 0-12
months after displacement (r = 1), then 1-3, 3-5, 5-7 and 7-10 years. Interview
dates are spread through each window, so the model's counterpart is the mean
lost-pay share over the window (``spells.lost_pay_share``), not a point value.
``engine_profile`` recomputes the same windows from ``HazardDynamics`` year
states (the engine's binned version) as a plumbing check.

Pass criterion (docs/dynamics/GATES.md, gate UW): the model's loss lies inside
the 95% confidence interval (estimate +/- 1.96 s.e.) of the matched (PSM,
Table 7) estimate in every window. The fixed-effects (Table 4) and
stayer-control (Table D.2 col. 6) intervals are reported beside it, not gated.
Reported beside it, not gated: the same comparison with UW restated relative
to pay (the Table 4 note's total-income denominator, PAY_OVER_TOTAL_INCOME_R0)
and Upward and Wright's states (GEP WP 2015/10 p.13; accepted manuscript
p.16): more than 40% unemployed three months after displacement, under 15% at
twelve months, more than 60% re-employed in the first year (mean over months
0-12). Footnote 24 says the 3- and 12-month figures come from interviews
within that many months, so window means are given beside point values.

Pure numpy; reads only item C.
"""
from __future__ import annotations

import numpy as np

from uk_ai_study.dynamics import spells

Z95 = 1.959964
#: treated's real monthly pay / total income at r = 0: matched (Table 6) and
#: unmatched (Table 3). The Table 4 note scales every column by total income,
#: the text (p.21) col. 1 by pay; the text's "1% increase in total income" for
#: benefit coefficient 0.011 fits the note. Sensitivity only: dividing the
#: estimates by this ratio restates them relative to pay.
PAY_OVER_TOTAL_INCOME_R0 = {"psm_table7": 1525.66 / 1626.55, "psm_stayer_control_tableD2": 1525.66 / 1626.55,
                            "fe_table4": 1481.23 / 1562.71}
WINDOWS = tuple((lo, hi) for lo, hi, _, _ in spells.UPWARD_WRIGHT_PAY_INCL_ZEROS["psm_table7"])
PRIMARY = "psm_table7"
STATE_CHECKS = {"unemployed_3m_above": 0.40, "unemployed_12m_below": 0.15, "reemployed_year1_mean_above": 0.60}


def profile(age_band="all", *, penalty: float = spells.DEFAULT_PENALTY, profile: str = "flat", **kw) -> list:
    """Model lost-pay share averaged over each Upward-Wright window (years)."""
    return [spells.lost_pay_share(age_band, 12 * lo, 12 * hi, penalty=penalty, profile=profile, **kw)
            for lo, hi in WINDOWS]


def engine_profile(dynamics, band: str = "all") -> list:
    """Same windows from an engine Dynamics' year states (lag years 0..9)."""
    by_lag = [sum(p * st.lost_pay_share for st, p in dynamics.year_states(band, lag).items()) for lag in range(10)]
    return [float(np.mean(by_lag[lo:hi])) for lo, hi in WINDOWS]


def states(age_band="all", **kw) -> dict:
    """UW's state shares two ways: at the point (3.0 and 12.0 months) and as
    window means (interviews within 0-3 and 9-12 months, UW footnote 24)."""
    p3 = spells.state_probabilities(age_band, 3.0, **kw)
    p12 = spells.state_probabilities(age_band, 12.0, **kw)
    m03 = spells.expected_months(age_band, 0.0, 3.0, **kw)["out"] / 3
    m912 = spells.expected_months(age_band, 9.0, 12.0, **kw)["out"] / 3
    re1 = spells.expected_months(age_band, 0.0, 12.0, **kw)["reemployed"] / 12
    got = {"unemployed_3m": p3["out"], "unemployed_12m": p12["out"], "unemployed_mean_0_3m": m03,
           "unemployed_mean_9_12m": m912, "reemployed_year1_mean": re1}
    above, below = STATE_CHECKS["unemployed_3m_above"], STATE_CHECKS["unemployed_12m_below"]
    ok = {"unemployed_3m_above": got["unemployed_3m"] > above,
          "unemployed_mean_0_3m_above": m03 > above,
          "unemployed_12m_below": got["unemployed_12m"] < below,
          "unemployed_mean_9_12m_below": m912 < below,
          "reemployed_year1_mean_above": got["reemployed_year1_mean"] > STATE_CHECKS["reemployed_year1_mean_above"]}
    return {**got, "pass": ok}


def score(model: list, *, pay_denominator: bool = False) -> dict:
    """Window-by-window comparison of a model profile with every UW column.

    ``pay_denominator``: restate UW's estimates and s.e. relative to pay
    (divide by PAY_OVER_TOTAL_INCOME_R0), the Table 4 note's reading.
    """
    out = {}
    for name, rows in spells.UPWARD_WRIGHT_PAY_INCL_ZEROS.items():
        win = []
        r = PAY_OVER_TOTAL_INCOME_R0[name] if pay_denominator else 1.0
        for (lo, hi, est, se), m in zip(rows, model):
            target, se = -est / r, se / r
            win.append({"window_years": [lo, hi], "model": m, "uw": target, "se": se,
                        "diff": m - target, "z": (m - target) / se, "in_ci95": abs(m - target) <= Z95 * se})
        out[name] = {"windows": win, "all_in_ci95": all(w["in_ci95"] for w in win)}
    return out


def evaluate(age_band="all", *, calibrated_year1: bool = False, **kw) -> dict:
    """Gate UW for one configuration of item C (``kw`` to ``state_probabilities``)."""
    model = profile(age_band, **kw)
    sc = score(model)
    alt = score(model, pay_denominator=True)
    res = {"settings": {"age_band": age_band, **{k: v for k, v in kw.items()}}, "profile": model, "scores": sc,
           "scores_total_income_denominator": alt,
           "states": states(age_band, **{k: v for k, v in kw.items() if k not in ("penalty", "profile")}),
           "pass": sc[PRIMARY]["all_in_ci95"],
           "pass_total_income_denominator": alt[PRIMARY]["all_in_ci95"]}
    if calibrated_year1:
        res["note"] = "j calibrated to the PSM year-1 loss: the 0-1 year window is circular"
        res["pass_years_1_10"] = all(w["in_ci95"] for w in sc[PRIMARY]["windows"][1:])
    return res
