"""National Insurance by pay period in the five-year results: two checks. No simulations.

For each year and path of the main case, with firms saving the pay lost in the year:

* ``basis``: cost and poverty with NI on annual pay (the paper before 27 December
  2026) and on each month's pay (``statesim/ni.py``);
* ``employer_ni``: the employer NI that the account says stops being paid, private
  and public, against the change in employer NI in the saved runs. It stops if the
  two differ by more than 2 per cent.

Writes aggregates to ``dynamics_results/checks/ni_basis.json``.

    python analysis/dynamics/ni_check.py ARRAYS_DIR   # .../exposure_pairs3K4_risk_flat_pen0.106
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import run_path as rp  # noqa: E402

KEYS = ("cost_bn_2027_prices", "cost_after_public_pay_saving_bn_2027_prices", "pov_bhc_pp", "pov_ahc_pp")
TOLERANCE = 0.02


def employer_ni(d: Path, path: str, cache: dict) -> dict:
    """Employer NI no longer paid (£bn, prices of the year): the account's, and the saved runs'."""
    run = json.loads((d / "plan.json").read_text())["args"]
    s, z = rp.main_score({"path": path}, run), dict(np.load(d / "engine.npz"))

    def ni(name):
        if (d, name) not in cache:
            with np.load(d / name) as a:
                cache[d, name] = a["ni_employer"]
        return cache[d, name]
    with np.load(d / "baseline_flag.npz") as a:
        w, before = a["hh_w"], a["ni_employer"]
    eng, rates = rp.main_engine(z, run, len(w), s), rp.main_ni_rates(s, run["period"])
    after = np.zeros(len(w))
    for (b, m, st), x in eng.weights(run["t"]):
        gap = rp.mc.household_ni_gap(z["rank"], b, run["K"], st, hh_index=z["hh_index"], n_hh=len(w),
                                     earnings=z["earnings"], age=z["age"], rates=rates)[1]
        after += x * (ni(f"f1.00/s{b:02d}_{m}_{rp.de.run_type(st, nojsa_runs=True)}.npz") + gap)
    acc = rp.main_account(eng, z, run["t"], s, run["period"])
    a = (acc["private_employer_ni_saved"] + acc["public_employer_ni"]) / 1e9
    b = float(w @ (before - after)) / 1e9
    return {"account_bn": a, "scored_bn": b, "account_over_scored": a / b}


def main(arrays: Path) -> None:  # pragma: no cover - needs the saved arrays
    out, bad = {}, []
    for y in rp.MAIN_YEARS:
        ni, runs = {}, {}
        for path in rp.MAIN_PATHS:
            got = {"employer_ni": employer_ni(arrays / str(y), path, ni), "basis": {}}
            for basis in rp.mc.pni.BASES:
                for k in rp.ec.MAIN_KAPPAS:
                    r = rp.summarise_main_year(arrays / str(y), {"path": path, "kappa": k, "ni_basis": basis}, runs)
                    got["basis"].setdefault(basis, {})[f"k{k:g}_net"] = {q: r[q] for q in KEYS}
            out.setdefault(path, {})[str(y)] = got
            print(y, path, got["employer_ni"], flush=True)
            if abs(got["employer_ni"]["account_over_scored"] - 1) > TOLERANCE:
                bad.append((path, y))
    (ROOT / "dynamics_results" / "checks" / "ni_basis.json").write_text(json.dumps(out, indent=1) + "\n")
    if bad:
        raise SystemExit(f"the account's employer NI is more than 2% from the scored change: {bad}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
