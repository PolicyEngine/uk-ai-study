"""Round-4 central case rescored with exits to inactivity (item C, #32).

Round 4 (statesim) treats every exit from unemployment as a job: its year-one
spell weights on the run points 0/3/6/9/12 months come from UNEM01 exit
hazards. With part of those exits going to inactivity, the time to the first
job is longer. This script recomputes the spell weights from
``uk_ai_study.dynamics.spells.state_probabilities`` (P(re-employed) by month is
the distribution function of the time to the first job, since re-employment
is absorbing in that module), maps them to the run points with the same tent
weights, and rescores the saved round-4 state arrays through
``statesim.results.evaluate``. No new simulation is run.

Approximation: the saved runs pay new-style JSA for the first min(s, 6) months
of a spell of s months. People who move to inactivity would not get JSA, so
the ``with_jsa`` rows overstate benefits. The ``zero_jsa`` rows bound it from
the other side: the monthly benefit mix with no JSA months,
(s/12) * b_out + ((12 - s)/12) * b_re (Fable 5.2 review). The script stops if
a dividend factor falls outside the saved runs' [1.00, 1.15] range (gate G6).

    python analysis/dynamics/spells_round4_rerun.py

Writes ``dynamics_results/spells_round4/rerun.json``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from uk_ai_study.dynamics import spells  # noqa: E402

POINTS = (0, 3, 6, 9, 12)
OUT = ROOT / "dynamics_results" / "spells_round4"


def run_point_weights(inactive_share, age_band: str = "all", step: float = 0.01) -> dict:
    """Tent weights on 0/3/6/9/12 months of the year-one time without work."""
    t = np.arange(0.0, 12.0 + step / 2, step)
    F = np.asarray(spells.state_probabilities(age_band, t, inactive_share=inactive_share)["reemployed"])
    dens = np.diff(F)  # probability of first job in each small interval
    mid = (t[:-1] + t[1:]) / 2
    w = dict.fromkeys(POINTS, 0.0)
    for k, p0 in enumerate(POINTS[:-1]):
        p1 = POINTS[k + 1]
        sel = (mid >= p0) & (mid < p1)
        frac = (mid[sel] - p0) / (p1 - p0)
        w[p0] += float((dens[sel] * (1 - frac)).sum())
        w[p1] += float((dens[sel] * frac).sum())
    w[12] += float(1 - F[-1])  # still without work at 12 months
    return w


def main() -> None:  # pragma: no cover - needs the saved round-4 state arrays
    from statesim import engine
    from statesim import results as sr

    f100, f115 = sr.Setting("central_f100"), sr.Setting("central_f115")
    q = engine.TAKEUP_Q
    cases = {
        "round4_published_weights": {str(k): v for k, v in engine.SPELL_WEIGHTS.items()},
        "inactive_0_refit": run_point_weights(0.0),
        "inactive_default": run_point_weights(None),
        "inactive_raw_x02": run_point_weights(spells.x02_split()["inactive_share"]),
    }
    out = {"inactive_share_default": spells.derived_inactive_share(), "cases": {}}
    for name, w in cases.items():
        sw = {str(k): float(v) for k, v in w.items()}
        row = {"spell_weights": sw, "lost_pay_share": engine.lost_pay_share({int(k): v for k, v in sw.items()})}
        acc = sr.closed_account(f100, sr.rule_probabilities(f100, "exposure"), sw, f100.cfg["penalty"])
        lo, hi = f100.cfg["dividend_factor"], f115.cfg["dividend_factor"]
        if not lo <= acc["dividend_factor"] <= hi:
            raise SystemExit(f"{name}: dividend factor {acc['dividend_factor']:.4f} outside [{lo}, {hi}]")
        row["closed_account_bn"] = {k: acc[k] / 1e9 for k in ("profit", "corporation_tax", "uk_household_payout")}
        row["dividend_factor"] = acc["dividend_factor"]
        for label in ("with_jsa", "zero_jsa"):
            e = sr.evaluate(f100, f115, "exposure", sw, q) if label == "with_jsa" else _evaluate_zero_jsa(sr, engine, f100, f115, sw, q)
            row[label] = {k: e[k] for k in ("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "gini_change_pp")}
        out["cases"][name] = row
        print(name, round(row["lost_pay_share"], 4), row["with_jsa"], flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rerun.json").write_text(json.dumps(out, indent=2))
    print("wrote", OUT / "rerun.json")


def _evaluate_zero_jsa(sr, engine, f100, f115, sw, q):  # pragma: no cover
    """``statesim.results.evaluate`` with the monthly benefit mix paying no JSA months."""
    original = engine.benefit_mix
    engine.benefit_mix = zero_jsa_mix
    try:
        return sr.evaluate(f100, f115, "exposure", sw, q)
    finally:
        engine.benefit_mix = original


def zero_jsa_mix(s, b_out_jsa, b_out, b_re):
    """Monthly UC assessment for a spell of s months with no JSA months."""
    return (s / 12) * b_out + ((12 - s) / 12) * b_re


if __name__ == "__main__":
    main()
