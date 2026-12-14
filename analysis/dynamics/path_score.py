"""Other adoption paths scored from the linear runs' saved arrays (literature review item 13).

The saved runs are states of the same rank masks in every path: only the
cohort probabilities, the survivor uplift and the dividend factor change with
the path. The exposure rule is proportional to the cumulative rate (no cap
binds at 7%: the largest probability is 0.13), so a path's cohorts are the
linear path's first cohort scaled by each year's share. Survivor pay stays
what the runs paid, so rho floats (``rho_held``); gates G2 (coverage) and G6
(dividend factor inside the run factors) are enforced by ``summarise_year``.

Paths, all reaching 7% displaced by 2036-37:
- ``delayed``: logistic, midpoint 5 years, slope 0.75 [choice: slow start,
  midpoint at the middle of the ten years];
- ``front_loaded``: the repo's logistic sensitivity, midpoint 3, slope 0.75.

Aggregates only, to ``dynamics_results/run_path/paths/``.

    python analysis/dynamics/path_score.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import long_run_score as lr  # noqa: E402
import robustness_score as rs  # noqa: E402
import run_path as rp  # noqa: E402

from uk_ai_study.dynamics import engine as de  # noqa: E402
from uk_ai_study.dynamics import paths as dp  # noqa: E402

OUT = rp.SUMMARY_ROOT / "paths"
PATHS = {"delayed": dp.logistic_path(midpoint=5.0), "front_loaded": dp.logistic_path()}


def path_cohorts(linear_cohorts: np.ndarray, path: dp.ScenarioPath) -> np.ndarray:
    """Cohorts of ``path`` from the linear path's, for an inclusion rule proportional to the rate."""
    unit = linear_cohorts[0] / dp.linear_path().displacement[0]
    if not np.allclose(linear_cohorts, linear_cohorts[0][None, :], rtol=0, atol=1e-12):
        raise ValueError("the linear cohorts are not equal, so the rule is not proportional")
    out = np.array([unit * a for a in path.displacement])
    if out.sum(axis=0).max() > 1:
        raise ValueError("a probability passes one")
    return out


def factory(cohorts: np.ndarray):
    def build(people, _cohorts, rank, K, dyn, **kw):
        return de.CohortEngine(people, cohorts, rank, K, dyn, **kw)
    return build


def score(d: Path, kappa: float, rho: float, path: dp.ScenarioPath, **extra) -> dict:
    coh = path_cohorts(np.load(d / "engine.npz")["cohorts"], path)
    kw = {**lr.settings(kappa, rho, lr.ROWS["main"]), "engine": factory(coh), "path": path, **extra}
    ran = json.loads((d / "plan.json").read_text())["account"]["survivor_uplift_rate"]
    # the uplift rate is proportional to rho: find rho at which it equals the runs'
    r1 = _rate(d, kappa, coh, path, kw.get("saving_base", "displaced"))
    r_held = ran / r1  # r1 is the rate at rho = 1
    if not 0 <= r_held <= 1:
        return {"rho_held": r_held, "infeasible": True}
    r = rp.summarise_year(d, **{**kw, "rho": r_held})
    return {"rho_held": r_held, "cumulative": path.cumulative[int(json.loads((d / "plan.json").read_text())["args"]["t"])],
            **{k: r[k] for k in ("cost_bn", f"cost_bn_{lr.BASE}_prices", "pov_bhc_pp", "pov_ahc_pp", "stocks",
                                 "coverage") if k in r},
            "dividend_factor": r["dividend_factor"], "alpha": r["alpha"]}


def _rate(d: Path, kappa: float, coh, path, saving_base, params=None) -> float:
    z = dict(np.load(d / "engine.npz"))
    a = json.loads((d / "plan.json").read_text())["args"]
    kw = lr.settings(kappa, 1.0, lr.ROWS["main"])
    people = de.People(z["hh_index"], z["weight"], z["eligible"].astype(bool), z["age"], int(z["hh_index"].max()) + 1)
    eng = de.CohortEngine(people, coh, z["rank"], int(a["K"]), rp.dynamics(kw["dyn"]),
                          masks=rp.MASKS[a["masks"]](int(a["K"])))
    acc = eng.account(int(a["t"]), path, closure="c", params=kw["params"] if params is None else params, rho=1.0,
                      saving_base=saving_base,
                      earnings=z["earnings"], employer_ni=z["employer_ni"], employer_pension=z["employer_pension"],
                      complementarity=z["complementarity"], baseline_dividends=float((z["weight"] * z["dividends"]).sum()))
    return acc["survivor_uplift_rate"]


def main() -> None:  # pragma: no cover - needs the saved arrays
    res: dict = {}
    for name, path in PATHS.items():
        for end, (kappa, rho) in lr.ENDS.items():
            for y in map(str, rs.YEARS):
                d = lr.arrays(kappa, rho) / y
                row = {"main": score(d, kappa, rho, path),
                       "output_neutral": score(d, kappa, rho, path, saving_base="net")}
                if end == "k1":  # survivor pay nearer rho 0.15 on this path: the rk0.045 arrays
                    lo = lr.arrays(*lr.ENDS["k0.3"]) / y
                    row["main_low_rho"] = score(lo, 1.0, 0.045, path)
                    row["output_neutral_low_rho"] = score(lo, 1.0, 0.045, path, saving_base="net")
                res.setdefault(name, {}).setdefault(end, {})[y] = row
                print(name, end, y, {k: (round(v.get(f"cost_bn_{lr.BASE}_prices", float("nan")), 3),
                                         round(v["rho_held"], 3)) for k, v in row.items()}, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(
        {"paths": {n: {"annual": p.displacement[:3], "cumulative": p.cumulative[:3]} for n, p in PATHS.items()},
         "rows": res}, indent=2, default=float) + "\n")


if __name__ == "__main__":
    main()
