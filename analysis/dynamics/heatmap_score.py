"""Robustness grids over the settings that are author choices, scored from saved arrays only.

Design reviewed by Fable 5.2 (14 December 2026). Main year 2029-30. Survivor
pay is fixed in each array set, so wherever kappa or the saving base change,
rho floats to hold it and is reported; cells needing rho > 1 are infeasible.

(a) ``theta_kappa``: saving base s4 + theta (S^a - s4) x kappa, both array sets.
(b) ``household_dividend_share``: payout x UK-household share (only the product matters).
(c) ``j_inactive``: immediate re-employment j x share leaving the labour force (kappa 0.3).
(d) ``shock``: 5%, 7% and 10% by 2036-37, 2027-29, both ends (gate G2 enforced here).
(e) ``takeup``: q' from 0 to 1, both ends.
(h) ``hazard_scale`` and ``price_pass_through``: cheap extra lines.

Aggregates only, to ``dynamics_results/run_path/heatmaps/results.json`` (written after each grid).

    python analysis/dynamics/heatmap_score.py
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import long_run_score as lr  # noqa: E402
import path_score as ps  # noqa: E402
import run_path as rp  # noqa: E402

from uk_ai_study.dynamics import paths as dp  # noqa: E402

OUT = rp.SUMMARY_ROOT / "heatmaps"
Y = "2029"
COST = f"cost_bn_{lr.BASE}_prices"
SETS = {"rk0.045": (0.3, 0.15), "rk0.15": (1.0, 0.15)}  # array set -> the (kappa, rho) it was run at
THETA = (0.0, 0.25, 0.5, 0.75, 1.0)
KAPPA = (0.15, 0.3, 0.5, 0.7, 1.0)
PRODUCT = (0.036, 0.0625, 0.125, 0.2, 0.3, 0.41)  # payout x UK share, 0.36 x 0.1 to 0.82 x 0.5; main 0.125
J = (0.145, 0.18, 0.244, 0.279, 0.306)
INACTIVE = ("0", "0.125", "default", "0.33", "x02")  # default is 0.253, x02 is 0.412
SHOCK = (0.05, 0.07, 0.10)
QPRIME = (0.0, 0.25, 0.42, 0.75, 1.0)
HAZARD = (0.75, 1.0, 1.25)
PI = (0.0, 0.3, 0.75)


def cell(d: Path, kappa: float, rho: float, *, row=lr.ROWS["main"], path=None, saving_base="displaced",
         params=None, dyn=None, takeup="main") -> dict:
    """One scored cell; rho is floated to the runs' survivor pay when the account changes."""
    kw = lr.settings(kappa, rho, row)
    if params is not None:
        kw["params"] = params(kw["params"])
    if dyn is not None:
        kw["dyn"] = {**kw["dyn"], **dyn}
    if takeup != "main":
        kw["takeup"] = takeup
    path = path or dp.linear_path()
    coh = ps.path_cohorts(__import__("numpy").load(d / "engine.npz")["cohorts"], path)
    ran = json.loads((d / "plan.json").read_text())["account"]["survivor_uplift_rate"]
    r1 = ps._rate(d, kw["params"].kappa, coh, path, saving_base, kw["params"])
    r_held = ran / r1 if r1 > 0 else float("inf")
    if not 0 <= r_held <= 1:
        return {"rho": r_held, "infeasible": True}
    r = rp.summarise_year(d, **{**kw, "rho": r_held}, engine=ps.factory(coh), path=path, saving_base=saving_base)
    if r["coverage"]["gap_share"] >= 0.01:  # gate G2
        raise RuntimeError(f"coverage gap {r['coverage']['gap_share']:.4f} in {d}")
    return {"rho": r_held, "cost_bn": r[COST], "pov_bhc_pp": r["pov_bhc_pp"], "pov_ahc_pp": r["pov_ahc_pp"],
            "dividend_factor": r["dividend_factor"], "gap": r["coverage"]["gap_share"], "stocks": r.get("stocks")}


def main() -> None:  # pragma: no cover - needs the saved arrays
    res: dict = {"year": Y}
    out = OUT / "results.json"
    OUT.mkdir(parents=True, exist_ok=True)

    def save(name):
        out.write_text(json.dumps(res, indent=2, default=float) + "\n")
        print("done", name, flush=True)

    arr = {s: lr.arrays(*k) / Y for s, k in SETS.items()}
    res["theta_kappa"] = {s: {f"{th:g}": {f"{k:g}": cell(arr[s], k, 0.15, saving_base=th) for k in KAPPA}
                              for th in THETA} for s in SETS}
    save("theta_kappa")
    res["household_dividend_share"] = {
        s: {f"{p:g}": cell(arr[s], SETS[s][0], 0.15, params=lambda c, p=p: replace(c, payout=0.5, uk_share=p / 0.5))
            for p in PRODUCT} for s in SETS}
    save("household_dividend_share")
    res["j_inactive"] = {f"{j:g}": {i: cell(arr["rk0.045"], 0.3, 0.15, row=(j, i, None, None)) for i in INACTIVE}
                         for j in J}
    save("j_inactive")
    res["shock"] = {s: {f"{x:g}": {y: cell(lr.arrays(*SETS[s]) / y, SETS[s][0], 0.15,
                                           path=dp.linear_path(annual=x / len(dp.HORIZON)))
                                   for y in ("2027", "2028", "2029")} for x in SHOCK} for s in SETS}
    save("shock")
    res["takeup"] = {s: {f"{q:g}": cell(arr[s], SETS[s][0], 0.15,
                                        takeup=None if q == 0.75 else {"takeup": "f", "setting": "grid", "q": q,
                                                                     "elasticity": 0.0}) for q in QPRIME} for s in SETS}
    save("takeup")
    res["hazard_scale"] = {s: {f"{h:g}": cell(arr[s], SETS[s][0], 0.15, dyn={} if h == 1 else {"hazard_scale": h})
                               for h in HAZARD} for s in SETS}
    save("hazard_scale")
    res["price_pass_through"] = {s: {f"{p:g}": cell(arr[s], SETS[s][0], 0.15, params=lambda c, p=p: replace(c, pi=p))
                                     for p in PI} for s in SETS}
    save("price_pass_through")


if __name__ == "__main__":
    main()
