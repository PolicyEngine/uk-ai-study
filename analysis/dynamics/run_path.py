"""Remote driver for the multi-year cohort engine (item B).

Builds, for each year of a scenario path, the household state simulations the
engine's weights read, through the shared constructor
``uk_ai_study.shocks.build_shocked_simulation`` (as statesim/run.py does), and
summarises them with the engine's exact expectations. Remote only: every mode
except ``--gate-statesim`` loads Microcosm. Never run on the author's laptop.

Modes (docs/dynamics/engine.md, docs/dynamics/GATES.md):

  --plan        person arrays only (one baseline load per period, no shocked
                simulations): coverage gaps, closed-account path, run counts.
  (default)     simulations for the requested years, resumable.
  --smoke       one year, single 7% cohort, dynamics off, statesim's person-order
                ranks, single-displacement masks at K=4, dividend factor 1.00
                (57 runs plus the baseline); then ``--compare-smoke`` checks them
                like-for-like against statesim's saved central_f100 arrays for
                the same states (gate G1b).
  --summarise   expected cost, poverty and Gini per year from saved runs.
  --gate-statesim  gate G1a: engine weights on statesim's saved central arrays
                must reproduce statesim.results.evaluate (no simulations).

C, E and F are stubs until wave 2: dynamics "off" (statesim spells) or
"hazard" (round-4 UNEM01 hazards), statesim's closed account, constant q'.
"""
from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis"))

from statesim import engine as se  # noqa: E402
from uk_ai_study.dynamics import engine as de  # noqa: E402
from uk_ai_study.dynamics import paths as dp  # noqa: E402

ARRAY_ROOT = Path.home() / "uk-ai-study-rescue" / "dynamics-arrays"
SUMMARY_ROOT = ROOT / "dynamics_results" / "run_path"
RUN_TYPES = ("out_jsa", "out", "re", "tax3", "tax6", "tax9", "tax12")
MASKS = {"single": de.single_masks, "pair": de.pair_masks, "full": de.full_masks}


def dynamics(name: str):
    if name == "off":
        return de.SpellWeightsDynamics()
    if name == "hazard":
        return de.HazardDynamics(de.hazard_state_probabilities())
    raise ValueError(name)


def _set_checked(sim, var, values, period):  # pragma: no cover - needs Microcosm
    sim.set_input(var, period, values)
    got = np.asarray(sim.calculate(var, period=period).values)
    if not np.array_equal(got.astype(np.asarray(values).dtype), np.asarray(values)):
        raise RuntimeError(f"{var}: set_input not applied")


def load_year(period: int):  # pragma: no cover - needs Microcosm
    """Baseline simulation and the person arrays the engine and runs need."""
    from uk_ai_study import shocks
    from uk_ai_study.data import microsimulation
    from uk_ai_study.runner import build_person_table

    sim = microsimulation()
    persons = build_person_table(sim, period)
    c = lambda v, m: sim.calculate(v, period=period, map_to=m).values  # noqa: E731
    hh_ids, p_hh = c("household_id", "household"), c("person_household_id", "person")
    pos = {h: i for i, h in enumerate(hh_ids)}
    hh_index = np.array([pos[h] for h in p_hh])
    sector = np.asarray(c("employment_sector", "person")).astype(str)
    employed, weight, _, group = shocks._employee_groups(persons)
    d = dict(sim=sim, persons=persons, hh_index=hh_index, n_hh=len(hh_ids), weight=weight, group=group,
             employed=employed, eligible=employed & (sector != "PUBLIC"),
             age=persons["age"].to_numpy(float), earnings=persons["employment_income"].to_numpy(float),
             exposure=persons["exposure"].to_numpy(float),
             complementarity=persons["complementarity"].to_numpy(float),
             dividends=persons["dividend_income"].to_numpy(float),
             employer_ni=np.asarray(c("ni_employer", "person"), float),
             employer_pension=np.asarray(c("employer_pension_contributions", "person"), float),
             person_bu=c("person_benunit_id", "person"), bu_id=c("benunit_id", "benunit"),
             base_flags=np.asarray(c("would_claim_uc", "benunit"), bool),
             base_jsa=np.asarray(c("jsa_contrib_reported", "person"), float),
             arrays={v: c(v, "person") for v in list(shocks.TRANSITION_ZEROED_VARIABLES) + ["employment_status"]})
    return d


