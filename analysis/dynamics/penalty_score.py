"""Structural case: a 20% pay penalty on re-employment instead of 10%, scored from its own arrays.

The 10% penalty is built into the 're' and 'tax' runs (LONG_RUN.md, "Not in
these runs"). ``penalty_run.sh`` runs those again at 20% into
``..._pen0.2`` folders; the 'out', 'out_jsa', 'tax12' and baseline-state runs
do not depend on the penalty and are copied from the main arrays. j is held at
0.244: it is matched to the share back in work, which the penalty does not
change. The penalty also applies to people re-employed at once.

Rows per year, both ends of kappa: main settings, and the output-neutral base
with survivor pay held (``robustness_score.held_rho``). Aggregates only, to
``dynamics_results/run_path/penalty/``.

    python analysis/dynamics/penalty_score.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import long_run_score as lr  # noqa: E402
import robustness_score as rs  # noqa: E402
import run_path as rp  # noqa: E402

PENALTY = 0.2
OUT = rp.SUMMARY_ROOT / "penalty"
KEEP = ("cost_bn", f"cost_bn_{lr.BASE}_prices", "pov_bhc_pp", "pov_ahc_pp", "pov_bhc_se", "pov_ahc_se", "stocks",
        "coverage", "dividend_factor", "alpha", f"account_bn_{lr.BASE}_prices", "rho")


def keep(r: dict) -> dict:
    return {k: r[k] for k in KEEP if k in r}


def main() -> None:  # pragma: no cover - needs the saved arrays
    res: dict = {}
    for end, (kappa, rho) in lr.ENDS.items():
        for y in map(str, rs.YEARS):
            d = lr.arrays(kappa, rho, PENALTY) / y
            if not lr.finished(d):
                continue
            kw = lr.settings(kappa, rho, lr.ROWS["main"], PENALTY)
            main_ = rp.summarise_year(d, **kw)
            if main_["coverage"]["gap_share"] >= 0.01:  # gate G2
                raise RuntimeError(f"{end} {y}: coverage gap {main_['coverage']['gap_share']:.4f}")
            r_hold = rs.held_rho(d, kappa, rho, PENALTY)
            neutral = rp.summarise_year(d, **{**kw, "rho": r_hold}, saving_base="net")
            res.setdefault(end, {})[y] = {"main": keep(main_), "output_neutral": {**keep(neutral), "rho": r_hold}}
            print(end, y, "main", round(main_[f"cost_bn_{lr.BASE}_prices"], 3), round(main_["pov_bhc_pp"], 3),
                  "neutral", round(neutral[f"cost_bn_{lr.BASE}_prices"], 3), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps({"penalty": PENALTY, "rows": res}, indent=2, default=float) + "\n")


if __name__ == "__main__":
    main()
