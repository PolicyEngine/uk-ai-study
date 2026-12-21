"""Robustness rows asked for by the literature review of 12 December 2026, from saved arrays only.

docs/dynamics/literature/review_2026-12-12.md. For 2027-28 to 2029-30 at both
ends of the AI-cost range (main settings of LONG_RUN.md):

1. ``output_neutral``: firms are credited only with the labour cost lost in
   the year (``saving_base="net"``), not with re-filled jobs. Survivor pay is
   held at the main case's rate, so rho floats (reported).
2. ``ct_haircut``: corporation tax lowered by 18% for profit shifting
   (Torslov, Wier and Zucman, Table 3: shifting cost 18% of UK corporation tax
   collected in 2015). A memo on the main row; dividends are left unchanged.
3. ``distribution``: poverty by household type, relative poverty, income
   change by decile (``distribution.py``), for the main and output-neutral rows.
4. ``youth_22_24``: item I at s = 0.25 with the age band 22-24 only.
5. ``displaced_by_age``: shares of the displaced to date by age band, main
   case and item I at s = 0.25.

Writes aggregates only to ``dynamics_results/run_path/robustness/``.

    python analysis/dynamics/robustness_score.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import distribution as ds  # noqa: E402
import long_run_score as lr  # noqa: E402
import run_path as rp  # noqa: E402
import youth_score as ys  # noqa: E402

from uk_ai_study.dynamics import engine as de  # noqa: E402
from uk_ai_study.dynamics import paths as dp  # noqa: E402
from uk_ai_study.dynamics import youth as yh  # noqa: E402

OUT = rp.SUMMARY_ROOT / "robustness"
YEARS = (2027, 2028, 2029)
#: profit shifting cost the UK 18% of the corporation tax it collected in 2015 [Torslov, Wier and
#: Zucman, April 2022 working-paper version, Table 3]; as a haircut on the model's tax before
#: shifting that is 0.18 / 1.18
CT_SHIFTED = 0.18 / 1.18
AGE_BANDS = ((16, 25, "16-24"), (25, 50, "25-49"), (50, 200, "50+"))


def held_rho(d: Path, kappa: float, rho: float, penalty: float | None = None) -> float:
    """rho at which the output-neutral base pays survivors the runs' uplift rate."""
    z = dict(np.load(d / "engine.npz"))
    a = json.loads((d / "plan.json").read_text())["args"]
    kw = lr.settings(kappa, rho, lr.ROWS["main"], penalty)
    people = de.People(z["hh_index"], z["weight"], z["eligible"].astype(bool), z["age"], int(z["hh_index"].max()) + 1)
    eng = de.CohortEngine(people, z["cohorts"], z["rank"], int(a["K"]), rp.dynamics(kw["dyn"]),
                          masks=rp.MASKS[a["masks"]](int(a["K"])))
    acc = eng.account(int(a["t"]), dp.PATHS[a["path"]](), closure="c", params=kw["params"], rho=rho,
                      earnings=z["earnings"], employer_ni=z["employer_ni"], employer_pension=z["employer_pension"],
                      complementarity=z["complementarity"], baseline_dividends=float((z["weight"] * z["dividends"]).sum()))
    return rho * acc["cumulative_pay_displaced"] / acc["lost_pay_saved_round4"]


def by_age(d: Path, share: float = 0.0) -> dict:
    z = dict(np.load(d / "engine.npz"))
    t = int(json.loads((d / "plan.json").read_text())["args"]["t"])
    w, el, age = z["weight"], z["eligible"].astype(bool), z["age"]
    coh = z["cohorts"]
    if share:
        coh = yh.reallocate(coh, w, el, yh.is_young(age) & el, share).total
    p = coh[: t + 1].sum(axis=0) * w * el
    return {lab: float(p[(age >= lo) & (age < hi)].sum() / p.sum()) for lo, hi, lab in AGE_BANDS}


