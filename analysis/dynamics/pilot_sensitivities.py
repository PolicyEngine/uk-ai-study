"""Sensitivities of the two-year linear pilot (2027, 2028) by rescoring its saved
arrays: no new simulations, no Microcosm (seconds).

Each case changes one scoring choice against the recorded central of the same
closure (hazard dynamics, default inactive share, all-ages band, JSA in
unemployed months, constant q'; dynamics_results/run_path/pilot_2027/README.md):

- take-up at DWP caseload (item F, ``dwp_caseload_fye2025``), every closure;
- UK-household share s = 0.25 and 0.1, payout 0.36 and 0.63, every closure (they
  move only the dividend factor; survivor pay, profit and corporation tax are
  unchanged);
- kappa = 0.3 (net cost saving after AI/capital input cost), round4 and (a)
  only: survivor pay is unchanged, profit and corporation tax fall;
- price pass-through at closure (c)'s setting (0.3, phased in from 0 in 2027
  over four years) with the price-level deflator at household share 1 (a memo
  item and an upper bound; the default share is 0), round4 and (a) (extra);
- hazard_scale 0.5 (item C, longer spells), round4 and (a) only: the duration
  half of the recession case. Its penalty half (15-20%) is baked into the runs'
  re-employment pay and needs new simulations, as do (b) arrays under any other
  dynamics.

Writes ``dynamics_results/run_path/pilot_2027/sensitivities/``: one summary per
case (same format as ``run_path.py --summarise``), ``sensitivities.json`` (all
rows with deltas) and ``table.md``. Checks first that the recomputed centrals
equal the recorded pilot files.

Usage: python analysis/dynamics/pilot_sensitivities.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis"))

from uk_ai_study.dynamics import closure as ec  # noqa: E402
from uk_ai_study.dynamics import takeup as tk  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_path as rp  # noqa: E402

PILOT = ROOT / "dynamics_results" / "run_path" / "pilot_2027"
OUT = PILOT / "sensitivities"
ARRAYS = {"u4": rp.ARRAY_ROOT / "linear_exposure_pairK4_risk_u4",
          "ub": rp.ARRAY_ROOT / "linear_exposure_pairK4_risk_hazard-idefault-all-jsaunemployed_ub"}
YEARS = (2027, 2028)
DYN = {"dynamics": "hazard", "inactive_share": "default", "age_bands": "all", "jsa": "unemployed"}
ALL, R4A = ("round4", "a", "b"), ("round4", "a")

#: (tag, label, closures, summarise_year keyword arguments)
CASES = (
    ("takeupf-dwp_caseload_fye2025", "take-up at DWP caseload (item F)", ALL,
     {"takeup": {"takeup": "f", "setting": "dwp_caseload_fye2025", "q": tk.SETTINGS["dwp_caseload_fye2025"],
                 "elasticity": 0.0}}),
    ("s0.25", "UK-household share s = 0.25", ALL, {"params": ec.ClosureParams(uk_share=0.25)}),
    ("s0.1", "UK-household share s = 0.1", ALL, {"params": ec.ClosureParams(uk_share=0.1)}),
    ("payout0.36", "payout 0.36", ALL, {"params": ec.ClosureParams(payout=0.36)}),
    ("payout0.63", "payout 0.63", ALL, {"params": ec.ClosureParams(payout=0.63)}),
    ("k0.3", "kappa = 0.3 (AI/capital input cost 70% of gross)", R4A, {"params": ec.ClosureParams(kappa=0.3)}),
    ("pi0.3_piN4", "price pass-through 0.3 phased over 4 years, deflator (memo, upper bound)", R4A,
     {"params": ec.ClosureParams(pi=0.3, pi_phase_years=4), "price_household_share": 1.0}),
    ("hs0.5", "hazard_scale 0.5 (recession, duration half only)", R4A,
     {"dyn": {**DYN, "hazard_scale": 0.5}}),
)
COLS = ("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "gini_change_pp", "profit_bn", "dividend_factor")


def score(closure: str, **kw) -> list[dict]:
    fam = "ub" if closure == "b" else "u4"
    kw.setdefault("dyn", DYN)
    return [rp.summarise_year(ARRAYS[fam] / str(y), closure=closure, **kw) for y in YEARS]


def ct_bn(r: dict) -> float:
    return r["account_bn"]["corporation_tax"] if "account_bn" in r else 0.25 * r["profit_bn"]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    central = {}
    for c in ALL:
        central[c] = score(c)
        rec = json.loads((PILOT / f"summary_2027_2028_{c}.json").read_text())
        if json.dumps(central[c], indent=2, default=float) != json.dumps(rec, indent=2, default=float):
            raise RuntimeError(f"recomputed central {c} differs from the recorded pilot file")
    rows = []
    for c in ALL:
        for r in central[c]:
            rows.append({"case": "central (recorded)", "tag": "central", "closure": c, "year": r["year"],
                         **{k: r[k] for k in COLS}, "corporation_tax_bn": ct_bn(r),
                         **{f"d_{k}": 0.0 for k in COLS}})
    for tag, label, closures, kw in CASES:
        for c in closures:
            res = score(c, **kw)
            (OUT / f"summary_2027_2028_{c}_{tag}.json").write_text(json.dumps(res, indent=2, default=float) + "\n")
            for r, r0 in zip(res, central[c]):
                rows.append({"case": label, "tag": tag, "closure": c, "year": r["year"],
                             **{k: r[k] for k in COLS}, "corporation_tax_bn": ct_bn(r),
                             **{f"d_{k}": r[k] - r0[k] for k in COLS},
                             **({"price_deflator": r["price_deflator"]} if "price_deflator" in r else {})})
    (OUT / "sensitivities.json").write_text(json.dumps(rows, indent=2, default=float) + "\n")
    head = ("| Case | Closure | Year | Net cost £bn | Δ cost | BHC pt | Δ BHC | AHC pt | Δ AHC | Gini pt | Δ Gini "
            "| Profit £bn | CT £bn | Dividend factor |\n|" + "---|" * 14)
    lines = [head]
    order = ["central"] + [t for t, *_ in CASES]
    for c in ALL:
        for tag in order:
            for r in (x for x in rows if x["closure"] == c and x["tag"] == tag):
                dl = (lambda k, f: "") if tag == "central" else (lambda k, f: format(r[f"d_{k}"], f))
                lines.append(
                    f"| {r['case']} | {c} | {r['year']} | {r['cost_bn']:.3f} | {dl('cost_bn', '+.3f')} | "
                    f"{r['pov_bhc_pp']:+.4f} | {dl('pov_bhc_pp', '+.4f')} | {r['pov_ahc_pp']:+.4f} | "
                    f"{dl('pov_ahc_pp', '+.4f')} | {r['gini_change_pp']:+.4f} | {dl('gini_change_pp', '+.4f')} | "
                    f"{r['profit_bn']:.2f} | {r['corporation_tax_bn']:.2f} | {r['dividend_factor']:.4f} |")
    (OUT / "table.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
