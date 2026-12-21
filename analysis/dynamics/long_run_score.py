"""Score the long runs: every row of docs/dynamics/LONG_RUN.md for each finished year.

Reads saved arrays only. Writes aggregates to
``dynamics_results/run_path/long_run/`` (``results.json`` and ``table.md``):
no household records, because the microdata are licensed and the repository is
public. Years whose runs are not finished are skipped, so it can run after
each year.

    python analysis/dynamics/long_run_score.py
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import run_path as rp  # noqa: E402
import year_diagnostics as yd  # noqa: E402

from uk_ai_study.dynamics import closure as ec  # noqa: E402
from uk_ai_study.dynamics import takeup as tk  # noqa: E402

OUT = rp.SUMMARY_ROOT / "long_run"
YEARS = (2027, 2028, 2029, 2030, 2031, 2036)
BASE = 2027
#: the two ends of the range: (kappa, rho)
ENDS = {"k0.3": (0.3, 0.15), "k1": (1.0, 0.15)}
#: row: (immediate share j, inactive share, take-up settings, UK-household share or None)
DWP = {"takeup": "f", "setting": "dwp_caseload_fye2025", "q": tk.SETTINGS["dwp_caseload_fye2025"],
       "elasticity": 0.0}
ROWS = {
    "main": (0.244, "default", None, None),
    "j_high": (0.306, "default", None, None),
    "j_low": (0.145, "default", None, None),
    "inactive_0": (0.180, "0", None, None),
    "inactive_x02": (0.279, "x02", None, None),
    "takeup_dwp": (0.244, "default", DWP, None),
    "uk_share_0.5": (0.244, "default", None, 0.5),
}


def arrays(kappa: float, rho: float, penalty: float | None = None) -> Path:
    pen = "" if penalty is None else f"_pen{penalty:g}"
    return rp.ARRAY_ROOT / f"linear_exposure_pairK4_risk_{rp.uplift_family('c', kappa, rho)}{pen}"


def settings(kappa: float, rho: float, row: tuple, penalty: float | None = None) -> dict:
    """Keyword arguments for ``run_path.summarise_year``."""
    j, inactive, takeup, uk = row
    params = replace(ec.C_PARAMS, kappa=kappa, **({} if uk is None else {"uk_share": uk}))
    dyn = {"dynamics": "hazard", "inactive_share": inactive, "age_bands": "all", "jsa": "unemployed",
           "immediate_share": j, **({} if penalty is None else {"penalty": penalty})}
    return {"closure": "c", "dyn": dyn, "takeup": takeup, "params": params, "rho": rho, "real_terms": BASE}


def finished(d: Path) -> bool:
    return (d / "DONE").exists()


def table(res: dict) -> str:
    lines = ["| Year | AI costs | Net cost, £bn (s.e.) | Job loss | Survivor pay | Dividends | Corporation tax "
             "| BHC, pt (s.e.) | AHC, pt (s.e.) | AHC without the largest household | Unemployed, 000s | Inactive, 000s |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for y in YEARS:
        for end, label in (("k0.3", "70% of wages saved"), ("k1", "nothing")):
            r = res.get(f"{end}_main", {}).get(str(y))
            if not r:
                continue
            d, f = r["diagnostics"], r["real_terms_factor"]
            c, se, big = d["cost_components_bn"], d["bootstrap_se"], d["largest_households"]["ahc"][0]
            cells = [f"{y}-{(y + 1) % 100}" + (" (projection)" if r["projection"] or y > 2031 else ""), label,
                     f"{r[f'cost_bn_{BASE}_prices']:.2f} ({se['cost_bn'] * f:.2f})",
                     *(f"{c[k] * f:.2f}" for k in ("displacement", "survivor_uplift", "dividends", "corporation_tax")),
                     f"{r['pov_bhc_pp']:+.2f} ({se['pov_bhc_pp']:.2f})", f"{r['pov_ahc_pp']:+.2f} ({se['pov_ahc_pp']:.2f})",
                     f"{big['rate_without_pp']:+.2f}", *(f"{r['stocks'][k] / 1e3:.0f}" for k in ("unemployed", "inactive"))]
            lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> None:  # pragma: no cover - needs the saved arrays
    res: dict = {}
    cases = {(f"{e}_{r}", r == "main"): (*kr, row) for e, kr in ENDS.items() for r, row in ROWS.items()}
    cases[("k1_rho0.045", False)] = (1.0, 0.045, ROWS["main"])
    for (name, diag), (kappa, rho, row) in cases.items():
        for y in YEARS:
            d = arrays(kappa, rho) / str(y)
            if not finished(d):
                continue
            kw = settings(kappa, rho, row)
            r = rp.summarise_year(d, **kw)
            if r["coverage"]["gap_share"] >= 0.01:  # gate G2
                raise RuntimeError(f"{name} {y}: coverage gap {r['coverage']['gap_share']:.4f}")
            if diag:
                r["diagnostics"] = yd.public(yd.year_diagnostics(d, **kw))
            res.setdefault(name, {})[str(y)] = r
            print(name, y, round(r[f"cost_bn_{BASE}_prices"], 3), round(r["pov_bhc_pp"], 3), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=2, default=float) + "\n")
    (OUT / "table.md").write_text(
        "# Long runs: main case\n\nWritten by `analysis/dynamics/long_run_score.py`. 2027-28 prices; a minus sign is a gain "
        "to the government. Poverty levels are not validated (docs/dynamics/LONG_RUN.md).\n\n" + table(res))


if __name__ == "__main__":
    main()
