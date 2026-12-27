"""Score one 7% cohort with the spells of the one-year main case from the five-year runs of 2027-28, and compare it
with the scored one-year main case. No new simulation. Writes dynamics_results/checks/one_cohort_scored.json.

    python analysis/dynamics/one_cohort_score.py ARRAYS_DIR [STATIC.json]   # .../exposure_pairs3K4_risk_flat_pen0.106/2027

Both must be on the same National Insurance basis (``statesim/ni.py``).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics")]
KEYS = ("cost_bn", "cost_after_public_pay_saving_bn", "pov_bhc_pp", "pov_ahc_pp")


def main(arrays: Path, static_file: Path = ROOT / "results" / "evidence" / "evidence_results.json") -> dict:  # pragma: no cover - needs the saved arrays
    import run_path as rp

    static = json.loads(static_file.read_text())
    basis = static["_metadata"].get("ni_basis", "annual")
    if basis != rp.MAIN_SCORE["ni_basis"]:
        raise SystemExit(f"the one-year results charge National Insurance on the {basis} basis")
    out, cache = {}, {}
    for kappa, name in ((1.0, "ai_free"), (0.3, "ai_costs_70pct")):
        r = rp.summarise_main_year(arrays, {"path": "single_cohort", "dynamics": "off", "immediate_share": 0.0,
                                            "kappa": kappa, "saving_base": "net"}, cache)
        s = static[name]["rule_exposure"]
        out[name] = {k: {"five_year_model": r[k], "one_year_model": s[k]} for k in KEYS}
    (ROOT / "dynamics_results" / "checks" / "one_cohort_scored.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


if __name__ == "__main__":
    print(json.dumps(main(*map(Path, sys.argv[1:])), indent=1))
