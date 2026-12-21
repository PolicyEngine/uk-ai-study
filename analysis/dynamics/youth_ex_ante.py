"""Item I, before any scoring: what the reallocation does to the person arrays.

Reads ``engine.npz`` and ``plan.json`` of the saved long-run arrays (person
arrays only; no simulation, no household outcome is read) and prints, for each
share and pooling rule, the numbers docs/dynamics/youth_hiring.md quotes:
who is displaced, the pay displaced, the survivor uplift the runs would need,
the worker share that holds survivor pay at the runs' level, the dividend
factor, coverage (G2) and the runs read.

    python analysis/dynamics/youth_ex_ante.py [--json OUT]

Aggregates only: the microdata are licensed and the repository is public.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import run_path as rp  # noqa: E402

from uk_ai_study.dynamics import closure as ec  # noqa: E402
from uk_ai_study.dynamics import engine as de  # noqa: E402
from uk_ai_study.dynamics import paths as dp  # noqa: E402
from uk_ai_study.dynamics import youth as yh  # noqa: E402

YEARS = (2027, 2028, 2029)
ENDS = {"k0.3": (0.3, 0.15), "k1": (1.0, 0.15)}
SHARES = yh.SHARES
MAIN_DYN = {"dynamics": "hazard", "inactive_share": "default", "age_bands": "all", "jsa": "unemployed",
            "immediate_share": 0.244}


def groups_from_cohorts(cohorts: np.ndarray, eligible: np.ndarray) -> np.ndarray:
    """Occupation pools recovered from the first cohort.

    ``engine.npz`` does not keep the occupation group, but the exposure rule
    gives everyone in a group the same probability, so the levels of the
    first cohort identify the groups (two groups with exactly the same level
    would be pooled; employees with no exposure form their own pool).
    """
    lv = np.round(cohorts[0], 14)
    _, lab = np.unique(lv, return_inverse=True)
    return np.where(eligible, lab, -1)


def one(d: Path, kappa: float, rho: float, share: float, pooled: str, nonhire_bands: str = "all") -> dict:
    plan = json.loads((d / "plan.json").read_text())
    z = dict(np.load(d / "engine.npz"))
    a = plan["args"]
    t, K = int(a["t"]), int(a["K"])
    w, el, age = z["weight"], z["eligible"].astype(bool), z["age"]
    people = de.People(z["hh_index"], w, el, age, int(z["hh_index"].max()) + 1)
    yg = yh.is_young(age) & el
    pool = groups_from_cohorts(z["cohorts"], el) if pooled == "group" else None
    r = yh.reallocate(z["cohorts"], w, el, yg, share, pool=pool)
    dyn = rp.dynamics(MAIN_DYN)
    nh = yh.NoJSA(rp.dynamics({**MAIN_DYN, "age_bands": nonhire_bands}))
    eng = yh.TwoChannelEngine(people, r.layoff, r.nonhire, z["rank"], K, dyn, nh, masks=rp.MASKS[a["masks"]](K))
    path = dp.PATHS[a["path"]]()
    params = replace(ec.C_PARAMS, kappa=kappa)
    kw = dict(earnings=z["earnings"], employer_ni=z["employer_ni"], employer_pension=z["employer_pension"],
              complementarity=z["complementarity"], baseline_dividends=float((w * z["dividends"]).sum()))
    ran = plan["account"]["survivor_uplift_rate"]
    fixed = eng.account(t, path, closure="c", params=params, rho=rho, **kw)
    rho_hold = yh.rho_holding_survivor_pay(ran, fixed["uplift_base"], fixed["cumulative_pay_displaced"], kappa)
    held = eng.account(t, path, closure="c", params=params, rho=rho_hold, **kw)
    p_t = eng.displaced_by(t)
    disp = lambda m: float((w * p_t)[m].sum())  # noqa: E731
    need = de.runs_needed(k for k, _ in eng.weights(t))
    saved = {(b, m, rt) for b in eng.masks for m in de.MODES for rt in rp.RUN_TYPES} | {(0, "flag", "re")}
    files = all((d / "f0.95" / f"s{b:02d}_{m}_{rt}.npz").exists() for b, m, rt in need)
    young_rate = np.divide(p_t, 1.0, where=yg, out=np.zeros_like(p_t))
    pay = lambda m: float((w * p_t * z["earnings"])[m].sum() / max(disp(m), 1e-9))  # noqa: E731
    return {
        "year": plan["year"], "share": share, "pool": pooled, "nonhire_bands": nonhire_bands,
        "realised_share_to_date": r.realised_share(w) if t + 1 == len(z["cohorts"]) else
        float((w * r.nonhire[: t + 1].sum(axis=0)).sum() / (w * p_t).sum()),
        "displaced_to_date": disp(el), "young_displaced_to_date": disp(yg),
        "young_share_of_displaced": disp(yg) / disp(el),
        "young_decline_mean": disp(yg) / float(w[yg].sum()),
        "young_decline_max": float(young_rate[yg].max()),
        "young_decline_top_pool": float(np.average(young_rate[yg & (z["cohorts"][0] >= 0.0119)],
                                                   weights=w[yg & (z["cohorts"][0] >= 0.0119)])),
        "mean_pay_displaced": pay(el), "mean_pay_displaced_young": pay(yg),
        "pay_displaced_bn": fixed["cumulative_pay_displaced"] / 1e9,
        "uplift_rate_run": ran, "uplift_rate_fixed_rho": fixed["survivor_uplift_rate"],
        "rho_holding_survivor_pay": rho_hold, "dividend_factor_fixed_rho": fixed["dividend_factor"],
        "dividend_factor_held": held["dividend_factor"], "corporation_tax_bn_held": held["corporation_tax"] / 1e9,
        "profit_bn_held": held["profit"] / 1e9, "coverage_gap_share": eng.coverage(t)["gap_share"],
        "runs_read": len(need), "runs_read_all_saved": need <= saved and files,
        "unemployed": eng.unemployed(t), "inactive": eng.stock(t, "inactive"),
        "lost_pay_bn": float((w * eng.lost_pay_share(t) * z["earnings"])[el].sum()) / 1e9,
    }


def calibration(d: Path, top_share: float = 0.57, shares=(0.0, 0.2, 0.25, 0.5, 1.0)) -> list[dict]:
    """Fall in young employment by the year of ``d``, for the most exposed
    ``top_share`` of young private employees and for the rest (one pool).

    0.57 is the share of 22-25 employment in the two most exposed quintiles of
    Brynjolfsson, Chandar & Chen (August 2026), the comparison in the design note.
    """
    z = dict(np.load(d / "engine.npz"))
    t = int(json.loads((d / "plan.json").read_text())["args"]["t"])
    w, el = z["weight"], z["eligible"].astype(bool)
    yg = yh.is_young(z["age"]) & el
    p, wy = z["cohorts"][0][yg], w[yg]
    order = np.argsort(-p, kind="stable")
    top = np.zeros(len(p), bool)
    top[order[np.cumsum(wy[order]) / wy.sum() <= top_share]] = True
    rows = []
    for s in shares:
        tot = yh.reallocate(z["cohorts"], w, el, yg, s).total[: t + 1].sum(axis=0)[yg]
        a, b = float(np.average(tot[top], weights=wy[top])), float(np.average(tot[~top], weights=wy[~top]))
        rows.append({"share": s, "more_exposed": a, "other": b, "gap": a - b})
    return rows


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", type=Path)
    args = ap.parse_args(argv)
    rows = []
    for end, (kappa, rho) in ENDS.items():
        root = rp.ARRAY_ROOT / f"linear_exposure_pairK4_risk_{rp.uplift_family('c', kappa, rho)}"
        for y in YEARS:
            d = root / str(y)
            if not (d / "DONE").exists():
                continue
            for pooled in ("economy", "group"):
                for s in SHARES:
                    rows.append({"end": end, **one(d, kappa, rho, s, pooled)})
            rows.append({"end": end, **one(d, kappa, rho, yh.CENTRAL_SHARE, "economy", "by-age")})
    cols = ("end", "year", "pool", "share", "nonhire_bands", "young_share_of_displaced", "young_decline_mean",
            "young_decline_top_pool", "young_decline_max", "mean_pay_displaced", "pay_displaced_bn",
            "uplift_rate_fixed_rho", "uplift_rate_run", "rho_holding_survivor_pay", "dividend_factor_held",
            "corporation_tax_bn_held", "coverage_gap_share", "runs_read", "runs_read_all_saved", "unemployed",
            "lost_pay_bn")
    print(" | ".join(cols))
    for r in rows:
        print(" | ".join(f"{r[c]:.4g}" if isinstance(r[c], float) else str(r[c]) for c in cols))
    last = rp.ARRAY_ROOT / f"linear_exposure_pairK4_risk_{rp.uplift_family('c', 0.3, 0.15)}" / str(YEARS[-1])
    cal = calibration(last) if (last / "DONE").exists() else []
    print("\nfall in 16-24 private employment by", YEARS[-1], "(more exposed 57%, the rest, gap)")
    for r in cal:
        print(f"s = {r['share']:g}: {r['more_exposed']:.3f} {r['other']:.3f} {r['gap']:.3f}")
    if args.json:
        args.json.write_text(json.dumps({"rows": rows, "calibration": cal}, indent=1, default=float))


if __name__ == "__main__":
    main()