def build_engine(d: dict, path: dp.ScenarioPath, args) -> tuple[de.CohortEngine, np.ndarray]:
    """Engine for a path on one period's person arrays.

    Weights scale uniformly between periods (ONS population growth), so the
    inclusion probabilities, cohorts and ranks are the same in every year.
    """
    kw = dict(weight=d["weight"], eligible=d["eligible"], employed=d["employed"], group=d["group"],
              exposure=d["exposure"], age=d["age"], earnings=d["earnings"])
    incl = lambda c: de.rule_probabilities(args.rule, c, **kw)  # noqa: E731
    cohorts = de.cohort_probabilities(incl, path.cumulative)
    rank = (se.within_household_rank(d["hh_index"], d["eligible"]) if args.rank == "person"
            else de.rank_by_probability(d["hh_index"], d["eligible"], cohorts.sum(axis=0)))
    people = de.People(d["hh_index"], d["weight"], d["eligible"], d["age"], d["n_hh"])
    return de.CohortEngine(people, cohorts, rank, args.K, dynamics(args.dynamics),
                           masks=MASKS[args.masks](args.K)), rank


def year_plan(eng: de.CohortEngine, d: dict, path, t: int) -> dict:
    acc = eng.account(t, path, earnings=d["earnings"], employer_ni=d["employer_ni"],
                      employer_pension=d["employer_pension"], complementarity=d["complementarity"],
                      baseline_dividends=float((d["weight"] * d["dividends"]).sum()))
    keys = [k for k, _ in eng.weights(t)]
    pfs = sorted({st.pay_factor for _, _, st in keys if st is not None and st.months_out < 12})
    return {"year": path.years[t], "period": path.simulation_period(t), "projection": path.is_projection(t),
            "cumulative": path.cumulative[t], "survivor_uplift": path.survivor_uplift(t),
            "coverage": eng.coverage(t), "account": acc, "pay_factors": pfs,
            "unemployed": eng.unemployed(t), "runs": sorted(de.runs_needed(keys), key=str)}


def run_args(args, t: int) -> dict:
    """The settings a year's saved arrays depend on (checked on resume)."""
    return {"K": args.K, "masks": args.masks, "dynamics": args.dynamics, "t": t, "rank": args.rank,
            "rule": args.rule, "path": args.path, "dividend_factor": args.dividend_factor}


