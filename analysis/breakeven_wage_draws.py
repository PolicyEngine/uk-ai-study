"""Survivor-wage break-even over 20 draws.

The central exposure-proportional scenario is run on seeds 0-19 at the central
survivor-wage effect (+2.6 per cent) and at +5 per cent. The cost is close to
linear in the wage effect (results/robustness/survivor_wage_grid.csv), so the
break-even is the zero crossing of the line through the two 20-draw mean
costs. This puts the wage break-even on the same 20 draws as the capital and
duration break-evens.

Outputs:
  results/robustness/breakeven_wage_draws.csv  (one row per seed and effect)
  results/robustness/breakeven_wage_draws.json (means and the break-even)
"""

from __future__ import annotations

import dataclasses
import gc
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from uk_ai_study.data import PERIOD  # noqa: E402

OUT = ROOT / "results" / "robustness"
SEEDS = tuple(range(20))
EFFECTS = (0.026, 0.05)


def breakeven(effects_pct, mean_costs) -> float:
    """Zero crossing of the line through (effect, mean cost) points."""
    (x0, x1), (y0, y1) = effects_pct, mean_costs
    if y1 == y0:
        raise ValueError("flat cost line has no zero crossing")
    return float(x0 - y0 * (x1 - x0) / (y1 - y0))


def main() -> None:  # pragma: no cover - needs the Microcosm data
    from uk_ai_study.checkpoint import certified_data_build_id
    from uk_ai_study.data import microsimulation
    from uk_ai_study.runner import build_person_table
    from uk_ai_study.shocks import PRESETS, apply_shocks, build_shocked_simulation

    OUT.mkdir(parents=True, exist_ok=True)
    baseline = microsimulation()
    build = certified_data_build_id()
    persons = build_person_table(baseline, PERIOD)
    hw = baseline.calculate("household_weight", period=PERIOD, map_to="household").values
    base_gov = float((baseline.calculate("gov_balance", period=PERIOD,
                                         map_to="household").values * hw).sum())
    rows = []
    for seed in SEEDS:
        for effect in EFFECTS:
            scen = dataclasses.replace(PRESETS["central"], wage_uplift=effect)
            table = apply_shocks(persons, scen, seed=seed)
            sim = build_shocked_simulation(baseline, table, PERIOD)
            w = sim.calculate("household_weight", period=PERIOD, map_to="household").values
            gov = float((sim.calculate("gov_balance", period=PERIOD,
                                       map_to="household").values * w).sum())
            del sim
            gc.collect()
            row = {"seed": seed, "survivor_wage_effect_pct": 100 * effect,
                   "exchequer_cost_bn": (base_gov - gov) / 1e9,
                   "certified_data_build_id": build}
            rows.append(row)
            print(row, flush=True)
            pd.DataFrame(rows).to_csv(OUT / "breakeven_wage_draws.csv", index=False)
    df = pd.DataFrame(rows)
    means = df.groupby("survivor_wage_effect_pct")["exchequer_cost_bn"].mean()
    per_seed = [breakeven(tuple(100 * np.array(EFFECTS)),
                          tuple(g.sort_values("survivor_wage_effect_pct")["exchequer_cost_bn"]))
                for _, g in df.groupby("seed")]
    out = {
        "description": "Survivor-wage break-even of the central exposure-proportional "
                       f"scenario over seeds 0-{SEEDS[-1]}, {PERIOD}",
        "certified_data_build_id": build,
        "seeds": len(SEEDS),
        "mean_cost_bn": {f"{k:+.1f}": float(v) for k, v in means.items()},
        "breakeven_wage_pct": breakeven(tuple(means.index), tuple(means.values)),
        "per_seed_breakeven_pct": {"min": float(min(per_seed)), "max": float(max(per_seed)),
                                   "sd": float(np.std(per_seed, ddof=1))},
    }
    (OUT / "breakeven_wage_draws.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
