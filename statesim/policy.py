"""The three policy reforms on top of the main case.

The benchmark version is analysis/policy_counterfactuals.py; this one uses the
main case of statesim/evidence.py, so outcomes are expectations over household
states, not averages of random draws. The estimand is unchanged: shocked world
with the reform minus shocked world without it.

R1 pays displaced workers half of the pay they lose while out of work, capped
at 15,000 pounds a year; the cap is pro-rated to the months out of work, as in
analysis/sensitivity_duration_reforms.py. It is untaxed and disregarded, so it
is added to saved incomes and needs no simulation. R2 (UC standard allowance
+20%) and R3 (benefit cap off, UC taper 45%) are simulated for every state.

Usage: python -m statesim.policy check
       python -m statesim.policy run R2|R3
       python -m statesim.policy score OUT.json
"""
from __future__ import annotations

import copy
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from statesim import engine, evidence as ev
from statesim.run import OUT_ROOT
from uk_ai_study import shocks

R1_RATE, R1_CAP = 0.5, 15_000.0
UC_UPLIFT, TAPER, CAP_MULTIPLIER = 1.20, 0.45, 1000.0
NAMES = {"R2": "pol_R2_f100", "R3": "pol_R3_f100"}
BASE = "src_f100"


def reforms() -> dict:  # pragma: no cover - needs policyengine_uk
    """Same parameters and values as analysis/policy_counterfactuals.py."""
    from policyengine_uk.system import system
    from uk_ai_study.data import PERIOD
    span, day = f"{PERIOD}-01-01.{PERIOD}-12-31", f"{PERIOD}-01-01"
    dwp = system.parameters.gov.dwp
    sa, bc = dwp.universal_credit.standard_allowance.amount, dwp.benefit_cap
    return {
        "R2": {f"gov.dwp.universal_credit.standard_allowance.amount.{k}":
               {span: round(float(sa.children[k](day)) * UC_UPLIFT, 2)}
               for k in ("SINGLE_YOUNG", "SINGLE_OLD", "COUPLE_YOUNG", "COUPLE_OLD")},
        "R3": {"gov.dwp.universal_credit.means_test.reduction_rate": {span: TAPER},
               **{f"gov.dwp.benefit_cap.{g}.{loc}": {span: float(bc.children[g].children[loc](day)) * CAP_MULTIPLIER}
                  for g in ("single", "non_single") for loc in ("in_london", "outside_london")}},
    }


@contextmanager
def with_reform(reform):
    """Pass ``reform`` to every shocked simulation evidence.run_setting builds."""
    original = shocks.build_shocked_simulation

    def build(*args, **kwargs):
        return original(*args, reform=reform, **kwargs)
    shocks.build_shocked_simulation = build
    try:
        yield
    finally:
        shocks.build_shocked_simulation = original


def r1_transfer(st, b: int, s: int) -> np.ndarray:
    """Household wage insurance in state b for a spell of s months."""
    pp = st.pp
    pay = np.minimum(R1_RATE * pp["earnings"], R1_CAP) * s / 12
    out = np.where(engine.state_mask(pp["rank"], b, st.K), pay, 0.0)
    return np.bincount(pp["hh_index"], weights=out, minlength=st.n_hh)


def add_transfer(o: dict, t: np.ndarray, fac: np.ndarray, fac_a: np.ndarray) -> dict:
    return {**o, "gov": o["gov"] - t, "eq": o["eq"] + t * fac, "eqa": o["eqa"] + t * fac_a}


def factors(st):
    """Equivalised income per pound (BHC, AHC), from states where income is positive."""
    fac, fac_a = np.zeros(st.n_hh), np.zeros(st.n_hh)
    for t in [st.base, st.run("s00_all")] + [st.run(f"s{b:02d}_claim_re") for b in range(1, 2 ** st.K)]:
        for f, y, e in ((fac, "hbai_household_net_income", "equiv_hbai_household_net_income"),
                        (fac_a, "hbai_household_net_income_ahc", "equiv_hbai_household_net_income_ahc")):
            use = (f == 0) & (t[y] > 0)
            f[use] = t[e][use] / t[y][use]
    return fac, np.where(fac_a > 0, fac_a, fac)


def person_deciles(st):
    """Household baseline decile, people-weighted, by equivalised BHC income."""
    y, w = st.base["equiv_hbai_household_net_income"], st.base["hh_w"] * st.base["hh_n"]
    order = np.argsort(y, kind="stable")
    cw = np.cumsum(w[order])
    rank = np.empty(len(y))
    rank[order] = cw / cw[-1]
    return np.clip(np.ceil(rank * 10).astype(int), 1, 10)


def paired(st, new, p, spells, pair, alpha):
    """Yield (b, household weight, outcome without, outcome with the reform)."""
    args = (p, spells, ev.UC_Q, ev.JSA_TAKEUP, pair, alpha)
    if new is not None:
        for (wt, o), (_, r) in zip(ev.combos(st, *args), ev.combos(new, *args), strict=True):
            yield wt, o, r
        return
    fac, fac_a = factors(st)
    keys = [(0, 12)] + [(b, int(s)) for b in range(1, 2 ** st.K) for m in (1 - ev.UC_Q, ev.UC_Q)
                        for j in (1 - ev.JSA_TAKEUP, ev.JSA_TAKEUP) for s, ws in spells.items() if m * j * ws > 0]
    for (b, s), (wt, o) in zip(keys, ev.combos(st, *args), strict=True):
        yield wt, o, add_transfer(o, r1_transfer(st, b, s), fac, fac_a)