def run_year(d: dict, eng: de.CohortEngine, rank, path, t: int, out: Path, args) -> None:  # pragma: no cover
    import displaced_takeup_runs as tk
    from statesim.run import outcomes
    from uk_ai_study import shocks
    import policyengine_uk

    period = path.simulation_period(t)
    out.mkdir(parents=True, exist_ok=True)
    plan = year_plan(eng, d, path, t)
    if len(plan["pay_factors"]) > 1:
        raise NotImplementedError("lag-varying pay factors need one 're' run per factor (wave 2)")
    pf = plan["pay_factors"][0] if plan["pay_factors"] else 1 - se.REEMPLOYMENT_PENALTY
    if args.dividend_factor is not None:  # override (smoke at 1.00 against central_f100)
        plan["account"]["dividend_factor_ex_ante"] = plan["account"]["dividend_factor"]
        plan["account"]["dividend_factor"] = args.dividend_factor
    prev = out / "plan.json"
    if prev.exists() and json.loads(prev.read_text()).get("args") != run_args(args, t):
        raise RuntimeError(f"{out} holds arrays from other settings; use another --out")
    plan["args"] = run_args(args, t)
    prev.write_text(json.dumps({**plan, "runs": [list(r) for r in plan["runs"]]}, indent=2, default=float))
    hh_index, n_hh, K = d["hh_index"], d["n_hh"], eng.K
    np.savez_compressed(out / "engine.npz", cohorts=eng.cohorts, rank=rank, hh_index=hh_index,
                        weight=d["weight"], eligible=d["eligible"], age=d["age"])
    base = d["sim"]
    c = lambda v, m: base.calculate(v, period=period, map_to=m).values  # noqa: E731
    if not (out / "baseline_flag.npz").exists():
        np.savez_compressed(out / "baseline_flag.npz", hh_w=c("household_weight", "household"),
                            hh_n=c("household_count_people", "household"), **outcomes(base, hh_index, n_hh, period))
    params = policyengine_uk.CountryTaxBenefitSystem().parameters(f"{period}-01-01")
    jp = params.gov.dwp.JSA.contrib
    lel = float(params.gov.hmrc.national_insurance.class_1.thresholds.lower_earnings_limit)
    award52 = tk.jsa_award(d["age"], tk.jsa_eligible(d["age"], d["earnings"], d["eligible"], lel),
                           float(jp.amount_over_25), float(jp.amount_18_24), weeks=52)
    el, w, e = d["eligible"], d["weight"], d["earnings"]
    th = d["complementarity"]
    th_bar = float((th * w)[el].sum() / w[el].sum())
    upl = path.survivor_uplift(t) * th / th_bar * e
    fac = plan["account"]["dividend_factor"]
    for b, m, rt in plan["runs"]:
        key = f"s{b:02d}_{m}_{rt}"
        if (out / f"{key}.npz").exists():
            continue
        t0 = time.time()
        mask = se.state_mask(rank, b, K)
        surv = np.where(el & ~mask, e + upl, np.where(mask, 0.0, e))
        if rt == "re":
            pay, work = np.where(mask, pf * e, surv), 1.0
        elif rt.startswith("tax"):
            s = int(rt[3:])
            pay, work = np.where(mask, (12 - s) / 12 * pf * e, surv), (12 - s) / 12
        else:
            pay, work = np.where(mask, 0.0, surv), 0.0
        tab = d["persons"].copy()
        tab["employment_income"] = np.where(d["employed"], pay, tab["employment_income"].to_numpy(float))
        tab["displaced"] = mask & (work == 0)
        tab["dividend_income"] = d["dividends"] * fac
        sim = shocks.build_shocked_simulation(None, tab, period, base_arrays=d["arrays"])
        if 0 < work < 1:
            for v in shocks.TRANSITION_ZEROED_VARIABLES:
                vals = np.asarray(d["arrays"][v], float).copy()
                vals[mask] *= work
                sim.set_input(v, period, vals)
        if m == "claim":
            d_bu = np.isin(d["bu_id"], np.unique(d["person_bu"][mask]))
            _set_checked(sim, "would_claim_uc", d["base_flags"] | d_bu, period)
        jsa_months = 12 if rt == "out_jsa" else (min(int(rt[3:]), 6) if rt.startswith("tax") else 0)
        if jsa_months:
            sim.set_input("jsa_contrib_reported", period, np.where(mask, award52 * jsa_months / 12, d["base_jsa"]))
        np.savez_compressed(out / f"{key}.npz", **outcomes(sim, hh_index, n_hh, period))
        del sim, tab
        gc.collect()
        print(f"[{path.years[t]}] {key} {time.time() - t0:.1f}s", flush=True)
    (out / "DONE").write_text(time.strftime("%F %T"))


