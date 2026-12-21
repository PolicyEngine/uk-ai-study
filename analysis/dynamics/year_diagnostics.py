"""Diagnostics for a saved path year: sampling error, single households, cost split.

Asked for in the Fable 5.2 review of 11 December 2026. Reads saved arrays
only (no simulation). For each year it reports:

* ``bootstrap_se``: household bootstrap standard errors of cost and poverty.
  Households are resampled with replacement, as in ``statesim.results.main``;
  the firm account (profit, dividend factor, uplift rate, corporation tax) is
  held at its full-sample value. Displacement draws are not
  involved (the engine uses expectations), so this is sampling error only.
* ``largest_households``: the households that move each poverty rate most, with
  the rate if that household is left out. Record numbers and weights are
  printed but never written to the file: the microdata are licensed and the
  repository is public.
* ``cost_components_bn``: the net cost split into displacement, the survivor
  uplift, dividends and corporation tax. They add up to the net cost.
* ``interpolation_error_no_eligible_bn``: the government balance of households
  with no eligible worker at dividend factor 1.00, minus their baseline. It
  should be 0; a positive value means the two-factor interpolation understates
  the cost by at least that much.

Outcomes are captured by wrapping ``statesim.results.summarise`` around
``run_path.summarise_year``, so the scoring is exactly the published one and
later versions of ``summarise_year`` work unchanged.

    python analysis/dynamics/year_diagnostics.py ARRAYS_DIR --years 2027 2028 --closure round4 --out FILE
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics")]

import run_path as rp  # noqa: E402
from statesim import results as sr  # noqa: E402

C_DYN = {"dynamics": "hazard", "inactive_share": "default", "age_bands": "all", "jsa": "unemployed"}


def year_diagnostics(out: Path, boot: int = 500, seed: int = 20261211, top: int = 3, **kw) -> dict:
    """``kw`` goes to ``run_path.summarise_year`` (closure, dyn and later settings)."""
    got: dict = {}
    original = sr.summarise

    def capture(st, gen, mult=None):
        n = st.n_hh
        got.update(gov=np.zeros(n), bhc=np.zeros(n), ahc=np.zeros(n), base=st.base)

        def tee():
            for w, o in gen:
                got["gov"] += w * o["gov"]
                got["bhc"] += w * (o["eq"] < o["thr"])
                got["ahc"] += w * (o["eqa"] < o["thra"])
                yield w, o
        return original(st, tee(), mult)

    with mock.patch.object(sr, "summarise", capture):
        res = rp.summarise_year(out, **kw)
    b = got["base"]
    w, pw = b["hh_w"], b["hh_w"] * b["hh_n"]
    cost = w * (b["gov_balance"] - got["gov"]) / 1e9
    move = {}
    for k, suffix in (("bhc", ""), ("ahc", "_ahc")):
        base_poor = b[f"equiv_hbai_household_net_income{suffix}"] < b[f"poverty_threshold_{k}"]
        move[k] = 100 * pw * (got[k] - base_poor)  # household contribution x total people
    # a closure with a price deflator changes the thresholds after capture, so compare with the summary
    for k in move:
        if abs(move[k].sum() / pw.sum() - res[f"pov_{k}_pp"]) > 1e-9:
            raise RuntimeError(f"captured {k} poverty does not match the summary")
    ct = cost.sum() - res["cost_bn"]
    public_ni = res.get("account_bn", {}).get("public_employer_ni", 0.0)

    rng = np.random.default_rng(seed)
    n = len(w)
    draws = np.empty((boot, 3))
    for i in range(boot):
        m = np.bincount(rng.integers(0, n, n), minlength=n)
        d = (m * pw).sum()
        draws[i] = (m * cost).sum(), (m * move["bhc"]).sum() / d, (m * move["ahc"]).sum() / d
    se = draws.std(axis=0, ddof=1)

    largest = {}
    for k, x in move.items():
        largest[k] = [{"household": int(h), "people_weight": float(pw[h]), "contribution_pp": float(x[h] / pw.sum()),
                       "rate_without_pp": float((x.sum() - x[h]) / (pw.sum() - pw[h]))}
                      for h in np.argsort(-np.abs(x))[:top]]

    factors = json.loads((out / "plan.json").read_text())["args"]["factors"]
    res_out = {"year": res["year"], "closure": res["closure"],
               "summary": {k: res[k] for k in ("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "gini_change_pp")},
               "bootstrap_se": {"draws": boot, "seed": seed, "cost_bn": float(se[0]), "pov_bhc_pp": float(se[1]),
                                "pov_ahc_pp": float(se[2])},
               "largest_households": largest}
    if len(factors) == 2:
        lo, hi = (np.load(rp.factor_dir(out, f, factors) / "s00_flag_re.npz")["gov_balance"] for f in factors)
        at = lambda a: lo + a * (hi - lo)  # noqa: E731  everyone keeps the job, dividend factor by interpolation
        one = at(rp.interpolation_weight(1.0, factors))
        own = at(res["alpha"])
        z = np.load(out / "engine.npz")
        no_el = np.ones(n, bool)
        no_el[np.unique(z["hh_index"][z["eligible"].astype(bool)])] = False
        res_out["cost_components_bn"] = {
            "displacement": float((w * (own - got["gov"])).sum() / 1e9),
            "survivor_uplift": float((w * (b["gov_balance"] - one)).sum() / 1e9),
            "dividends": float((w * (one - own)).sum() / 1e9),
            "corporation_tax": float(-(ct - public_ni)), "net_cost": res["cost_bn"]}
        if public_ni:  # main case: employer NI on public pay, which government pays to itself
            res_out["cost_components_bn"]["public_employer_ni"] = -public_ni
        res_out["interpolation_error_no_eligible_bn"] = float((w * (one - b["gov_balance"]))[no_el].sum() / 1e9)
    return res_out


def public(r: dict) -> dict:
    """The record without household numbers and weights."""
    keep = ("contribution_pp", "rate_without_pp")
    return {**r, "largest_households": {k: [{n: x[n] for n in keep} for x in rows]
                                        for k, rows in r["largest_households"].items()}}


def main() -> None:  # pragma: no cover - needs saved path arrays
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("arrays", type=Path, help="run root holding one folder per year")
    a.add_argument("--years", type=int, nargs="+", required=True)
    a.add_argument("--closure", default="round4")
    a.add_argument("--boot", type=int, default=500)
    a.add_argument("--kw", type=json.loads, default={}, help="extra summarise_year settings, as JSON")
    a.add_argument("--out", type=Path, required=True)
    args = a.parse_args()
    res = [year_diagnostics(args.arrays / str(y), boot=args.boot, closure=args.closure, **{"dyn": C_DYN, **args.kw})
           for y in args.years]
    args.out.write_text(json.dumps([public(r) for r in res], indent=2) + "\n")
    for r in res:
        print(json.dumps({k: r.get(k) for k in ("year", "closure", "summary", "bootstrap_se", "cost_components_bn",
                                                "interpolation_error_no_eligible_bn")}))
        for k, rows in r["largest_households"].items():
            print("  ", k, rows[0])


if __name__ == "__main__":
    main()