def main() -> None:  # pragma: no cover - needs the saved arrays
    saved = json.loads((lr.OUT / "results.json").read_text())
    res: dict = {}
    for end, (kappa, rho) in lr.ENDS.items():
        for y in map(str, YEARS):
            d = lr.arrays(kappa, rho) / y
            kw = lr.settings(kappa, rho, lr.ROWS["main"])
            main_row = saved[f"{end}_main"][y]
            f = main_row["real_terms_factor"]
            r_hold = held_rho(d, kappa, rho)
            on = rp.summarise_year(d, **{**kw, "rho": r_hold}, saving_base="net")
            ct = main_row[f"account_bn_{lr.BASE}_prices"]["corporation_tax"]
            res.setdefault(end, {})[y] = {
                "main": {"cost_bn": main_row[f"cost_bn_{lr.BASE}_prices"], "pov_bhc_pp": main_row["pov_bhc_pp"],
                         "pov_ahc_pp": main_row["pov_ahc_pp"]},
                "output_neutral": {"cost_bn": on[f"cost_bn_{lr.BASE}_prices"], "pov_bhc_pp": on["pov_bhc_pp"],
                                   "pov_ahc_pp": on["pov_ahc_pp"], "rho_holding_survivor_pay": r_hold,
                                   "labour_cost_credited_bn": on[f"account_bn_{lr.BASE}_prices"]["labour_cost_saved"],
                                   "labour_cost_credited_main_bn":
                                       main_row[f"account_bn_{lr.BASE}_prices"]["labour_cost_saved"],
                                   "corporation_tax_bn": on[f"account_bn_{lr.BASE}_prices"]["corporation_tax"]},
                "ct_haircut": {"cost_bn": main_row[f"cost_bn_{lr.BASE}_prices"] + CT_SHIFTED * ct,
                               "corporation_tax_bn": ct * (1 - CT_SHIFTED)},
                "distribution_main": ds.distribution(d, f, **kw),
                "distribution_output_neutral": ds.distribution(d, f, **{**kw, "rho": r_hold}, saving_base="net"),
                "youth_22_24": None,
                "displaced_by_age": {"main": by_age(d), "youth_s0.25": by_age(d, 0.25)},
            }
            if end == "k1":  # output-neutral at the rho the rk0.045 arrays pay: close to rho 0.15
                d_lo = lr.arrays(*lr.ENDS["k0.3"]) / y
                r_lo = held_rho(d_lo, 1.0, 0.045)
                lo = rp.summarise_year(d_lo, **{**lr.settings(1.0, r_lo, lr.ROWS["main"])}, saving_base="net")
                res[end][y]["output_neutral_low_rho"] = {"cost_bn": lo[f"cost_bn_{lr.BASE}_prices"],
                                                         "pov_bhc_pp": lo["pov_bhc_pp"], "pov_ahc_pp": lo["pov_ahc_pp"],
                                                         "rho": r_lo}
            yr = ys.score(d, kappa, rho, (0.25, False, False), ages=(22, 25))
            res[end][y]["youth_22_24"] = {"cost_bn": yr[f"cost_bn_{lr.BASE}_prices"], "pov_bhc_pp": yr["pov_bhc_pp"],
                                          "pov_ahc_pp": yr["pov_ahc_pp"],
                                          "rho_holding_survivor_pay": yr["rho_holding_survivor_pay"],
                                          "coverage_gap": yr["coverage"]["gap_share"]}
            e = res[end][y]
            print(end, y, "main", round(e["main"]["cost_bn"], 2), "neutral", round(e["output_neutral"]["cost_bn"], 2),
                  "rho", round(r_hold, 3), "haircut", round(e["ct_haircut"]["cost_bn"], 2),
                  "youth22-24", round(e["youth_22_24"]["cost_bn"], 2), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=2, default=float) + "\n")


if __name__ == "__main__":
    main()