def summarise_year(out: Path, q: float = se.TAKEUP_Q) -> dict:
    """Expected outcomes of one year from its saved runs (no simulations)."""
    from statesim import results as sr

    plan = json.loads((out / "plan.json").read_text())
    z = dict(np.load(out / "engine.npz"))
    base = dict(np.load(out / "baseline_flag.npz"))
    n_hh = len(base["hh_w"])
    people = de.People(z["hh_index"], z["weight"], z["eligible"].astype(bool), z["age"], n_hh)
    args = plan.get("args", {})
    K = int(args.get("K", 4))
    eng = de.CohortEngine(people, z["cohorts"], z["rank"], K, dynamics(args.get("dynamics", "off")),
                          masks=MASKS[args["masks"]](K), q=q)
    t = int(args["t"])
    cache: dict = {}

    def lookup(b, m, run):
        k = f"s{b:02d}_{m}_{run}"
        if k not in cache:
            cache[k] = dict(np.load(out / f"{k}.npz"))
        return cache[k]

    st = type("S", (), {"base": base, "n_hh": n_hh})()
    total = np.zeros(n_hh)

    def checked():
        for key, w in eng.weights(t):
            total[:] += w
            yield key, w

    res = sr.summarise(st, de.outcome_stream(checked(), lookup))
    # gate U1: statesim's SPELL_WEIGHTS sum to 0.999999 and are used unnormalised
    tol = 1e-12 + (abs(1 - sum(se.SPELL_WEIGHTS.values())) if args.get("dynamics") == "off" else 0.0)
    if np.abs(total - 1).max() > tol:
        raise RuntimeError(f"household weights do not sum to one (max error {np.abs(total - 1).max():.2e})")
    res["cost_bn"] -= plan["account"]["corporation_tax"] / 1e9
    res.update(year=plan["year"], projection=plan["projection"], coverage=plan["coverage"])
    return res


