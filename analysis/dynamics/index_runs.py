"""Central scenario under every exposure index, over 20 assignment draws.

The single-draw comparison in ``results/robustness/index_sensitivity_full.json``
(seed 0) cannot rank the indices: the cost gaps between them (about £2-4bn)
are of the order of one draw's standard deviation (about £1.9bn at the central
case). This script reruns the central preset for each index over the same
seeds and reports means, Monte Carlo standard errors and per-seed differences
against C-AIOE.

Using the same seeds gives little variance reduction: each index has
different group inclusion probabilities, so the same permutation selects
mostly different people (an offline check found 14-15% overlap of displaced
sets against about 10% for independent draws). The per-seed differences are
still independent across seeds, so their standard error is valid; expect it
near sqrt(2) x 1.9 / sqrt(20), about £0.6bn, for a cost difference.
``summary.json`` reports the realised cross-index correlation of costs.

Remote only: each (index, seed) cell is one Microcosm simulation. The default
design (6 indices x 20 seeds) is 120 simulations plus one baseline.

    python analysis/dynamics/index_runs.py                 # full design
    python analysis/dynamics/index_runs.py --resume        # continue a run
    python analysis/dynamics/index_runs.py --summarise     # summary only
    python analysis/dynamics/index_runs.py --seeds 2 --measures c_aioe ilo_genai_2025   # smoke

Outputs go to ``dynamics_results/index_runs/`` (never ``results/``):
``cells.csv`` (one row per index and seed, written atomically after every
cell, stamped with the certified Microcosm build) and ``summary.json``.
After the (c_aioe, min_shift, seed 0) cell the run checks the cost against
the frozen single-draw result and stops on a mismatch.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from uk_ai_study.dynamics.indices import MEASURES as KNOWN_MEASURES  # noqa: E402
from uk_ai_study.dynamics.indices import exposure as index_exposure  # noqa: E402

OUT = ROOT / "dynamics_results" / "index_runs"
FROZEN = ROOT / "results" / "robustness" / "index_sensitivity_full.json"
DEFAULT_MEASURES = (
    "c_aioe",
    "felten_aioe",
    "eloundou_beta",
    "dsit_aioe",
    "dsit_llm",
    "ilo_genai_2025",
)
REFERENCE = "c_aioe"
METRICS = (
    "exchequer_cost_bn",
    "poverty_change_bhc_pp",
    "gini_change_pp",
    "transition_share_decile1_pct",
    "transition_share_decile10_pct",
    "displaced_weighted_m",
    # full central-scenario cost (displacement, survivor wage uplift and
    # capital channel) divided by the number displaced; not the cost of
    # displacement alone
    "central_cost_per_displaced_k",
)
CELL_COLUMNS = ("measure", "normalisation", "seed", "data_build") + METRICS


def person_exposure(groups, employed, weights, measure: str, normalisation: str) -> np.ndarray:
    """Per-person exposure with the canonical fill for employees without a group.

    Mirrors ``uk_ai_study.runner.build_person_table``: missing groups take the
    survey-employment-weighted mean of matched employees. ``raw`` values are
    passed for min-shift, because ``uk_ai_study.shocks`` applies the min-shift
    itself; ``rank`` values already have minimum zero (no index has tied
    groups), so the shift is a no-op.
    """
    norm = "raw" if normalisation == "min_shift" else normalisation
    values = index_exposure(groups, measure, norm)
    employed = np.asarray(employed, dtype=bool)
    weights = np.asarray(weights, dtype=float)
    ok = np.isfinite(values) & employed
    mean = float(np.average(values[ok], weights=weights[ok])) if ok.any() else 0.0
    return np.where(np.isfinite(values), values, mean)


def _t_stat(mean: float, se: float) -> float:
    return float(mean / se) if np.isfinite(se) and se > 0 else float("nan")


def summarise(cells: pd.DataFrame, reference: str = REFERENCE) -> dict:
    """Mean, SD, Monte Carlo SE per index, and per-seed differences vs ``reference``."""
    out: dict = {
        "reference": reference,
        "note": (
            "Same seeds across indices, differences computed per seed. Little "
            "variance reduction is expected because the same seed selects "
            "mostly different people under different indices; see "
            "cost_correlation_with_reference. t uses the per-seed differences; "
            "no multiplicity adjustment across indices and metrics."
        ),
        "warnings": [],
        "indices": {},
    }
    builds = sorted(cells["data_build"].dropna().unique()) if "data_build" in cells else []
    out["data_builds"] = [str(b) for b in builds]
    if len(builds) > 1:
        out["warnings"].append("cells come from more than one data build")
    counts = cells.groupby(["measure", "normalisation"])["seed"].nunique()
    if counts.nunique() > 1:
        out["warnings"].append(f"unequal draw counts across indices: {counts.to_dict()}")

    for (measure, norm), g in cells.groupby(["measure", "normalisation"], sort=False):
        g = g.sort_values("seed")
        entry = {"normalisation": norm, "draws": int(len(g))}
        for m in METRICS:
            v = g[m].to_numpy(dtype=float)
            sd = float(v.std(ddof=1)) if len(v) > 1 else float("nan")
            entry[m] = {
                "mean": float(v.mean()),
                "sd": sd,
                "se": sd / np.sqrt(len(v)) if len(v) > 1 else float("nan"),
            }
        ref = cells[(cells["measure"] == reference) & (cells["normalisation"] == norm)]
        if measure != reference and len(ref):
            paired = g.merge(ref, on="seed", suffixes=("", "_ref"))
            if len(paired) > 2:
                entry["cost_correlation_with_reference"] = float(
                    np.corrcoef(paired["exchequer_cost_bn"], paired["exchequer_cost_bn_ref"])[0, 1]
                )
            entry["diff_vs_reference"] = {}
            for m in METRICS:
                d = (paired[m] - paired[f"{m}_ref"]).to_numpy(dtype=float)
                sd = float(d.std(ddof=1)) if len(d) > 1 else float("nan")
                se = sd / np.sqrt(len(d)) if len(d) > 1 else float("nan")
                entry["diff_vs_reference"][m] = {
                    "mean_diff": float(d.mean()),
                    "se": se,
                    "t": _t_stat(float(d.mean()), se),
                    "draws": int(len(d)),
                }
            ref_cost = float(ref["exchequer_cost_bn"].mean())
            entry["mean_cost_within_20pct_of_reference"] = bool(
                abs(entry["exchequer_cost_bn"]["mean"] / ref_cost - 1) <= 0.20
            )
        entry["conclusions"] = {
            "gini_rises_every_draw": bool((g["gini_change_pp"] > 0).all()),
            "decile10_above_decile1_every_draw": bool(
                (g["transition_share_decile10_pct"] > g["transition_share_decile1_pct"]).all()
            ),
        }
        out["indices"][f"{measure}|{norm}"] = entry
    return out


def _load_cells(path: Path) -> pd.DataFrame:
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame(columns=list(CELL_COLUMNS))


def _write_atomic(df: pd.DataFrame, path: Path) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_csv(tmp, index=False)
    os.replace(tmp, path)


def check_reproduction(cost_bn: float, frozen_path: Path = FROZEN, tol_bn: float = 1e-6) -> None:
    """Stop if the c_aioe seed-0 cost differs from the frozen single-draw result."""
    if not frozen_path.exists():
        print(f"reproduction check skipped: {frozen_path} not found", flush=True)
        return
    frozen = json.loads(frozen_path.read_text())["results"][REFERENCE]["exchequer_cost_bn"]
    if abs(cost_bn - frozen) > tol_bn:
        raise SystemExit(
            f"c_aioe seed-0 cost {cost_bn:.9f} differs from frozen {frozen:.9f}; "
            "stopping before the remaining cells"
        )
    print(f"reproduction check passed: {cost_bn:.6f} == frozen {frozen:.6f}", flush=True)


def run(measures, seeds, normalisation: str, resume: bool) -> None:
    from uk_ai_study.checkpoint import certified_data_build_id
    from uk_ai_study.data import PERIOD, microsimulation
    from uk_ai_study.runner import build_person_table, gini, weighted_deciles
    from uk_ai_study.shocks import PRESETS, apply_shocks, build_shocked_simulation

    OUT.mkdir(parents=True, exist_ok=True)
    cells_path = OUT / "cells.csv"
    if cells_path.exists() and not resume:
        raise SystemExit(f"{cells_path} exists; pass --resume to add to it, or move it away")
    cells = _load_cells(cells_path)
    build = certified_data_build_id()
    if len(cells) and set(cells["data_build"].astype(str)) != {build}:
        raise SystemExit(f"{cells_path} was written on another data build; not resuming")
    done = {(r.measure, r.normalisation, int(r.seed)) for r in cells.itertuples()}

    baseline = microsimulation()
    persons = build_person_table(baseline, PERIOD)
    employed = persons["employment_income"].to_numpy(dtype=float) > 0
    w = persons["weight"].to_numpy()  # native dtype, as index_sensitivity.py

    def metrics(s):
        hw = s.calculate("household_weight", period=PERIOD, map_to="household").values
        eq = s.calculate("equiv_hbai_household_net_income", period=PERIOD, map_to="household").values
        n = s.calculate("household_count_people", period=PERIOD, map_to="household").values
        pw = s.calculate("person_weight", period=PERIOD, map_to="person").values
        return {
            "gov": float((s.calculate("gov_balance", period=PERIOD, map_to="household").values * hw).sum()),
            "pov": float(np.average(s.calculate("in_poverty_bhc", period=PERIOD, map_to="person").values, weights=pw)),
            "gini": gini(eq, hw * n),
        }

    b = metrics(baseline)
    equiv = baseline.calculate("equiv_hbai_household_net_income", period=PERIOD, map_to="person").values
    dec = weighted_deciles(equiv, w)

    for measure in measures:
        p0 = persons.copy()
        p0["exposure"] = person_exposure(
            p0["soc_major_group"], employed, w.astype(float), measure, normalisation
        )
        for seed in seeds:
            if (measure, normalisation, seed) in done:
                continue
            table = apply_shocks(p0, PRESETS["central"], seed=seed)
            sim = build_shocked_simulation(baseline, table, PERIOD)
            sh = metrics(sim)
            disp = table["displaced"].to_numpy()
            cost = (b["gov"] - sh["gov"]) / 1e9
            displaced_m = float(w[disp].sum() / 1e6)
            row = {
                "measure": measure,
                "normalisation": normalisation,
                "seed": seed,
                "data_build": build,
                "exchequer_cost_bn": cost,
                "poverty_change_bhc_pp": 100 * (sh["pov"] - b["pov"]),
                "gini_change_pp": 100 * (sh["gini"] - b["gini"]),
                "transition_share_decile1_pct": float(100 * w[(dec == 1) & disp].sum() / w[dec == 1].sum()),
                "transition_share_decile10_pct": float(100 * w[(dec == 10) & disp].sum() / w[dec == 10].sum()),
                "displaced_weighted_m": displaced_m,
                "central_cost_per_displaced_k": cost / displaced_m if displaced_m else float("nan"),
            }
            cells = pd.concat([cells, pd.DataFrame([row])], ignore_index=True)
            _write_atomic(cells, cells_path)
            print(measure, seed, {k: round(v, 3) for k, v in row.items() if k in METRICS}, flush=True)
            if (measure, normalisation, seed) == (REFERENCE, "min_shift", 0):
                check_reproduction(cost)
            del sim, table
            gc.collect()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--measures", nargs="+", default=list(DEFAULT_MEASURES), choices=list(KNOWN_MEASURES))
    ap.add_argument("--seeds", type=int, default=20, help="seeds 0..N-1, the same for every index")
    ap.add_argument("--normalisation", choices=("min_shift", "rank"), default="min_shift")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--summarise", action="store_true", help="only rebuild summary.json")
    args = ap.parse_args(argv)
    if REFERENCE not in args.measures:
        args.measures = [REFERENCE] + list(args.measures)
    if not args.summarise:
        run(args.measures, list(range(args.seeds)), args.normalisation, args.resume)
    cells = _load_cells(OUT / "cells.csv")
    if len(cells):
        summary = summarise(cells)
        (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
        for w in summary["warnings"]:
            print("WARNING:", w, flush=True)
        print(f"wrote {OUT / 'summary.json'}")


if __name__ == "__main__":
    main()
