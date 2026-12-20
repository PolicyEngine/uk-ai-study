"""Gate UW (docs/dynamics/GATES.md): item C's displaced-worker pay-loss profile
against Upward and Wright (2019) Tables 7 and 4, and the immediate
re-employment share j.

For each inactive share (0, C's derived default, raw X02) it reports j these ways:
  * 0 (every displaced worker starts unemployed; earlier results);
  * estimated from the ONS LFS re-employment rate of redundant workers of all
    ages (``spells.immediate_share_from_reemployment_rate``): ``lfs_estimate``
    uses 1997-2007, the part of the series inside Upward and Wright's sample,
    and is the row the gate is read on; ``lfs_latest`` uses the last 16
    published quarters and is the value for projections;
  * calibrated so the year-1 loss equals Upward and Wright's PSM -0.367
    (``spells.immediate_share_for_loss``; year 1 is then circular).
and scores the profile in each case. No Microcosm, no simulations, seconds.

    python analysis/dynamics/gate_uw.py   # writes dynamics_results/run_path/gate_UW.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from uk_ai_study.dynamics import engine as de  # noqa: E402
from uk_ai_study.dynamics import spells  # noqa: E402
from uk_ai_study.dynamics import uw_gate  # noqa: E402

OUT = ROOT / "dynamics_results" / "run_path" / "gate_UW.json"


def shares() -> dict:
    return {"0": 0.0, "default": spells.derived_inactive_share(), "x02": spells.x02_split()["inactive_share"]}


def j_values(s: float) -> dict:
    psm_y1 = -spells.UPWARD_WRIGHT_PAY_INCL_ZEROS["psm_table7"][0][2]
    fe_y1 = -spells.UPWARD_WRIGHT_PAY_INCL_ZEROS["fe_table4"][0][2]
    est = lambda r: spells.immediate_share_from_reemployment_rate(r, inactive_share=s)  # noqa: E731
    return {"lfs_estimate": est(spells.lfs_reemployment_rate("uw")),
            "lfs_latest": est(spells.lfs_reemployment_rate("latest")),
            "calibrated_psm_year1": spells.immediate_share_for_loss(psm_y1, inactive_share=s),
            "calibrated_fe_year1": spells.immediate_share_for_loss(fe_y1, inactive_share=s)}


def run() -> dict:
    out = {"lfs_reemployment_rate": {w: spells.lfs_reemployment_rate(w) for w in spells.LFS_RATE_WINDOWS},
           "lfs_rate_windows": spells.LFS_RATE_WINDOWS,
           "upward_wright": spells.UPWARD_WRIGHT_PAY_INCL_ZEROS, "cases": {}}
    for tag, s in shares().items():
        js = j_values(s)
        row = {"inactive_share": s, "j": js, "by_j": {}}
        for name, j in (("zero", 0.0), ("lfs_estimate", js["lfs_estimate"]),
                        ("lfs_latest", js["lfs_latest"]),
                        ("calibrated_psm_year1", js["calibrated_psm_year1"])):
            res = uw_gate.evaluate(inactive_share=s, immediate_share=j, calibrated_year1=name.startswith("calibrated"))
            dyn = de.HazardDynamics(de.spells_state_probabilities(inactive_share=s), immediate_share=j)
            res["engine_profile"] = uw_gate.engine_profile(dyn)
            res["engine_minus_spells_max"] = float(np.max(np.abs(np.subtract(res["engine_profile"], res["profile"]))))
            res["j"] = j
            row["by_j"][name] = res
        out["cases"][tag] = row
    return out


def table(res: dict) -> str:
    lines = ["| inactive share | j | " + " | ".join(f"{lo}-{hi}y" for lo, hi in uw_gate.WINDOWS)
             + " | PSM pass | pass, pay-restated | U 3m | U mean 0-3m | U 12m | U mean 9-12m | E yr1 |",
             "|" + "---|" * 15]
    for tag, row in res["cases"].items():
        for name, r in row["by_j"].items():
            cells = []
            alt = r["scores_total_income_denominator"]["psm_table7"]["windows"]
            for w, a in zip(r["scores"]["psm_table7"]["windows"], alt):
                cells.append(f"{w['model']:.3f}{'' if w['in_ci95'] else '*'}{'' if a['in_ci95'] else '+'}")
            st = r["states"]
            lines.append(f"| {tag} ({row['inactive_share']:.3f}) | {name} {r['j']:.3f} | " + " | ".join(cells)
                         + f" | {r['pass']} | {r['pass_total_income_denominator']} | {st['unemployed_3m']:.3f}"
                         f" | {st['unemployed_mean_0_3m']:.3f} | {st['unemployed_12m']:.3f}"
                         f" | {st['unemployed_mean_9_12m']:.3f} | {st['reemployed_year1_mean']:.3f} |")
    return "\n".join(lines)


def main() -> None:
    res = run()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2, default=lambda x: bool(x) if isinstance(x, np.bool_) else float(x)))
    print(table(res))
    print("* outside the PSM 95% interval; + outside it with UW restated relative to pay")


if __name__ == "__main__":
    main()