def gate_statesim(rule: str = "exposure") -> dict:  # pragma: no cover - needs statesim's saved arrays
    """G1a: engine weights on statesim's saved central arrays == statesim.results.evaluate."""
    from statesim import results as sr

    f100, f115 = sr.Setting("central_f100"), sr.Setting("central_f115")
    sw = {str(k): v for k, v in se.SPELL_WEIGHTS.items()}
    ref = sr.evaluate(f100, f115, rule, sw, se.TAKEUP_Q)
    p = sr.rule_probabilities(f100, rule)
    pp = f100.pp
    people = de.People(pp["hh_index"], pp["weight"], pp["eligible"].astype(bool), pp["age"], f100.n_hh)
    acc = sr.closed_account(f100, p, sw, f100.cfg["penalty"])
    fa, fb = f100.cfg["dividend_factor"], f115.cfg["dividend_factor"]
    alpha = (acc["dividend_factor"] - fa) / (fb - fa)
    if not fa <= acc["dividend_factor"] <= fb:  # gate G6
        raise RuntimeError(f"dividend factor {acc['dividend_factor']:.4f} outside [{fa}, {fb}]: no extrapolation")

    def stream(masks, alpha=alpha):
        eng = de.CohortEngine(people, p[None, :], pp["rank"], f100.K, de.SpellWeightsDynamics(), masks=masks)
        for (b, m, st), w in eng.weights(0):
            oa = de.household_outcome(lambda r: f100.run(f"s{b:02d}_{m}_{r}"), st)
            if not alpha:
                yield w, oa
                continue
            ob = de.household_outcome(lambda r: f115.run(f"s{b:02d}_{m}_{r}"), st)
            yield w, {k: oa[k] + alpha * (ob[k] - oa[k]) for k in oa}

    got = sr.summarise(f100, stream(de.full_masks(f100.K)))
    single = sr.summarise(f100, stream(de.single_masks(f100.K)))
    single_f100 = sr.summarise(f100, stream(de.single_masks(f100.K), alpha=0.0))  # G1b reference
    for r in (got, single, single_f100):
        r["cost_bn"] -= acc["corporation_tax"] / 1e9
    names = ("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "gini_change_pp")
    diff = {k: got[k] - ref[k] for k in names}
    ok = all(abs(v) <= 1e-9 * max(1.0, abs(ref[k])) for k, v in diff.items())
    return {"pass": ok, "engine": got, "statesim": {k: ref[k] for k in names}, "diff": diff,
            "single_mask_truncation": {k: single[k] - got[k] for k in names},
            "single_mask_f100": {k: single_f100[k] for k in names}}


def compare_smoke(out: Path, tol=None) -> dict:  # pragma: no cover - needs both sets of saved arrays
    """G1b: smoke runs (dividend factor 1.00) vs statesim's saved central_f100
    arrays for the same states, run for run (same model version required)."""
    from statesim import results as sr

    tol = tol or {"gov_balance": 1.0, "hbai_household_net_income": 1.0}
    f100 = sr.Setting("central_f100")
    plan = json.loads((out / "plan.json").read_text())
    f = plan["account"]["dividend_factor"]
    if abs(f - f100.cfg["dividend_factor"]) > 1e-12:
        raise RuntimeError(f"smoke ran at dividend factor {f}, not central_f100's {f100.cfg['dividend_factor']}")
    worst = {}
    for b, m, rt in plan["runs"]:
        k = f"s{b:02d}_{m}_{rt}"
        mine, ref = dict(np.load(out / f"{k}.npz")), f100.run(k)
        worst[k] = {x: float(np.abs(mine[x] - ref[x]).max()) for x in tol}
    ok = all(v[x] <= tol[x] for v in worst.values() for x in tol)
    return {"pass": ok, "max_abs_diff_by_run": worst, "dividend_factor": f}


def parse(argv):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--path", default="linear", choices=sorted(dp.PATHS))
    a.add_argument("--years", type=int, nargs="*", help="calendar years to run (default: all in the path)")
    a.add_argument("--K", type=int, default=4)
    a.add_argument("--masks", default="pair", choices=sorted(MASKS))
    a.add_argument("--rank", default="risk", choices=["risk", "person"])
    a.add_argument("--rule", default="exposure")
    a.add_argument("--dynamics", default="off", choices=["off", "hazard"])
    a.add_argument("--out", type=Path, default=ARRAY_ROOT)
    a.add_argument("--dividend-factor", type=float, default=None,
                   help="override the ex ante dividend factor (the smoke uses 1.00)")
    for flag in ("--plan", "--smoke", "--summarise", "--gate-statesim", "--compare-smoke"):
        a.add_argument(flag, action="store_true")
    args = a.parse_args(argv)
    if args.smoke or args.compare_smoke:
        args.path, args.years, args.dynamics, args.rank, args.K = "single_cohort", [2027], "off", "person", 4
        args.masks, args.dividend_factor = "single", 1.0
    return args


def main(argv=None) -> None:  # pragma: no cover - remote
    args = parse(sys.argv[1:] if argv is None else argv)
    path = dp.PATHS[args.path]()
    smoke = args.smoke or args.compare_smoke
    name = "smoke" if smoke else f"{args.path}_{args.rule}_{args.dynamics}_{args.masks}K{args.K}_{args.rank}"
    root = args.out / name
    SUMMARY_ROOT.mkdir(parents=True, exist_ok=True)
    if args.gate_statesim:
        res = gate_statesim(args.rule)
        (SUMMARY_ROOT / "gate_G1a.json").write_text(json.dumps(res, indent=2))
        print(json.dumps(res, indent=2))
        return
    if args.compare_smoke:
        res = compare_smoke(root / "2027")
        (SUMMARY_ROOT / "gate_G1b.json").write_text(json.dumps(res, indent=2))
        print("G1b pass:", res["pass"])
        return
    ts = [t for t, y in enumerate(path.years) if not args.years or y in args.years]
    if args.summarise:
        res = [summarise_year(root / str(path.years[t])) for t in ts]
        (SUMMARY_ROOT / f"{name}_summary.json").write_text(json.dumps(res, indent=2, default=float))
        print(json.dumps(res, indent=2, default=float))
        return
    loaded: dict = {}
    plans = []
    for t in ts:
        period = path.simulation_period(t)
        if period not in loaded:
            loaded.clear()
            gc.collect()
            loaded[period] = load_year(period)
        d = loaded[period]
        eng, rank = build_engine(d, path, args)
        if args.plan:
            p = year_plan(eng, d, path, t)
            p["n_runs"] = len(p.pop("runs")) + 1  # plus the baseline
            plans.append(p)
            print(json.dumps(p, default=float), flush=True)
            continue
        out = root / str(path.years[t])
        if (out / "DONE").exists():
            if json.loads((out / "plan.json").read_text()).get("args") != run_args(args, t):
                raise RuntimeError(f"{out} is done under other settings; use another --out")
            print(f"[{path.years[t]}] already done", flush=True)
            continue
        run_year(d, eng, rank, path, t, out, args)
    if args.plan:
        (SUMMARY_ROOT / f"{name}_plan.json").write_text(json.dumps(plans, indent=2, default=float))


if __name__ == "__main__":
    main()