def compare(st, new, pair, rule="exposure", spells=None, boot=200) -> dict:
    """Reform minus no reform in the shocked world; ``new`` None means R1."""
    spells = spells or engine.SPELL_WEIGHTS
    p = ev.probabilities(st, rule)
    alpha = (ev.account(st, p, spells)["dividend_factor"] - 1) / (pair[1].cfg["dividend_factor"] - 1)
    w, n = st.base["hh_w"], st.base["hh_n"]
    cost, pb, pa, gain = (np.zeros(st.n_hh) for _ in range(4))
    first, vals, valr, wts = None, [], [], []
    fac, _ = factors(st)
    for wt, o, r in paired(st, new, p, spells, pair, alpha):
        g = np.divide(r["eq"] - o["eq"], fac, out=np.zeros(st.n_hh), where=fac > 0)
        cost += wt * (o["gov"] - r["gov"])
        pb += wt * ((r["eq"] < r["thr"]) * 1.0 - (o["eq"] < o["thr"]))
        pa += wt * ((r["eqa"] < r["thra"]) * 1.0 - (o["eqa"] < o["thra"]))
        gain += wt * g
        if first is None:  # nobody displaced
            first = {"cost": wt * (o["gov"] - r["gov"]), "full": o["gov"] - r["gov"],
                     "pov": (r["eq"] < r["thr"]) * 1.0 - (o["eq"] < o["thr"])}
        k = wt * w > 0
        vals.append(o["eq"][k]), valr.append(r["eq"][k]), wts.append((w * n * wt)[k])
    wts = np.concatenate(wts)
    dec, pop = person_deciles(st), w * n
    out = {"cost_bn": float(w @ cost / 1e9), "pov_bhc_pp": float(100 * pop @ pb / pop.sum()),
           "pov_ahc_pp": float(100 * pop @ pa / pop.sum()),
           "gini_pp": float(100 * (engine.gini(np.concatenate(valr), wts) - engine.gini(np.concatenate(vals), wts))),
           "cost_to_households_without_job_loss_bn": float(w @ first["cost"] / 1e9),
           "no_shock_cost_bn": float(w @ first["full"] / 1e9),
           "no_shock_pov_bhc_pp": float(100 * pop @ first["pov"] / pop.sum()),
           "decile_share_pct": {int(d): float(100 * (w * gain)[dec == d].sum() / (w @ gain)) for d in range(1, 11)}}
    out["cost_per_point_bhc_bn"] = -out["cost_bn"] / out["pov_bhc_pp"]
    rng, draws = np.random.default_rng(20261226), []
    for _ in range(boot):
        m = np.bincount(rng.integers(0, st.n_hh, st.n_hh), minlength=st.n_hh)
        c, q = float((m * w) @ cost / 1e9), float(100 * (m * pop) @ pb / (m * pop).sum())
        draws.append((c, q, -c / q))
    out["sampling_se"] = dict(zip(("cost_bn", "pov_bhc_pp", "cost_per_point_bhc_bn"),
                                  np.std(draws, axis=0, ddof=1).tolist()))
    return out


def complete(root: Path, name: str, K: int) -> bool:
    keys = ["s00_all"] + [f"s{b:02d}_{m}_{k}" for b in range(1, 2 ** K) for m in ("flag", "claim")
                          for k in ["re", "out", "out_jsa"] + [f"{t}{s}" for t in ("tax", "taxnj") for s in (3, 6, 9, 12)]]
    return all((root / name / f"{k}.npz").exists() for k in keys)


def score(path: str, root: Path = OUT_ROOT) -> None:  # pragma: no cover - needs the runs
    full = ev.Setting(BASE, root)
    pair = (full, ev.Setting("src_f115", root))
    res = {"shock": {}, "reforms": {}}
    for K in (3, 4):
        st = copy.copy(full)
        st.K = K
        res["shock"][f"K{K}"] = {k: v for k, v in ev.evaluate(st, pair).items() if isinstance(v, float)}
        out = res["reforms"][f"K{K}"] = {f"R1_{r}": compare(st, None, pair, r) for r in ("exposure", "junior", "uniform")}
        out["R1_12_months"] = compare(st, None, pair, spells={12: 1.0})
        for r, name in NAMES.items():
            if not complete(root, name, K):
                continue
            new = ev.Setting(name, root)
            new.K = K
            for k in st.pp:
                assert np.array_equal(st.pp[k], new.pp[k]), k
            out[f"{r}_exposure"] = compare(st, new, pair)
            out[f"{r}_12_months"] = compare(st, new, pair, spells={12: 1.0})
    from uk_ai_study.checkpoint import certified_data_build_id, code_fingerprint
    res["_metadata"] = {"certified_data_build_id": certified_data_build_id(),
                        "code_fingerprint": code_fingerprint(Path(__file__)),
                        "settings": {BASE: ev.SETTINGS[BASE], "reforms": reforms()}}
    Path(path).write_text(json.dumps(res, indent=2))
    print("wrote", path)


def main(argv):  # pragma: no cover
    if argv[0] == "score":
        return score(argv[1])
    keys = None
    if argv[0] == "check":
        # no reform: must reproduce the saved main-case arrays exactly
        name, reform, keys = "pol_check", None, ["s00_all", "s01_claim_tax12"]
    else:
        name, reform = NAMES[argv[1]], reforms()[argv[1]]
        keys = argv[2:] or None
        print(json.dumps(reform), flush=True)
    ev.SETTINGS[name] = dict(ev.SETTINGS[BASE])
    with with_reform(reform):
        ev.run_setting(name, keys)
    if argv[0] == "check":
        for k in keys + ["persons", "baseline_flag"]:
            x, y = np.load(OUT_ROOT / BASE / f"{k}.npz"), np.load(OUT_ROOT / name / f"{k}.npz")
            assert set(x.files) == set(y.files) and all(np.array_equal(x[f], y[f]) for f in x.files), k
        print("CHECK PASSED: identical to", BASE, flush=True)


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1:])
