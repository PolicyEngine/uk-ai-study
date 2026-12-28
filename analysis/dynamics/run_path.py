"""Remote driver for the multi-year cohort engine (item B).

MAIN CASE (20 December 2026): ``--preset main2026`` sets everything to match the
static model (docs/dynamics/LONG_RUN.md, "Main case aligned with the static
model"). ``--preset main2026 --families`` lists the array sets and run counts
without loading data; ``--plan`` adds the account and coverage on the data; with
neither, it runs the requested years and scores each one when it is done. The
rest of this text describes the earlier modes, which are unchanged.

Builds, for each year of a scenario path, the household state simulations the
engine's weights read, through the shared constructor
``uk_ai_study.shocks.build_shocked_simulation`` (as statesim/run.py does), and
summarises them with the engine's exact expectations. Remote only: every mode
except ``--gate-statesim`` and ``--gate-spells`` loads Microcosm.

Modes (docs/dynamics/engine.md, docs/dynamics/GATES.md):

  --plan        person arrays only (one baseline load per period, no shocked
                simulations): coverage gaps, the closed account under the three
                pre-registered closures, unemployed and inactive stocks, run
                counts. ``--inactive-share`` takes several values here, each
                planned on the same baseline load.
  (default)     simulations for the requested years, resumable. Each run is
                made at two bracketing dividend factors (``--factors``, default
                0.95 and 1.20) so one set of arrays scores closures round4 and
                (a) by interpolation; closure (b) changes survivor pay and needs
                its own arrays.
  --smoke       one year, single 7% cohort, dynamics off, statesim's person-order
                ranks, single-displacement masks at K=4, dividend factor 1.00
                (57 runs plus the baseline); then ``--compare-smoke`` checks them
                like-for-like against statesim's saved central_f100 arrays for
                the same states (gate G1b).
  --summarise   expected cost, poverty and Gini per year from saved runs.
  --gate-statesim  gate G1a: engine weights on statesim's saved central arrays
                must reproduce statesim.results.evaluate (no simulations); also
                the single- and pair-mask truncation against full masks.
  --gate-spells engine + item C on a single 7% cohort on statesim's saved
                central arrays, against dynamics_results/spells_round4/rerun.json.

Dynamics: "hazard" (default) is item C's ``spells.state_probabilities``
through ``HazardDynamics``; "off" is statesim's spells; "hazard-stub" the
round-4 hazards without inactivity. The closed account is item E's
``closure.account``. Take-up (``--takeup``, in ``--plan`` and ``--summarise``):
"constant" (default) is round 4's q' = 0.75 for every household with a
displaced member, which every earlier recorded result uses; "f" is item F's
``takeup.claim_probability`` evaluated per (mask, year state), with F's
entitlement read from the paired claim- and flag-mode runs
(``engine.key_takeup_inputs``), its named q' (``--takeup-setting``) and its
entitlement gradient (``--takeup-elasticity``, sensitivity only). Take-up
enters neither the closed account nor the simulations, so it is chosen when
scoring: ``--plan`` only records it, and the saved arrays score any setting.

Closed-account parameters (``--payout``, ``--uk-share``, ``--kappa``,
``--price-share``, ``--price-phase-years``; docs/dynamics/closure.md): unset,
each closure keeps its own defaults (``ClosureParams()`` for round4, a and b,
which every earlier recorded result uses; ``closure.C_PARAMS`` for c). They
move only the account (profit, corporation tax, dividend factor, price line),
never survivor pay under round4, a and b, so the saved arrays score them by
interpolation at the new dividend factor (gate G6 still refuses to
extrapolate). Output names and metadata change only off the defaults.

Closure (c) (``--closure c``, NOT pre-registered; literature review
2026-12-09): (a)'s base, survivor uplift ``rho * kappa * S^a`` (``--rho``,
``--kappa``), price pass-through phased in, profit at s = 0.25. Its survivor pay
depends on the product rho * kappa only, so it needs its own arrays per distinct
rho * kappa (family ``uc-rk<rho*kappa>``, 0.045 at the defaults), which like
round4/(a) arrays do not depend on the dynamics. Price pass-through reaches households as a uniform price-level
deflator: poverty lines are scaled by ``1 - d``, with ``d`` = price line x
``--price-household-share`` (default 0) / baseline aggregate household net income (BHC),
which is the same as deflating equivalised BHC and AHC income. It leaves the
Gini and the nominal cost unchanged and moves poverty only against the runs'
fixed lines (docs/dynamics/closure.md, "Price pass-through and household
incomes").

``--hazard-scale`` (scoring only): item C's ``hazard_scale`` (multiplies every
exit hazard), the duration half of the recession sensitivity. Round4/(a) arrays
score it; the penalty half (15-20%) is baked into the runs' re-employment pay
and needs new simulations.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis"))

from statesim import engine as se  # noqa: E402
from uk_ai_study.dynamics import closure as ec  # noqa: E402
from uk_ai_study.dynamics import engine as de  # noqa: E402
from uk_ai_study.dynamics import maincase as mc  # noqa: E402
from uk_ai_study.dynamics import paths as dp  # noqa: E402

ARRAY_ROOT = Path.home() / "uk-ai-study-rescue" / "dynamics-arrays"
SUMMARY_ROOT = ROOT / "dynamics_results" / "run_path"
RUN_TYPES = ("out_jsa", "out", "re", "tax3", "tax6", "tax9", "tax12")
MASKS = {"single": de.single_masks, "pair": de.pair_masks, "pairs3": de.top3_pair_masks, "full": de.full_masks}
CLOSURES = ("round4", "a", "b", "c")
#: the three closures pre-registered with Fable 5.2 (GATES.md); (c) is not
PRE_REGISTERED = ("round4", "a", "b")
#: (--flag attribute, ClosureParams field, short name used in output tags)
PARAM_FLAGS = (("payout", "payout", "payout"), ("uk_share", "uk_share", "s"), ("kappa", "kappa", "k"),
               ("price_share", "pi", "pi"), ("price_phase_years", "pi_phase_years", "piN"))
#: bracketing dividend factors for path runs (GATES.md, "Design consequence")
FACTORS = (0.95, 1.20)
NAMES = ("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "gini_change_pp")
TAKEUP = ("constant", "f")
#: dividend factors of the main case. The lower one is the baseline itself, so
#: the response is measured from where no dividend changes; the upper one is the
#: static model's, and no row of either path reaches it (``--plan``)
MAIN_FACTORS = (1.00, 1.15)
MAIN_YEARS = (2027, 2028, 2029, 2030, 2031)
#: main path, and the slower one that UK firms expect (shown beside it)
MAIN_PATHS = ("linear", "survey")
PRESETS = {"main2026": dict(path="linear", years=list(MAIN_YEARS), K=4, masks="pairs3", rank="risk", rule="exposure",
                            dynamics="hazard", factors=list(MAIN_FACTORS))}


# ------------------------------------------------------------------ settings
def inactive_value(tag: str):
    """``--inactive-share`` value: 'default' (C's derived share), 'x02' (raw X02) or a number."""
    from uk_ai_study.dynamics import spells

    if tag == "default":
        return None
    if tag == "x02":
        return spells.x02_split()["inactive_share"]
    return float(tag)


def dyn_settings(args, inactive: str | None = None) -> dict:
    """The dynamics settings saved with a run and used to rebuild it."""
    if args.dynamics != "hazard":
        return {"dynamics": args.dynamics}
    out = {"dynamics": "hazard", "inactive_share": inactive or args.inactive_share[0],
           "age_bands": args.age_bands, "jsa": args.jsa}
    if getattr(args, "hazard_scale", 1.0) != 1.0:  # recorded only off the default
        out["hazard_scale"] = float(args.hazard_scale)
    if getattr(args, "immediate_share", 0.0):  # only when set, so earlier names and records do not change
        out["immediate_share"] = float(args.immediate_share)
    if getattr(args, "penalty", None) is not None:  # only when set
        out["penalty"] = float(args.penalty)
    return out


def dyn_tag(s: dict) -> str:
    if s["dynamics"] != "hazard":
        return s["dynamics"]
    hs = f"-hs{s['hazard_scale']:g}" if "hazard_scale" in s else ""
    j = f"-j{s['immediate_share']:g}" if s.get("immediate_share") else ""
    pen = f"-pen{s['penalty']:g}" if "penalty" in s else ""
    return f"hazard-i{s['inactive_share']}-{s['age_bands']}-jsa{s['jsa']}{hs}{j}{pen}"


def dynamics(s):
    """Dynamics object from saved settings (a dict, or a bare name for old plans)."""
    s = {"dynamics": s} if isinstance(s, str) else s
    name = s["dynamics"]
    if name == "off":
        return de.SpellWeightsDynamics()
    if name == "hazard-stub":
        return de.HazardDynamics(de.hazard_state_probabilities(), jsa=s.get("jsa", "unemployed"))
    if name == "hazard":
        kw = {"hazard_scale": float(s["hazard_scale"])} if "hazard_scale" in s else {}
        sp = de.spells_state_probabilities(by_age=s.get("age_bands", "all") == "by-age",
                                           inactive_share=inactive_value(str(s.get("inactive_share", "default"))),
                                           **kw)
        pen = {} if "penalty" not in s else {"pay_factor": (lambda lag, p=float(s["penalty"]): 1 - p)}
        return de.HazardDynamics(sp, jsa=s.get("jsa", "unemployed"), immediate_share=s.get("immediate_share", 0.0),
                                 **pen)
    raise ValueError(name)


def takeup_settings(args) -> dict | None:
    """Take-up settings for scoring: None for the constant q', else item F's."""
    if getattr(args, "takeup", "constant") == "constant":
        return None
    from uk_ai_study.dynamics import takeup as tk

    return {"takeup": "f", "setting": args.takeup_setting, "q": tk.SETTINGS[args.takeup_setting],
            "elasticity": float(args.takeup_elasticity)}


def takeup_tag(s: dict | None) -> str:
    """Suffix of output names; empty for the constant q', so earlier names do not change."""
    if s is None:
        return ""
    return f"_takeupf-{s['setting']}" + (f"-e{s['elasticity']:g}" if s["elasticity"] else "")


def factors_of(args) -> tuple[float, ...]:
    return (args.dividend_factor,) if args.dividend_factor is not None else tuple(args.factors)


def closure_params(args, closure: str) -> ec.ClosureParams:
    """Account parameters of a closure: its defaults with any flags set on top."""
    base = ec.C_PARAMS if closure == "c" else ec.ClosureParams()
    over = {f: getattr(args, a) for a, f, _ in PARAM_FLAGS if getattr(args, a, None) is not None}
    return base.with_(**over) if over else base


def rho_of(args) -> float:
    """Closure (c)'s rho (default closure.RHO_C)."""
    return ec.RHO_C if getattr(args, "rho", None) is None else float(args.rho)


def params_tag(args) -> str:
    """Suffix of output names for account parameters off the closure's defaults
    (empty at the defaults, so earlier names do not change)."""
    base = ec.C_PARAMS if args.closure == "c" else ec.ClosureParams()
    got = closure_params(args, args.closure)
    tag = "".join(f"_{short}{getattr(got, f):g}" for _, f, short in PARAM_FLAGS
                  if getattr(got, f) != getattr(base, f))
    if getattr(args, "price_household_share", 0.0) != 0.0:
        tag += f"_pihh{args.price_household_share:g}"
    return tag


def uplift_family(closure: str, kappa: float | None = None, rho: float | None = None) -> str:
    """Closures round4 and (a) pay survivors the same; (b) needs its own arrays;
    (c) pays rho * kappa * S^a, so its arrays are keyed on the product rho * kappa."""
    if closure == "b":
        return "ub"
    if closure == "c":
        return f"uc-rk{rho_kappa(kappa, rho):g}"
    return "u4"


def rho_kappa(kappa: float | None = None, rho: float | None = None) -> float:
    """Closure (c)'s gross pass-through rho * kappa (survivor uplift / S^a)."""
    k = ec.C_PARAMS.kappa if kappa is None else kappa
    r = ec.RHO_C if rho is None else rho
    return round(r * k, 12)


def family_of(args) -> str:
    return uplift_family(args.closure, closure_params(args, args.closure).kappa, rho_of(args))


def run_name(args, inactive: str | None = None) -> str:
    """Array directory. Round-4/(a) arrays do not depend on the dynamics (the
    full run set is simulated and survivors get u_t), so the dynamics are
    chosen when summarising; closure (b) arrays carry their dynamics tag."""
    if args.smoke or args.compare_smoke:
        return "smoke"
    stem = f"{args.path}_{args.rule}_{args.masks}K{args.K}_{args.rank}"
    fam = family_of(args)
    if fam != "ub":  # round4/(a) and (c) arrays do not depend on the dynamics, except the pay penalty
        pen = getattr(args, "penalty", None)
        return f"{stem}_{fam}" + ("" if pen is None else f"_pen{pen:g}")
    return f"{stem}_{dyn_tag(dyn_settings(args, inactive))}_ub"


def plan_name(args, inactive: str | None = None) -> str:
    return (f"{args.path}_{args.rule}_{dyn_tag(dyn_settings(args, inactive))}_{args.masks}K{args.K}_{args.rank}"
            f"_{family_of(args)}")


def all_runs(masks) -> list[tuple[int, str, str]]:
    """Every run any dynamics can read for these masks: b = 0 baseline-state
    run plus all run types in both modes for each displaced mask."""
    return sorted({(0, "flag", "re")} | {(b, m, rt) for b in masks if b for m in de.MODES for rt in RUN_TYPES},
                  key=str)


# ------------------------------------------------------------------ loading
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
             sector=sector, pension_income=np.asarray(c("private_pension_income", "person"), float),
             arrays={v: c(v, "person") for v in list(shocks.TRANSITION_ZEROED_VARIABLES) + ["employment_status"]})
    return d


def cohorts_and_rank(d: dict, path: dp.ScenarioPath, args) -> tuple[np.ndarray, np.ndarray]:
    """Cohort probabilities and within-household ranks for a path.

    Weights scale uniformly between periods (ONS population growth), so the
    inclusion probabilities, cohorts and ranks are the same in every year.
    """
    kw = dict(weight=d["weight"], eligible=d["eligible"], employed=d["employed"], group=d["group"],
              exposure=d["exposure"], age=d["age"], earnings=d["earnings"])
    incl = lambda c: de.rule_probabilities(args.rule, c, **kw)  # noqa: E731
    cohorts = de.cohort_probabilities(incl, path.cumulative)
    rank = (se.within_household_rank(d["hh_index"], d["eligible"]) if args.rank == "person"
            else de.rank_by_probability(d["hh_index"], d["eligible"], cohorts.sum(axis=0)))
    return cohorts, rank


def make_engine(d, cohorts, rank, args, dyn) -> de.CohortEngine:
    people = de.People(d["hh_index"], d["weight"], d["eligible"], d["age"], d["n_hh"])
    return de.CohortEngine(people, cohorts, rank, args.K, dyn, masks=MASKS[args.masks](args.K))


def build_engine(d: dict, path: dp.ScenarioPath, args) -> tuple[de.CohortEngine, np.ndarray]:
    cohorts, rank = cohorts_and_rank(d, path, args)
    return make_engine(d, cohorts, rank, args, dynamics(dyn_settings(args))), rank


def account_arrays(d: dict) -> dict:
    return dict(earnings=d["earnings"], employer_ni=d["employer_ni"], employer_pension=d["employer_pension"],
                complementarity=d["complementarity"],
                baseline_dividends=float((d["weight"] * d["dividends"]).sum()))


def closure_lambda(d: dict, args, dyn) -> float:
    """lam of closure (b): U/S of the single-cohort 7% path at t = 0, same rule and dynamics."""
    sc = dp.single_cohort_path()
    cohorts, rank = cohorts_and_rank(d, sc, args)
    eng = make_engine(d, cohorts, rank, args, dyn)
    return de.closure_lambda(eng, sc, **account_arrays(d))


# ------------------------------------------------------------------ plan
def year_plan(eng: de.CohortEngine, d: dict, path, t: int, *, closure: str = "round4", lam: float | None = None,
              factors=FACTORS, params: dict | None = None, rho: float | None = None) -> dict:
    """``params``: closure -> ClosureParams (default: each closure's own). (c)
    is planned only when it is the closure asked for, so default plans keep
    the three pre-registered closures."""
    arr = account_arrays(d)
    params = params or {}
    names = [c for c in PRE_REGISTERED if c != "b" or lam is not None] + (["c"] if closure == "c" else [])
    accounts = {c: eng.account(t, path, closure=c, lam=lam, params=params.get(c), rho=rho if c == "c" else None,
                               **arr) for c in names}
    keys = [k for k, _ in eng.weights(t)]
    pfs = sorted({st.pay_factor for _, _, st in keys if st is not None and st.months_out < 12})
    lo, hi = min(factors), max(factors)
    plan = {"year": path.years[t], "period": path.simulation_period(t), "projection": path.is_projection(t),
            "cumulative": path.cumulative[t], "survivor_uplift": path.survivor_uplift(t),
            "coverage": eng.coverage(t), "closure": closure, "lam": lam, "account": accounts[closure],
            "accounts": accounts, "pay_factors": pfs, "unemployed": eng.unemployed(t),
            # gate G6: a closure-year factor outside the run factors cannot be interpolated
            "g6_outside_factors": sorted(c for c, a in accounts.items()
                                         if len(factors) > 1 and not lo <= a["dividend_factor"] <= hi),
            "runs": sorted(de.runs_needed(keys), key=str)}
    if hasattr(eng.dynamics, "months_in"):
        bands = np.unique(eng.band)
        plan.update(inactive=eng.stock(t, "inactive"), unemployed_by_duration=eng.unemployed_by_duration(t),
                    hazard_check=max(eng.dynamics.check(b, lag) for b in bands for lag in range(t + 1)))
    return plan


# ------------------------------------------------------------------ runs
def run_args(args, t: int) -> dict:
    """The settings a year's saved arrays depend on (checked on resume)."""
    out = {"K": args.K, "masks": args.masks, "dynamics": args.dynamics, "t": t, "rank": args.rank,
           "rule": args.rule, "path": args.path, "dividend_factor": args.dividend_factor}
    if not (args.smoke or args.compare_smoke):  # the smoke keeps its original settings record
        fam = family_of(args)
        out.update(uplift=fam, factors=list(factors_of(args)))
        if fam == "ub":  # (b) arrays depend on the dynamics through lam and S_t
            out.update(dyn=dyn_settings(args), closure="b")
        else:
            del out["dynamics"]
            if args.closure == "c":  # survivor pay rho * kappa * S^a
                out.update(closure="c", rho_kappa=rho_kappa(closure_params(args, "c").kappa, rho_of(args)))
            if getattr(args, "penalty", None) is not None:  # re-employment pay in the 're' and 'tax' runs
                out.update(penalty=float(args.penalty))
    return out


def factor_dir(out: Path, fac: float, factors) -> Path:
    return out if len(factors) == 1 else out / f"f{fac:.2f}"


def save_npz(path: Path, **arrays) -> None:
    """Write an .npz in one step: a kill or power cut leaves no half-written file."""
    part = path.with_name(path.name + ".part")
    with open(part, "wb") as fh:
        np.savez_compressed(fh, **arrays)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(part, path)


def save_text(path: Path, text: str) -> None:
    """Write a text file in one step, as ``save_npz`` does."""
    part = path.with_name(path.name + ".part")
    with open(part, "w") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(part, path)


def provenance() -> dict:
    """The data build and model version that arrays are made with."""
    import importlib.metadata as md

    from uk_ai_study.checkpoint import certified_data_build_id

    return {"data_build": certified_data_build_id(), "policyengine_uk": md.version("policyengine-uk")}


def check_provenance(plan: dict, out: Path) -> None:
    """Refuse to add to, or skip, arrays made on another data build or model version.
    Arrays from before 20 December 2026 carry no record and are on the old build."""
    if plan.get("provenance") != provenance():
        raise RuntimeError(f"{out} holds arrays from another data build or model version "
                           f"({plan.get('provenance')}); use another --out")


def saved_ok(path: Path) -> bool:
    """True if a saved run exists and every array in it can be read and is
    finite. A damaged file is removed, so that the run is made again."""
    if not path.exists():
        return False
    try:
        with np.load(path) as z:
            if all(np.isfinite(z[k]).all() for k in z.files):
                return True
    except Exception as exc:  # zipfile, zlib and numpy each raise their own types
        print(f"{path.name}: cannot be read ({type(exc).__name__}); running it again", flush=True)
    else:
        print(f"{path.name}: holds non-finite values; running it again", flush=True)
    path.unlink()
    return False


def run_year(d: dict, eng: de.CohortEngine, rank, path, t: int, out: Path, args, lam=None) -> None:  # pragma: no cover
    import displaced_takeup_runs as tk
    from statesim.run import outcomes
    from uk_ai_study import shocks
    import policyengine_uk

    period = path.simulation_period(t)
    out.mkdir(parents=True, exist_ok=True)
    factors = factors_of(args)
    plan = year_plan(eng, d, path, t, closure=args.closure, lam=lam, factors=factors,
                     params={c: closure_params(args, c) for c in CLOSURES}, rho=rho_of(args))
    if len(plan["pay_factors"]) > 1:
        raise NotImplementedError("lag-varying pay factors need one 're' run per factor (wave 2)")
    pf = plan["pay_factors"][0] if plan["pay_factors"] else 1 - se.REEMPLOYMENT_PENALTY
    if args.dividend_factor is not None:  # override (smoke at 1.00 against central_f100)
        plan["account"]["dividend_factor_ex_ante"] = plan["account"]["dividend_factor"]
        plan["account"]["dividend_factor"] = args.dividend_factor
    elif plan["g6_outside_factors"]:  # --summarise refuses to extrapolate; flag it now
        print(f"[{path.years[t]}] G6 flag: closures {plan['g6_outside_factors']} outside the run factors {factors}",
              flush=True)
    if not (args.smoke or args.compare_smoke) and family_of(args) != "ub":
        plan["runs"] = all_runs(eng.masks)  # arrays usable under any dynamics
    prev = out / "plan.json"
    if prev.exists() and json.loads(prev.read_text()).get("args") != run_args(args, t):
        raise RuntimeError(f"{out} holds arrays from other settings; use another --out")
    if prev.exists():
        check_provenance(json.loads(prev.read_text()), out)
    elif any(out.rglob("*.npz")):
        raise RuntimeError(f"{out} holds arrays without a plan.json, so their settings are unknown; use another --out")
    plan["args"], plan["provenance"] = run_args(args, t), provenance()
    save_text(prev, json.dumps({**plan, "runs": [list(r) for r in plan["runs"]]}, indent=2, default=float))
    hh_index, n_hh, K = d["hh_index"], d["n_hh"], eng.K
    save_npz(out / "engine.npz", cohorts=eng.cohorts, rank=rank, hh_index=hh_index,
             weight=d["weight"], eligible=d["eligible"], age=d["age"], earnings=d["earnings"],
             employer_ni=d["employer_ni"], employer_pension=d["employer_pension"],
             complementarity=d["complementarity"], dividends=d["dividends"])
    base = d["sim"]
    c = lambda v, m: base.calculate(v, period=period, map_to=m).values  # noqa: E731
    if not saved_ok(out / "baseline_flag.npz"):
        save_npz(out / "baseline_flag.npz", hh_w=c("household_weight", "household"),
                 hh_n=c("household_count_people", "household"), **outcomes(base, hh_index, n_hh, period))
    params = policyengine_uk.CountryTaxBenefitSystem().parameters(f"{period}-01-01")
    jp = params.gov.dwp.JSA.contrib
    lel = float(params.gov.hmrc.national_insurance.class_1.thresholds.lower_earnings_limit)
    award52 = tk.jsa_award(d["age"], tk.jsa_eligible(d["age"], d["earnings"], d["eligible"], lel),
                           float(jp.amount_over_25), float(jp.amount_18_24), weeks=52)
    el, w, e = d["eligible"], d["weight"], d["earnings"]
    th = d["complementarity"]
    th_bar = float((th * w)[el].sum() / w[el].sum())
    upl = plan["account"]["survivor_uplift_rate"] * th / th_bar * e  # u_t, or u_t^b under closure (b)
    for fac in (factors if args.dividend_factor is None else (plan["account"]["dividend_factor"],)):
        fdir = factor_dir(out, fac, factors)
        fdir.mkdir(parents=True, exist_ok=True)
        for b, m, rt in plan["runs"]:
            key = f"s{b:02d}_{m}_{rt}"
            if saved_ok(fdir / f"{key}.npz"):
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
            save_npz(fdir / f"{key}.npz", **outcomes(sim, hh_index, n_hh, period))
            del sim, tab
            gc.collect()
            print(f"[{path.years[t]}] f{fac:.2f} {key} {time.time() - t0:.1f}s", flush=True)
    save_text(out / "DONE", time.strftime("%F %T"))


# ------------------------------------------------------------------ summaries
def gradient_reference(ent, weight, q: float, elasticity: float, mean_ent: float) -> float:
    """E_ref at which the entitlement gradient leaves the weighted mean q' at ``q``.

    Fable 5.2 ruling (h), 11 December 2026. With E_ref at the mean entitlement
    the skewed entitlements pulled the realised mean q' down to 0.52-0.61, so
    the sensitivity mixed a lower level with the slope. The mean of
    min(q (E / E_ref)^eps, 1) falls as E_ref rises, so bisection on log E_ref
    is enough. q of 0 or 1 has no interior solution: the mean is returned.
    """
    if not 0 < q < 1:
        return mean_ent
    ent, weight = np.asarray(ent, float), np.asarray(weight, float)
    f = lambda ref: float(np.average(  # noqa: E731
        np.clip(de.takeup_claim_probability(q=q, elasticity=elasticity, ref_entitlement=ref)(
            ent, np.zeros(ent.shape), np.zeros(ent.shape, bool)), 0.0, 1.0), weights=weight))
    lo, hi = np.log(mean_ent) - 25.0, np.log(mean_ent) + 25.0
    if not f(np.exp(lo)) >= q >= f(np.exp(hi)):
        raise RuntimeError("entitlement gradient: no E_ref gives the target mean q'")
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(np.exp(mid)) > q else (lo, mid)
        if hi - lo < 1e-12:
            break
    return float(np.exp((lo + hi) / 2))


def blend(oa: dict, ob: dict | None, alpha: float) -> dict:
    """Linear interpolation of household outcomes between two dividend factors."""
    if ob is None or not alpha:
        return oa
    return {k: oa[k] + alpha * (ob[k] - oa[k]) for k in oa}


def interpolation_weight(f: float, factors) -> float:
    """alpha of factor f between the two run factors; gate G6 forbids extrapolation."""
    lo, hi = factors
    if not lo - 1e-12 <= f <= hi + 1e-12:
        raise RuntimeError(f"G6: dividend factor {f:.4f} outside the run factors [{lo}, {hi}]; no extrapolation")
    return (f - lo) / (hi - lo)


def price_deflator(acc: dict, base: dict, household_share: float = 0.0) -> float:
    """Price-level fall d for UK households from the account's price line.

    d = household_share x price pass-through / baseline aggregate household
    net income (BHC, weighted). A uniform deflator: real income is nominal
    income / (1 - d) for every household (docs/dynamics/closure.md). 0 when
    there is no price line or the household share is 0 (both defaults),
    negative for a price rise. A share above 0 is a memo item (Fable 5.2).
    """
    price = float(acc.get("price_pass_through", 0.0))
    if not price:
        return 0.0
    if not 0.0 <= household_share <= 1.0:
        raise ValueError("price household share must lie in [0, 1]")
    agg = float((base["hh_w"] * base["hbai_household_net_income"]).sum())
    if not agg > 0:
        raise ValueError("baseline aggregate household net income must be positive")
    d = household_share * price / agg
    if not abs(d) < 1:
        raise ValueError(f"price deflator {d} out of range")
    return d


def summarise_year(out: Path, q: float = se.TAKEUP_Q, closure: str | None = None, dyn=None,
                   takeup: dict | None = None, params=None, rho: float | None = None,
                   price_household_share: float = 0.0, real_terms: int = 0, engine=None,
                   saving_base: str = "displaced", path=None, main: dict | None = None, cache: dict | None = None) -> dict:
    """Expected outcomes of one year from its saved runs (no simulations).

    ``dyn``: dynamics settings to score with (default: those saved with the
    plan). Round-4/(a) arrays can be scored under any dynamics: the closed
    account is recomputed from the saved person arrays with those dynamics
    and the outcomes interpolated at that closure's own dividend factor.
    Closure (b) arrays only under the dynamics they were made with.

    ``takeup``: None for the constant q' (``q``, ``--takeup constant``); item
    F's settings (``takeup_settings``, ``--takeup f``) score F per (mask, year
    state) instead (``f_takeup``). Take-up changes only the split between the
    claim and flag modes, never the account.

    ``params`` (ClosureParams; default the closure's own) and ``rho`` (closure
    c) set the account. Off the round-4 defaults the result carries the
    parameters and the account lines; a price line deflates the poverty lines
    by ``price_deflator`` (``price_household_share``).

    ``real_terms``: a base year adds the net cost and the account lines in that
    year's prices, and the unemployed and inactive stocks (year averages).

    ``engine``: builds the engine in place of ``CohortEngine`` (item I's two
    channels), called as ``engine(people, cohorts, rank, K, dynamics, masks, q)``
    with the saved arrays. It must keep the saved rank and masks. Closure (c)
    then accepts any ``uc-`` array family whose survivor uplift rate equals the
    one the runs used, because a floated rho changes the family name but not
    the rate. Coverage is always the scoring engine's.

    ``saving_base`` (closure c): ``"net"`` credits firms only with the labour
    cost lost in the year (``CohortEngine.account``). Like ``engine``, it lets a
    floated rho be scored on the runs' uplift rate.

    Arrays of the 2026 main case are scored by ``summarise_main_year`` with
    ``main`` (changes to ``MAIN_SCORE``) and ``cache``; the other arguments do
    not apply to them.
    """
    from statesim import results as sr

    plan = json.loads((out / "plan.json").read_text())
    if "preset" in plan.get("args", {}):
        return summarise_main_year(out, main, cache)
    if main is not None:
        raise ValueError("main-case settings need main-case arrays")
    z = dict(np.load(out / "engine.npz"))
    base = dict(np.load(out / "baseline_flag.npz"))
    n_hh = len(base["hh_w"])
    people = de.People(z["hh_index"], z["weight"], z["eligible"].astype(bool), z["age"], n_hh)
    args = plan.get("args", {})
    K = int(args.get("K", 4))
    saved_dyn = args.get("dyn", plan.get("dyn", args.get("dynamics", "off")))
    dyn = saved_dyn if dyn is None else dyn
    family = args.get("uplift", "u4")
    closure = closure or args.get("closure", "round4")
    if params is None and closure == "c":
        params = ec.C_PARAMS
    want = uplift_family(closure, None if params is None else params.kappa, rho)
    if saving_base != "displaced" and closure != "c":
        raise ValueError("saving_base applies to closure (c) only")
    floated = (engine is not None or saving_base != "displaced") and closure == "c" and family.startswith("uc-") \
        and "earnings" in z
    if want != family and not floated:  # a floated rho is checked on the rate below
        raise RuntimeError(f"closure {closure} pays survivors differently from these arrays ({family})")
    if family == "ub" and dyn != saved_dyn:
        raise RuntimeError("closure (b) arrays can only be scored under the dynamics they were made with")
    build = de.CohortEngine if engine is None else engine
    eng = build(people, z["cohorts"], z["rank"], K, dynamics(dyn), masks=MASKS[args["masks"]](K), q=q)
    if not np.array_equal(eng.rank, z["rank"]):
        raise RuntimeError("the scoring engine must keep the rank saved with the runs")
    t = int(args["t"])
    if "pay_factors" in plan:  # the scoring dynamics must re-employ at the pay the runs used
        pfs = sorted({st.pay_factor for _, _, st in (k for k, _ in eng.weights(t))
                      if st is not None and st.months_out < 12})
        if pfs and plan["pay_factors"] and not np.allclose(pfs, plan["pay_factors"]):
            raise RuntimeError(f"pay factor {pfs} differs from the runs' {plan['pay_factors']}")
    if "earnings" in z:  # recompute the account under the scoring dynamics
        path = dp.PATHS[args["path"]]() if path is None else path
        acc = eng.account(t, path, closure=closure, lam=plan.get("lam"), earnings=z["earnings"],
                          employer_ni=z["employer_ni"], employer_pension=z["employer_pension"],
                          complementarity=z["complementarity"],
                          baseline_dividends=float((z["weight"] * z["dividends"]).sum()),
                          params=params, rho=rho, **({"saving_base": saving_base} if closure == "c" else {}))
        ran = plan["account"]["survivor_uplift_rate"]
        if abs(acc["survivor_uplift_rate"] - ran) > 1e-12 * max(1.0, abs(ran)):
            raise RuntimeError("survivor uplift differs from the one these arrays were run with")
    else:  # arrays saved before the account arrays were kept (the smoke)
        if params is not None or rho is not None:
            raise RuntimeError("these arrays keep no person arrays, so the account cannot be re-parameterised")
        acc = plan["account"] if closure == args.get("closure", "round4") else plan["accounts"][closure]
    factors = args.get("factors", [args.get("dividend_factor")])
    alpha = interpolation_weight(acc["dividend_factor"], factors) if len(factors) == 2 else 0.0
    cache: dict = {}

    def lookup(fdir):
        def get(b, m, run):
            k = (fdir, f"s{b:02d}_{m}_{run}")
            if k not in cache:
                cache[k] = dict(np.load(fdir / f"{k[1]}.npz"))
            return cache[k]
        return get

    dirs = [factor_dir(out, f, factors) for f in factors]
    deflator = price_deflator(acc, base, price_household_share)
    st = type("S", (), {"base": base, "n_hh": n_hh})()
    total = np.zeros(n_hh)
    claim, diag = None, None
    if takeup is not None:
        def uc(b, m, s):
            ua = de.uc_year(lambda r: lookup(dirs[0])(b, m, r), s)
            if len(dirs) == 2 and alpha:
                ua = ua + alpha * (de.uc_year(lambda r: lookup(dirs[1])(b, m, r), s) - ua)
            return ua
        claim, diag = f_takeup(eng, t, uc, base["hh_w"], takeup)

    def stream():
        for (b, m, s), w in eng.weights(t, claim=claim):
            total[:] += w
            oa = de.household_outcome(lambda r: lookup(dirs[0])(b, m, r), s)
            ob = de.household_outcome(lambda r: lookup(dirs[1])(b, m, r), s) if len(dirs) == 2 and alpha else None
            o = blend(oa, ob, alpha)
            if deflator:  # eq / (1 - d) < thr  <=>  eq < thr (1 - d); the Gini is scale-free
                o = {**o, "thr": o["thr"] * (1 - deflator), "thra": o["thra"] * (1 - deflator)}
            yield w, o

    res = sr.summarise(st, stream())
    # gate U1: statesim's SPELL_WEIGHTS sum to 0.999999 and are used unnormalised
    off = (dyn if isinstance(dyn, str) else dyn.get("dynamics")) == "off"
    tol = 1e-12 + (abs(1 - sum(se.SPELL_WEIGHTS.values())) if off else 0.0)
    if np.abs(total - 1).max() > tol:
        raise RuntimeError(f"household weights do not sum to one (max error {np.abs(total - 1).max():.2e})")
    res["cost_bn"] -= acc["corporation_tax"] / 1e9
    res.update(year=plan["year"], projection=plan["projection"], coverage=eng.coverage(t), closure=closure,
               dyn=dyn, dividend_factor=acc["dividend_factor"], profit_bn=acc["profit"] / 1e9, alpha=alpha)
    if takeup is not None:
        res.update(takeup=takeup, takeup_diagnostics=diag)
    if "closure_params" in acc or deflator:  # off the round-4 defaults only
        res.update(closure_params=acc.get("closure_params"), closure_pre_registered=closure in PRE_REGISTERED,
                   price_deflator=deflator, price_household_share=price_household_share,
                   account_bn={k: acc[k] / 1e9 for k in ec.LINES + ("labour_cost_saved", "net_saving", "profit")},
                   survivor_uplift_rate=acc["survivor_uplift_rate"])
        if closure == "c":
            res.update(rho=acc["rho"], net_rent_bn=acc["net_rent"] / 1e9)
    if real_terms:
        f = dp.real_terms_factor(plan["year"], real_terms)
        res["real_terms_factor"] = f
        res[f"cost_bn_{real_terms}_prices"] = res["cost_bn"] * f
        res[f"account_bn_{real_terms}_prices"] = {
            k: acc[k] / 1e9 * f for k in ec.LINES + ("labour_cost_saved", "net_saving", "profit") if k in acc}
        res["stocks"] = {"unemployed": eng.unemployed(t),
                         "inactive": eng.stock(t, "inactive") if hasattr(eng.dynamics, "months_in") else 0.0}
    return res


def f_takeup(eng: de.CohortEngine, t: int, uc, hh_w: np.ndarray, s: dict):
    """Item F's claim probability per (mask, year state) for year t, and diagnostics.

    ``uc(b, mode, state)`` is household UC over the year in that state from
    the saved runs (interpolated at the closure's dividend factor). F gets
    ``key_takeup_inputs`` (entitlement, base flag) and the state's months
    without pay as ``months_out``. That is a lower bound on F's spell clock
    (keys pool cohorts at different lags); F ignores ``months_out`` at every
    setting used here. ``prior`` is not passed. At elasticity 0 F's
    carry-forward is the identity (q' is the same every year,
    docs/dynamics/takeup.md), so this is exact. With the gradient on, each
    year is a fresh decision at that year's entitlement: a labelled
    simplification, because the engine keeps per-lag marginals, not the
    joint state history the carry-forward needs.

    E_ref of the gradient is solved each year so that the weighted mean q' of
    unflagged entitled displaced households stays at q (``gradient_reference``),
    weighted by household weight times state weight. The diagnostics are household-level proxies of
    F's benefit-unit statistics, so they do not decide gate F1.
    """
    inputs: dict = {}
    rows = []  # (household weight x state weight, key)
    # claim weight 0, so the flag mode carries each state's full weight
    for (b, m, st), w in eng.weights(t, claim=np.zeros(eng.pp.n_hh)):
        if st is None:
            continue
        inputs[(b, st)] = de.key_takeup_inputs(uc(b, "claim", st), uc(b, "flag", st))
        rows.append((hh_w * w, (b, st)))
    sel = lambda k: (~inputs[k][1]) & (inputs[k][0] > 0)  # noqa: E731  unflagged and entitled
    ref = None
    if s["elasticity"] > 0:
        den = sum(float(ww[sel(k)].sum()) for ww, k in rows)
        if not den > 0:
            raise RuntimeError("entitlement gradient: no unflagged entitled displaced household, so no E_ref")
        mean_ent = sum(float((ww * inputs[k][0])[sel(k)].sum()) for ww, k in rows) / den
        ref = gradient_reference(np.concatenate([inputs[k][0][sel(k)] for _, k in rows]),
                                 np.concatenate([ww[sel(k)] for ww, k in rows]), s["q"], s["elasticity"], mean_ent)
    F = de.takeup_claim_probability(q=s["q"], elasticity=s["elasticity"], ref_entitlement=ref)
    probs: dict = {}

    def claim(b, st):
        if (b, st) not in probs:
            ent, flag = inputs[(b, st)]
            probs[(b, st)] = np.clip(np.asarray(F(ent, np.full(ent.shape, float(st.months_out)), flag), float),
                                     0.0, 1.0)
        return probs[(b, st)]

    acc = dict.fromkeys(("ent_w", "ent_wp", "ent_we", "ent_wpe", "unfl_w", "unfl_wp", "uc_gain", "uc_claimed",
                         "disp_w"), 0.0)
    by_state: dict = {}
    unfl_e, unfl_ww = [], []
    for ww, k in rows:
        ent, flag = inputs[k]
        p = claim(*k)
        e, u = ent > 0, sel(k)
        st = k[1]
        row = by_state.setdefault(f"{st.months_out}m_jsa{st.jsa_months}_{st.end}", [0.0, 0.0, 0.0])
        row[0] += float(ww.sum())
        row[1] += float(ww[u].sum())
        row[2] += float((ww * ent)[u].sum())
        unfl_e.append(ent[u])
        unfl_ww.append(ww[u])
        acc["disp_w"] += float(ww.sum())
        acc["ent_w"] += float(ww[e].sum())
        acc["ent_wp"] += float((ww * p)[e].sum())
        acc["ent_we"] += float((ww * ent)[e].sum())
        acc["ent_wpe"] += float((ww * p * ent)[e].sum())
        acc["unfl_w"] += float(ww[u].sum())
        acc["unfl_wp"] += float((ww * p)[u].sum())
        acc["uc_gain"] += float((ww * ent)[u].sum())
        acc["uc_claimed"] += float((ww * p * ent)[u].sum())
    diag = {"e_ref": ref, "e_ref_rule": "realised mean q' = q" if ref is not None else None,
            "realised_mean_q": acc["unfl_wp"] / acc["unfl_w"] if acc["unfl_w"] else None,
            "caseload_takeup_proxy": acc["ent_wp"] / acc["ent_w"] if acc["ent_w"] else None,
            "expenditure_takeup_proxy": acc["ent_wpe"] / acc["ent_we"] if acc["ent_we"] else None,
            "displaced_households": acc["disp_w"], "entitled_households": acc["ent_w"],
            "unflagged_entitled_households": acc["unfl_w"],
            "uc_if_all_unflagged_claimed_bn": acc["uc_gain"] / 1e9,
            "uc_claimed_by_unflagged_bn": acc["uc_claimed"] / 1e9,
            # by year state (cohorts at all lags pooled): state mass, unflagged entitled mass, their mean entitlement
            "by_state": {name: {"households": a, "unflagged_entitled": b_, "mean_entitlement": c_ / b_ if b_ else None}
                         for name, (a, b_, c_) in sorted(by_state.items())},
            "note": "household-level proxies (pair masks pool two benefit units); not gate F1"}
    e_u, w_u = (np.concatenate(unfl_e), np.concatenate(unfl_ww)) if unfl_e else (np.zeros(0), np.zeros(0))
    if ref is not None and w_u.sum() > 0:
        order = np.argsort(e_u)
        cum = np.cumsum(w_u[order]) / w_u.sum()
        quant = {f"p{int(100 * x)}": float(e_u[order][min(np.searchsorted(cum, x), len(cum) - 1)] / ref)
                 for x in (0.1, 0.25, 0.5, 0.75, 0.9)}
        capped = float(w_u[s["q"] * (e_u / ref) ** s["elasticity"] >= 1].sum() / w_u.sum())
        diag.update(entitlement_over_e_ref_quantiles=quant, share_capped_at_1=capped)
    return claim, diag


# ------------------------------------------------------------------ gates on statesim's saved arrays
def _statesim_settings():  # pragma: no cover - needs statesim's saved arrays
    from statesim import results as sr

    return sr, sr.Setting("central_f100"), sr.Setting("central_f115")


def _stream(f100, f115, people, p, dyn, masks, alpha):  # pragma: no cover - needs statesim's saved arrays
    eng = de.CohortEngine(people, p[None, :], f100.pp["rank"], f100.K, dyn, masks=masks)
    for (b, m, st), w in eng.weights(0):
        oa = de.household_outcome(lambda r: f100.run(f"s{b:02d}_{m}_{r}"), st)
        ob = de.household_outcome(lambda r: f115.run(f"s{b:02d}_{m}_{r}"), st) if alpha else None
        yield w, blend(oa, ob, alpha)


def gate_statesim(rule: str = "exposure") -> dict:  # pragma: no cover - needs statesim's saved arrays
    """G1a: engine weights on statesim's saved central arrays == statesim.results.evaluate,
    plus the truncation of single and pair masks against full masks (person-order ranks)."""
    sr, f100, f115 = _statesim_settings()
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
    off = de.SpellWeightsDynamics()
    run = lambda masks, a=alpha: sr.summarise(f100, _stream(f100, f115, people, p, off, masks, a))  # noqa: E731
    got, single, pair = run(de.full_masks(f100.K)), run(de.single_masks(f100.K)), run(de.pair_masks(f100.K))
    single_f100 = run(de.single_masks(f100.K), 0.0)  # G1b reference
    for r in (got, single, pair, single_f100):
        r["cost_bn"] -= acc["corporation_tax"] / 1e9
    diff = {k: got[k] - ref[k] for k in NAMES}
    ok = all(abs(v) <= 1e-9 * max(1.0, abs(ref[k])) for k, v in diff.items())
    coverage = {name: de.CohortEngine(people, p[None, :], pp["rank"], f100.K, off, masks=m(f100.K)).coverage(0)
                for name, m in MASKS.items()}
    return {"pass": ok, "engine": got, "statesim": {k: ref[k] for k in NAMES}, "diff": diff, "coverage": coverage,
            "single_mask_truncation": {k: single[k] - got[k] for k in NAMES},
            "pair_mask_truncation": {k: pair[k] - got[k] for k in NAMES},
            "pair_mask_note": "pair = single displacement plus person-order ranks 0 and 1 together "
                              "(statesim's saved arrays use person-order ranks, not risk ranks)",
            "single_mask_f100": {k: single_f100[k] for k in NAMES}}


def gate_spells(rule: str = "exposure", rerun_path: Path = ROOT / "dynamics_results" / "spells_round4" / "rerun.json",
                immediate_share: float = 0.0) -> dict:  # pragma: no cover - needs statesim's saved arrays
    """Engine + item C on a single 7% cohort (statesim's ranks, K = 4 full masks,
    f100/f115 blend at the engine's own closed-account factor) against the
    round-4 rescoring in rerun.json, under both JSA treatments. With
    ``immediate_share`` > 0 the rerun rows (made at j = 0) are a comparison,
    not a reference."""
    from uk_ai_study.dynamics import spells

    sr, f100, f115 = _statesim_settings()
    rerun = json.loads(rerun_path.read_text())["cases"]
    p = sr.rule_probabilities(f100, rule)
    pp = f100.pp
    people = de.People(pp["hh_index"], pp["weight"], pp["eligible"].astype(bool), pp["age"], f100.n_hh)
    path = dp.single_cohort_path()
    if abs(path.survivor_uplift(0) - f100.cfg["wage_uplift"]) > 1e-12:
        raise RuntimeError("single-cohort uplift differs from statesim's")
    arrays = dict(earnings=pp["earnings"], employer_ni=pp["employer_ni"], employer_pension=pp["employer_pension"],
                  complementarity=pp["complementarity"], baseline_dividends=float((pp["weight"] * pp["dividends"]).sum()))
    fa, fb = f100.cfg["dividend_factor"], f115.cfg["dividend_factor"]
    cases = {"inactive_0_refit": 0.0, "inactive_default": None,
             "inactive_raw_x02": spells.x02_split()["inactive_share"]}
    out = {}
    for name, share in cases.items():
        row = {"inactive_share": spells.derived_inactive_share() if share is None else share}
        for jsa in ("round4", "unemployed"):
            dyn = de.HazardDynamics(de.spells_state_probabilities(inactive_share=share), jsa=jsa,
                                    immediate_share=immediate_share)
            eng = de.CohortEngine(people, p[None, :], pp["rank"], f100.K, dyn)
            acc = eng.account(0, path, closure="round4", **arrays)
            f = acc["dividend_factor"]
            if not fa <= f <= fb:  # gate G6
                raise RuntimeError(f"{name}: dividend factor {f:.4f} outside [{fa}, {fb}]")
            ys = dyn.year_states("all", 0)
            res = sr.summarise(f100, _stream(f100, f115, people, p, dyn, de.full_masks(f100.K), (f - fa) / (fb - fa)))
            res["cost_bn"] -= acc["corporation_tax"] / 1e9
            row[jsa] = {**{k: res[k] for k in NAMES}, "dividend_factor": f,
                        "corporation_tax_bn": acc["corporation_tax"] / 1e9,
                        "lost_pay_share": sum(pr * st.lost_pay_share for st, pr in ys.items()),
                        "jsa_months": sum(pr * st.jsa_months for st, pr in ys.items()),
                        "hazard_check": dyn.check("all", 0)}
        ref = rerun[name]
        row["rerun_with_jsa"] = ref["with_jsa"]
        row["rerun_zero_jsa"] = ref["zero_jsa"]
        row["rerun_dividend_factor"] = ref["dividend_factor"]
        row["round4_minus_rerun_with_jsa"] = {k: row["round4"][k] - ref["with_jsa"][k] for k in NAMES}
        row["unemployed_minus_round4"] = {k: row["unemployed"][k] - row["round4"][k] for k in NAMES}
        out[name] = row
        print(name, json.dumps({j: {k: round(row[j][k], 4) for k in NAMES} for j in ("round4", "unemployed")}),
              flush=True)
    return out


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


# ------------------------------------------------------------------ the 2026 main case
#: settings chosen when scoring: none of them needs new simulations. Path and
#: public ratio are in here because survivors' pay does not change in the main
#: case, so a run depends only on who in the household has no job, not on how
#: likely that is. Arrays with another pay rule fix both (``main_score``).
MAIN_SCORE = {"path": "linear", "public_ratio": mc.ev.PUBLIC_RATIO,
              "kappa": 1.0, "saving_base": "net", "uk_share": ec.MAIN_PARAMS.uk_share, "payout": ec.MAIN_PARAMS.payout,
              "price_share": 0.0, "uc_q": mc.ev.UC_Q, "jsa_takeup": mc.ev.JSA_TAKEUP,
              "dynamics": "hazard", "immediate_share": 0.244, "inactive_share": "default", "hazard_scale": 1.0,
              "nonhire_share": 0.0, "ni_basis": "period"}
#: rows shown beside the main case, one change at a time (analysis/dynamics/main_score.py)
MAIN_ROWS = {
    "main": {},
    "price_pass_through_15pct": {"price_share": 0.15},  # an analogy: the OBR's split of the employer NICs rise
    "uk_share_0.12": {"uk_share": 0.12}, "uk_share_0.35": {"uk_share": 0.35},  # ONS, as statesim.evidence.UK_SHARE_RANGE
    "uc_flags": {"uc_q": 0.0}, "uc_survey_77pct": {"uc_q": se.TAKEUP_Q}, "uc_full": {"uc_q": 1.0},
    # 0 and 1 are limits; 56%: income-based JSA, an analogue (DWP, income-related benefits take-up 2015/16, PDF p. 9)
    "jsa_takeup_0": {"jsa_takeup": 0.0}, "jsa_takeup_0.56": {"jsa_takeup": 0.56}, "jsa_takeup_1": {"jsa_takeup": 1.0},
    "rehired_at_once_0.145": {"immediate_share": 0.145}, "rehired_at_once_0.306": {"immediate_share": 0.306},
    # j is solved again for each inactive share (LONG_RUN.md, "Main case")
    "inactive_0": {"inactive_share": "0", "immediate_share": 0.180},
    "inactive_x02": {"inactive_share": "x02", "immediate_share": 0.279},
    "public_ratio_0": {"public_ratio": 0.0}, "public_ratio_1": {"public_ratio": 1.0},
    "not_hired_two_thirds": {"nonhire_share": mc.NONHIRE_SHARE},
    # statesim's spells in the year of the job loss, everyone back at work after it
    "static_spells": {"dynamics": "off", "immediate_share": 0.0},
}
#: array sets: (flags, what it is). Each needs its own simulations
MAIN_FAMILIES = (
    ("", "main case, both paths: survivors' pay does not change"),
    ("--penalty 0.145", "scenario: 14.5% pay cut on re-employment, both paths"),
    ("--penalty 0", "limit: no pay cut on re-employment, both paths"),
    ("--survivor-pay occupation", "scenario: pay moves by up to 2% between occupations, even path"),
    ("--survivor-pay occupation --path survey", "the same, survey path"),
)
#: the output arrays that scoring reads
OUTCOMES = ("gov_balance", "household_benefits", "hbai_household_net_income", "hbai_household_net_income_ahc",
            "equiv_hbai_household_net_income", "equiv_hbai_household_net_income_ahc", "poverty_threshold_bhc",
            "poverty_threshold_ahc")


def main_penalty(args) -> float:
    return mc.ev.PENALTY if args.penalty is None else float(args.penalty)


def main_pay(args) -> dict:
    """The survivor-pay rule of an array set, with what it depends on."""
    if args.survivor_pay == "none":
        return {"rule": "none"}
    out = {"rule": args.survivor_pay, "path": args.path, "public_ratio": args.public_ratio}
    if args.survivor_pay == "rho":
        return {**out, "rho_kappa": rho_kappa(1.0 if args.kappa is None else args.kappa, rho_of(args))}
    return {**out, "cap": mc.ev.PAY_CAP}


def main_family(args) -> str:
    """Directory name of an array set: every setting that changes the simulations."""
    pay = main_pay(args)
    name = {"none": "flat", "occupation": "occ", "rho": f"rho{pay.get('rho_kappa', 0):g}"}[pay["rule"]]
    if pay["rule"] != "none":
        name += f"_{pay['path']}_pub{pay['public_ratio']:g}"
    return f"{args.rule}_{args.masks}K{args.K}_{args.rank}_{name}_pen{main_penalty(args):g}"


def main_root(args) -> Path:
    """Arrays of one set; the data build is part of the path, so a new build starts afresh."""
    return args.out / f"{args.preset}_{provenance()['data_build'].rsplit('-', 1)[-1]}" / main_family(args)


def main_run_args(args, path, t: int) -> dict:
    """Everything the saved arrays of year ``t`` depend on (checked on resume and when skipping)."""
    pay, period = main_pay(args), path.simulation_period(t)
    if pay["rule"] != "none":  # survivors' pay follows the job losses so far
        pay["cumulative"] = path.cumulative[:t + 1]
    out = {"preset": args.preset, "t": t, "period": period, "rule": args.rule, "K": args.K, "masks": args.masks,
           "rank": args.rank, "rank_public_ratio": mc.ev.PUBLIC_RATIO, "survivor_pay": pay,
           "penalty": main_penalty(args), "factors": list(args.factors), "runs": [list(mc.RUNS), list(mc.RESPONSE_RUNS)],
           "jsa_weekly": mc.jsa_rates(period), "jsa_pension_disregard": mc.ev.JSA_PENSION_DISREGARD}
    return json.loads(json.dumps(out))


def main_inclusion(z: dict, rule: str, rate: float, public_ratio: float) -> np.ndarray:
    return mc.inclusion(rule, rate, public_ratio=public_ratio, weight=z["weight"], employed=z["eligible"].astype(bool),
                        private=z["private"].astype(bool), group=z["group"], exposure=z["exposure"], age=z["age"],
                        earnings=z["earnings"])


def main_cohorts(z: dict, rule: str, path, t: int, public_ratio: float) -> np.ndarray:
    """Who loses a job in each year up to ``t`` (probabilities), from the person arrays."""
    return de.cohort_probabilities(lambda c: main_inclusion(z, rule, c, public_ratio), path.cumulative[:t + 1])


def main_state(d: dict, path, t: int, args) -> dict:
    """The person arrays of a year: who can be displaced, their order in the
    household and what survivors are paid.

    The order is by the odds of job loss at the main public ratio and 7% of jobs
    lost, whatever the path, so that every path and ratio reads the same masks.
    Any fixed order gives correct weights; a worse one only widens the coverage
    gap, which each row reports (gate G2).
    """
    private = mc.private_employees(d["employed"], d["sector"])
    z = {k: d[k] for k in ("hh_index", "weight", "group", "exposure", "age", "earnings", "employer_ni",
                           "employer_pension", "dividends")}
    z.update(eligible=np.asarray(d["employed"], bool), private=private)
    z["rank"] = (se.within_household_rank(z["hh_index"], z["eligible"]) if args.rank == "person" else
                 de.rank_by_probability(z["hh_index"], z["eligible"],
                                        main_inclusion(z, args.rule, dp.FULL_RATE, mc.ev.PUBLIC_RATIO)))
    pay = main_pay(args)
    p_t = None if pay["rule"] == "none" else main_cohorts(z, args.rule, path, t, pay["public_ratio"]).sum(axis=0)
    z["pay_change"] = mc.survivor_pay_change(
        pay["rule"], weight=z["weight"], earnings=z["earnings"], p_t=p_t, exposure=z["exposure"],
        employed=z["eligible"], complementarity=d["complementarity"], group=z["group"], private=private,
        rho_kappa=pay.get("rho_kappa"), labour_cost=z["earnings"] + z["employer_ni"] + z["employer_pension"])
    return z


def main_dynamics(s: dict, penalty: float):
    dyn = {"dynamics": "off"} if s["dynamics"] == "off" else {
        "dynamics": "hazard", "inactive_share": s["inactive_share"], "age_bands": "all", "jsa": "unemployed",
        "immediate_share": s["immediate_share"], "hazard_scale": s["hazard_scale"], "penalty": penalty}
    inner = de.SpellWeightsDynamics(pay_factor=1 - penalty) if s["dynamics"] == "off" else dynamics(dyn)
    return mc.JSATakeup(inner, s["jsa_takeup"])


def main_engine(z: dict, run: dict, n_hh: int, s: dict) -> de.CohortEngine:
    """Scoring engine on the saved person arrays, for the path and public ratio
    being scored, with the non-hiring channel if it is on."""
    risk = z["eligible"].astype(bool)
    cohorts = main_cohorts(z, run["rule"], dp.PATHS[s["path"]](), run["t"], s["public_ratio"])
    people = de.People(z["hh_index"], z["weight"], risk, z["age"], n_hh)
    dyn, masks = main_dynamics(s, run["penalty"]), MASKS[run["masks"]](run["K"])
    return mc.nonhire_engine(people, cohorts, z["rank"], run["K"], dyn, s["nonhire_share"], masks=masks, q=s["uc_q"])


def main_ni_rates(s: dict, period: int):
    """Class 1 rates of the year for NI on each month's pay; None for the runs' own
    annual charge (``ni_basis`` "annual", the paper before 27 December 2026)."""
    if s["ni_basis"] not in mc.pni.BASES:
        raise ValueError(f"unknown NI basis {s['ni_basis']!r}")
    return mc.pni.rates(period) if s["ni_basis"] == "period" else None


def main_account(eng, z: dict, t: int, s: dict, period: int) -> dict:
    params = ec.MAIN_PARAMS.with_(kappa=s["kappa"], uk_share=s["uk_share"], payout=s["payout"], pi=s["price_share"])
    return mc.account(eng, t, earnings=z["earnings"], employer_ni=z["employer_ni"],
                      employer_pension=z["employer_pension"], private=z["private"], pay_change=z["pay_change"],
                      baseline_dividends=float((z["weight"] * z["dividends"]).sum()), saving_base=s["saving_base"],
                      params=params, ni_rates=main_ni_rates(s, period), period=period)


def main_score(changes: dict | None, run: dict | None = None) -> dict:
    """The settings of a row. ``run``: the arrays' own settings; a pay rule other
    than "none" was worked out for one path, public ratio and (rho) kappa, so
    those cannot then be changed when scoring."""
    changes = dict(changes or {})
    unknown = set(changes) - set(MAIN_SCORE)
    if unknown:
        raise ValueError(f"not scoring settings (they may need their own arrays): {sorted(unknown)}")
    pay = {"rule": "none"} if run is None else run["survivor_pay"]
    fixed = {} if pay["rule"] == "none" else {k: pay[k] for k in ("path", "public_ratio")}
    s = {**MAIN_SCORE, **fixed, **changes}
    wrong = [k for k in fixed if s[k] != fixed[k]]
    if pay["rule"] == "rho" and abs(pay["rho_kappa"] - ec.RHO_C * s["kappa"]) > 1e-9:
        wrong.append("kappa")
    if wrong:
        raise RuntimeError(f"survivors' pay in these arrays was set for another {' and '.join(wrong)}")
    return s


def summarise_main_year(out: Path, changes: dict | None = None, cache: dict | None = None) -> dict:
    """Expected outcomes of one year of the main case from its saved runs.

    ``changes`` to ``MAIN_SCORE`` need no new simulations. ``cost_bn`` follows
    ``statesim.evidence.evaluate``: taxes and benefits, less corporation tax on
    the extra profit, less employer NI that government pays itself; public pay
    saved is a separate line. ``cache`` keeps the loaded runs between calls.
    """
    from statesim import results as sr

    plan = json.loads((out / "plan.json").read_text())
    run, t, cache = plan["args"], int(plan["args"]["t"]), {} if cache is None else cache
    s = main_score(changes, run)

    def load(name):
        if (out, name) not in cache:
            z = np.load(out / name)
            cache[(out, name)] = {k: z[k] for k in z.files if k in OUTCOMES or name in ("engine.npz", "baseline_flag.npz")}
        return cache[(out, name)]

    z, base = load("engine.npz"), load("baseline_flag.npz")
    n_hh = len(base["hh_w"])
    eng = main_engine(z, run, n_hh, s)
    acc = main_account(eng, z, t, s, run["period"])
    rates = main_ni_rates(s, run["period"])
    alpha = interpolation_weight(acc["dividend_factor"], run["factors"])  # G6: never extrapolates
    total = np.zeros(n_hh)

    def gap(b, st):
        if rates is None or st is None:
            return 0.0, 0.0
        key = (out, "ni_gap", b, st.months_out, st.pay_factor)
        if key not in cache:
            cache[key] = mc.household_ni_gap(z["rank"], b, run["K"], st, hh_index=z["hh_index"], n_hh=n_hh,
                                             earnings=z["earnings"], age=z["age"], rates=rates)
        return cache[key]

    def stream():
        for (b, m, st), w in eng.weights(t):
            total[:] += w
            lo, hi = (lambda k, f=f: load(f"f{f:.2f}/s{b:02d}_{m}_{k}.npz") for f in run["factors"])  # noqa: B023
            yield w, mc.outcome(lo, hi, st, alpha, gap(b, st))

    res = sr.summarise(type("S", (), {"base": base, "n_hh": n_hh})(), stream())
    tol = 1e-12 + (abs(1 - sum(se.SPELL_WEIGHTS.values())) if s["dynamics"] == "off" else 0.0)
    if np.abs(total - 1).max() > tol:  # gate U1
        raise RuntimeError(f"household weights do not sum to one (max error {np.abs(total - 1).max():.2e})")
    res["household_side_bn"] = res["cost_bn"]
    res["cost_bn"] -= (acc["corporation_tax"] + acc["public_employer_ni"]) / 1e9
    res["cost_after_public_pay_saving_bn"] = res["cost_bn"] - acc["public_pay_saved"] / 1e9
    f = dp.real_terms_factor(plan["year"], MAIN_YEARS[0])
    plain = ("dividend_factor", "public_displaced_m")
    lines = (*ec.LINES, "labour_cost_saved", "labour_cost_lost_in_year", "labour_cost_displaced_to_date", "net_saving",
             "profit", "survivor_pay_change", "public_employer_ni", "private_employer_ni_saved", "public_pay_saved", "public_pension_saved")
    res.update(year=plan["year"], projection=plan["projection"], closure="main", settings=s, coverage=eng.coverage(t),
               alpha=alpha, real_terms_factor=f, dividend_factor=acc["dividend_factor"],
               account_bn={**{k: acc[k] / 1e9 for k in lines}, **{k: acc[k] for k in plain}},
               displaced_to_date=float((z["weight"] * eng.displaced_by(t)).sum()),
               stocks={"unemployed": eng.unemployed(t),
                       "inactive": 0.0 if s["dynamics"] == "off" else eng.stock(t, "inactive")})
    for k in ("cost_bn", "cost_after_public_pay_saving_bn"):
        res[f"{k}_{MAIN_YEARS[0]}_prices"] = res[k] * f
    return res


def main_paths(args) -> tuple:
    """The paths an array set can be scored on."""
    if args.survivor_pay != "none" or args.path not in MAIN_PATHS:
        return (args.path,)
    return MAIN_PATHS


def main_plan_year(d: dict, path, t: int, args) -> dict:
    """Account, stocks and coverage of one year from the person arrays (no simulations)."""
    z, run = main_state(d, path, t, args), main_run_args(args, path, t)
    kappas = ec.MAIN_KAPPAS if args.survivor_pay != "rho" else (1.0 if args.kappa is None else args.kappa,)
    lo, hi = run["factors"]
    out = {"year": path.years[t], "projection": path.is_projection(t), "n_runs": main_run_count(args), "paths": {}}
    for name in main_paths(args):
        gaps, factors, accounts = {}, {}, {}
        for row, changes in MAIN_ROWS.items():
            changes = {"path": name, "kappa": max(kappas), **changes}
            try:
                s = main_score(changes, run)
            except RuntimeError:  # a row these arrays cannot score
                continue
            eng = main_engine(z, run, d["n_hh"], s)
            factors[row] = main_account(eng, z, t, {**s, "saving_base": "displaced"}, run["period"])["dividend_factor"]
            if row == "main":
                stocks = {"unemployed": eng.unemployed(t), "inactive": eng.stock(t, "inactive")}
                accounts = {f"k{k:g}_{b}": main_account(eng, z, t, {**s, "kappa": k, "saving_base": b}, run["period"])
                            for k in kappas for b in mc.SAVING_BASES}
            if row == "main" or {"public_ratio", "nonhire_share"} & set(MAIN_ROWS[row]):  # who is displaced
                gaps[row] = {}
                for m in dict.fromkeys(("pair", args.masks)):
                    eng.masks = MASKS[m](args.K)
                    gaps[row][m] = eng.coverage(t)["gap_share"]
        out["paths"][name] = {
            "cumulative": dp.PATHS[name]().cumulative[t], **stocks, "accounts": accounts,
            "gap_share": gaps, "g2_ok": all(g[args.masks] < 0.01 for g in gaps.values()),
            "largest_dividend_factor": max(factors.items(), key=lambda kv: kv[1]),
            "g6_ok": all(lo - 1e-12 <= f <= hi for f in factors.values())}
    return out


def main_run_count(args) -> int:
    """New simulations a year: both dividend factors (the unshocked baseline is read, not rerun)."""
    masks = MASKS[args.masks](args.K)
    return len(mc.runs(masks)) + len(mc.runs(masks, response=True))


def main_shared_count(args) -> int:
    """Runs a year in which the pay cut on re-employment plays no part."""
    masks = MASKS[args.masks](args.K)
    return sum(b == 0 or k in mc.NO_PAY_RUNS for r in (False, True) for b, _, k in mc.runs(masks, response=r))


def main_families_text(args) -> str:
    n, years = main_run_count(args), len(args.years)
    rows = [f"Runs a year: {n} ({len(mc.runs(MASKS[args.masks](args.K)))} at dividend factor {args.factors[0]:.2f}, "
            f"the rest at {args.factors[1]:.2f}); {n * years} for {years} years",
            f"A set that differs from a finished one only in --penalty makes {n - main_shared_count(args)} a year and copies "
            "the others", "",
            "Array sets (each needs its own runs; add the flags to --preset main2026):"]
    rows += [f"  {flags or '(none)':40s} {what}" for flags, what in MAIN_FAMILIES]
    rows += ["", "Scored from any set with no new runs, at both ends of the AI cost (kappa 1 and 0.3) and on both",
             "saving bases (net: pay lost in the year; displaced: full cost of every job displaced to date):"]
    rows += [f"  {k:34s} {v or 'all main settings'}" for k, v in MAIN_ROWS.items()]
    return "\n".join(rows)


def main_prepare(out: Path, plan: dict, state: dict) -> None:
    """Write or check the record of a year's settings. Nothing is added to, or
    skipped in, a directory made with other settings, data or person arrays."""
    out.mkdir(parents=True, exist_ok=True)
    prev = out / "plan.json"
    if prev.exists():
        old = json.loads(prev.read_text())
        if old.get("args") != plan["args"]:
            raise RuntimeError(f"{out} holds arrays from other settings; use another --out")
        check_provenance(old, out)
    elif any(out.rglob("*.npz")):
        raise RuntimeError(f"{out} holds arrays without a plan.json, so their settings are unknown; use another --out")
    else:
        save_text(prev, json.dumps(plan, indent=2, default=float))
    if saved_ok(out / "engine.npz"):
        old = np.load(out / "engine.npz")
        bad = [k for k, v in state.items() if k not in old.files or not np.array_equal(old[k], v)]
        if bad:
            raise RuntimeError(f"{out}: {bad} differ from those the saved runs were made with; use another --out")
    else:
        save_npz(out / "engine.npz", **state)


def main_missing(out: Path, args) -> list[tuple]:
    """Runs of a year that are not on disk yet, as (factor, response, (mask, mode, kind))."""
    masks = MASKS[args.masks](args.K)
    return [(f, r, key) for f, r in zip(args.factors, (False, True)) for key in mc.runs(masks, response=r)
            if not saved_ok(out / f"f{f:.2f}" / "s{:02d}_{}_{}.npz".format(*key))]


def main_reuse(out: Path, args) -> int:
    """Copy runs that do not depend on the pay cut on re-employment from a set
    that differs only in it. Both years' records must agree on everything else
    (settings, data build, model version and person arrays). Recorded in reused.json."""
    plan, me = json.loads((out / "plan.json").read_text()), dict(np.load(out / "engine.npz"))
    same = lambda a: {k: v for k, v in a["args"].items() if k != "penalty"}  # noqa: E731
    copied = {}
    for other in sorted(out.parent.parent.glob(f"*/{out.name}")):
        if other == out or not (other / "plan.json").exists() or not saved_ok(other / "engine.npz"):
            continue
        theirs = json.loads((other / "plan.json").read_text())
        z = np.load(other / "engine.npz")
        if same(theirs) != same(plan) or theirs.get("provenance") != plan["provenance"] \
                or set(z.files) != set(me) or not all(np.array_equal(z[k], me[k]) for k in me):
            continue
        for f, _, (b, m, kind) in main_missing(out, args):
            name = Path(f"f{f:.2f}") / f"s{b:02d}_{m}_{kind}.npz"
            if (b == 0 or kind in mc.NO_PAY_RUNS) and saved_ok(other / name):
                (out / name).parent.mkdir(exist_ok=True)
                with np.load(other / name) as a:
                    save_npz(out / name, **a)
                copied[str(name)] = str(other.parent.name)
    if copied:
        log = out / "reused.json"
        save_text(log, json.dumps({**(json.loads(log.read_text()) if log.exists() else {}), **copied}, indent=2))
    return len(copied)


def run_main_year(d: dict, path, t: int, out: Path, args, max_runs: int | None = None) -> tuple[bool, int]:
    """Make the missing runs of one year. Safe to stop at any moment: every file
    is written in one step, and a restart makes only what is missing. Returns
    (finished, runs made)."""
    import displaced_takeup_runs as tk
    from policyengine_uk import CountryTaxBenefitSystem
    from statesim.run import outcomes
    from uk_ai_study import shocks

    period, label = path.simulation_period(t), path.years[t]
    state = main_state(d, path, t, args)
    plan = {"args": main_run_args(args, path, t), "provenance": provenance(), **main_plan_year(d, path, t, args)}
    main_prepare(out, plan, state)
    hh_index, n_hh, base = d["hh_index"], d["n_hh"], d["sim"]
    if not saved_ok(out / "baseline_flag.npz"):
        c = lambda v: base.calculate(v, period=period, map_to="household").values  # noqa: E731
        save_npz(out / "baseline_flag.npz", hh_w=c("household_weight"), hh_n=c("household_count_people"),
                 **outcomes(base, hh_index, n_hh, period))
    reused = main_reuse(out, args)
    if reused:
        print(f"[{label}] {reused} runs copied: the pay cut on re-employment plays no part in them", flush=True)
    lel = float(CountryTaxBenefitSystem().parameters(f"{period}-06-01").gov.hmrc.national_insurance.class_1
                .thresholds.lower_earnings_limit)
    earnings, risk = d["earnings"], state["eligible"]
    weekly = mc.jsa_weekly(d["age"], tk.jsa_eligible(d["age"], earnings, risk, lel), d["pension_income"], period)
    survivor, penalty = earnings * (1 + state["pay_change"]), main_penalty(args)
    todo = main_missing(out, args)
    print(f"[{label}] {len(todo)} of {main_run_count(args)} runs to do", flush=True)
    made = 0
    for fac, _, (b, m, kind) in todo:
        if max_runs is not None and made >= max_runs:
            return False, made
        t0 = time.time()
        mask = se.state_mask(state["rank"], b, args.K)
        x = mc.run_inputs(kind, mask, earnings, survivor, penalty, weekly, d["base_jsa"])
        tab = d["persons"].copy()
        tab["employment_income"], tab["dividend_income"] = x["pay"], d["dividends"] * fac
        tab["displaced"] = mask & (x["work"] == 0)
        sim = shocks.build_shocked_simulation(None, tab, period, base_arrays=d["arrays"])
        if 0 < x["work"] < 1:
            for v in shocks.TRANSITION_ZEROED_VARIABLES:
                vals = np.asarray(d["arrays"][v], float).copy()
                vals[mask] *= x["work"]
                sim.set_input(v, period, vals)
        if m == "claim":
            _set_checked(sim, "would_claim_uc", d["base_flags"] | np.isin(d["bu_id"], np.unique(d["person_bu"][mask])),
                         period)
        if x["jsa"] is not None:
            sim.set_input("jsa_contrib_reported", period, x["jsa"])
        fdir = out / f"f{fac:.2f}"
        fdir.mkdir(exist_ok=True)
        key = f"s{b:02d}_{m}_{kind}"
        save_npz(fdir / f"{key}.npz", **outcomes(sim, hh_index, n_hh, period))
        del sim, tab
        gc.collect()
        made += 1
        print(f"[{label}] f{fac:.2f} {key} {time.time() - t0:.1f}s", flush=True)
    save_text(out / "DONE", time.strftime("%F %T"))
    return True, made


def main_finished(out: Path, args, path, t: int) -> bool:
    """True if a year is complete under these very settings and data (an error under others)."""
    if not (out / "DONE").exists():
        return False
    plan = json.loads((out / "plan.json").read_text())
    if plan.get("args") != main_run_args(args, path, t):
        raise RuntimeError(f"{out} is done under other settings; use another --out")
    check_provenance(plan, out)
    if not all(saved_ok(out / x) for x in ("engine.npz", "baseline_flag.npz")) or main_missing(out, args):
        (out / "DONE").unlink()  # a file was lost or damaged after the year ended: make it again
        return False
    return True


def compare_static(out: Path, static: Path) -> dict:
    """Runs of ``--rank person`` against ``statesim.evidence``'s own arrays
    (``src_f100``): the same inputs, so the same households, run by run."""
    worst = {}
    for p in sorted((out / "f1.00").glob("s*.npz")):
        ref = static / ("s00_all.npz" if p.name.startswith("s00") else p.name)
        if ref.exists():
            a, b = np.load(p), np.load(ref)
            worst[p.stem] = max(float(np.abs(a[k] - b[k]).max()) for k in OUTCOMES)
    return {"runs_compared": len(worst), "max_abs_diff_gbp": worst, "pass": bool(worst) and max(worst.values()) <= 1.0}


def main_try_score(ms, root: Path, args, year: int) -> bool:
    """Score what is not scored yet. The arrays are safe, so an error is shown and the runs go on."""
    try:
        ms.score(root, args)
        return True
    except Exception:
        traceback.print_exc()
        print(f"[{year}] scoring failed; the runs go on", flush=True)
        return False


def run_main(args) -> None:  # pragma: no cover - needs Microcosm
    path = dp.PATHS[args.path]()
    if args.families:
        print(main_families_text(args))
        return
    root = main_root(args)
    ts = [t for t, y in enumerate(path.years) if y in args.years]
    if args.compare_static:
        print(json.dumps(compare_static(root / "2027", args.compare_static), indent=2))
        return
    import main_score as ms  # reads this module as ``run_path``

    if args.summarise:
        ms.score(root, args)
        return
    if args.plan:
        print(main_families_text(args), "\n", flush=True)
    d, loaded, plans, left, failed = None, None, [], args.max_runs, False
    for t in ts:
        out, period = root / str(path.years[t]), path.simulation_period(t)
        if not args.plan and main_finished(out, args, path, t):
            print(f"[{path.years[t]}] already done", flush=True)
            failed |= not main_try_score(ms, root, args, path.years[t])  # in case it was stopped before scoring
            continue
        if loaded != period:
            d = None
            gc.collect()
            d, loaded = load_year(period), period
        if args.plan:
            p = main_plan_year(d, path, t, args)
            plans.append(p)
            for name, x in p["paths"].items():
                print(json.dumps({"year": p["year"], "path": name, "runs": p["n_runs"],
                                  **{k: v for k, v in x.items() if k != "accounts"},
                                  "profit_bn": {k: a["profit"] / 1e9 for k, a in x["accounts"].items()}},
                                 default=float), flush=True)
            continue
        done, made = run_main_year(d, path, t, out, args, left)
        left = None if left is None else left - made
        if not done:
            print(f"stopped after --max-runs; {root} can be resumed", flush=True)
            return
        if not main_finished(out, args, path, t):
            raise RuntimeError(f"{out}: the year ended but files are missing or damaged; start again to remake them")
        failed |= not main_try_score(ms, root, args, path.years[t])  # nothing waits for the last year
    if args.plan:
        ms.OUT.mkdir(parents=True, exist_ok=True)
        save_text(ms.OUT / f"{main_family(args)}_plan.json",
                  json.dumps({"provenance": provenance(), "years": plans}, indent=2, default=float) + "\n")
    if failed:
        print("the runs are done, but scoring failed: see above, then start again or use --summarise", flush=True)
        raise SystemExit(3)  # main_runs.sh goes on to the next year on this code


# ------------------------------------------------------------------ CLI
def parse(argv):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--preset", choices=sorted(PRESETS), help="main2026: the main case aligned with the static model")
    a.add_argument("--families", action="store_true", help="preset: list array sets, run counts and scoring rows; no data")
    a.add_argument("--survivor-pay", default="none", choices=mc.PAY_RULES,
                   help="preset: no change (main), net zero by occupation, or the share rho of the saving (own arrays)")
    a.add_argument("--public-ratio", type=float, default=mc.ev.PUBLIC_RATIO,
                   help="preset, with --survivor-pay: public employees' odds of job loss relative to private ones")
    a.add_argument("--max-runs", type=int, help="preset: stop after this many new runs (a quick check; resumable)")
    a.add_argument("--compare-static", type=Path, metavar="SRC_F100",
                   help="preset, with --rank person: compare saved runs with the static ones")
    a.add_argument("--path", default="linear", choices=sorted(dp.PATHS))
    a.add_argument("--years", type=int, nargs="*", help="calendar years to run (default: all in the path)")
    a.add_argument("--K", type=int, default=4)
    a.add_argument("--masks", default="pair", choices=sorted(MASKS))
    a.add_argument("--rank", default="risk", choices=["risk", "person"])
    a.add_argument("--rule", default="exposure")
    a.add_argument("--dynamics", default="hazard", choices=["off", "hazard", "hazard-stub"])
    a.add_argument("--inactive-share", nargs="+", default=["default"],
                   help="item C's share of unemployment exits to inactivity: 'default', 'x02' or a number "
                        "(several only with --plan)")
    a.add_argument("--immediate-share", type=float, default=0.0,
                   help="share j of the displaced re-employed at lag 0 (HazardDynamics.immediate_share); "
                        "0 (default) reproduces earlier results and names")
    a.add_argument("--age-bands", default="all", choices=["all", "by-age"])
    a.add_argument("--jsa", default="unemployed", choices=["unemployed", "round4"])
    a.add_argument("--closure", default="round4", choices=CLOSURES,
                   help="round4, a, b: pre-registered; c: NOT pre-registered (literature review 2026-12-09)")
    # account flags apply to every closure in the call (with --plan --closure c, also to the round4/a/b rows)
    a.add_argument("--payout", type=float, default=None, help="payout share of post-tax profit (default 0.5)")
    a.add_argument("--uk-share", type=float, default=None,
                   help="UK-household share of the payout (default 0.5; 0.25 under closure c)")
    a.add_argument("--kappa", type=float, default=None,
                   help="net cost-saving share after AI/capital input cost (default 1; 0.3 under closure c)")
    a.add_argument("--price-share", type=float, default=None,
                   help="price pass-through share of the net saving (default 0; 0.3 under closure c)")
    a.add_argument("--price-phase-years", type=int, default=None,
                   help="years over which the price share phases in from 0 (default 0; 4 under closure c)")
    a.add_argument("--rho", type=float, default=None, help="closure c: survivors' share of net rent (default 0.15)")
    a.add_argument("--price-household-share", type=float, default=0.0,
                   help="share of the price line reaching UK households as a price-level fall (scoring only; "
                        "default 0: above 0 is a memo item, and 1 is an upper bound)")
    a.add_argument("--real-terms", type=int, default=0, metavar="YEAR",
                   help="with --summarise, also report the net cost and account in YEAR prices (model CPI) and the stocks")
    a.add_argument("--penalty", type=float, default=None,
                   help="pay penalty on re-employment (default the model's 0.1); changes the 're' and 'tax' runs, "
                        "so the arrays get their own directory (_penP)")
    a.add_argument("--hazard-scale", type=float, default=1.0,
                   help="item C's hazard_scale (scoring only; round4/a arrays; recession sensitivity 0.5)")
    a.add_argument("--factors", type=float, nargs=2, default=list(FACTORS),
                   help="bracketing dividend factors for path runs (interpolated per closure)")
    a.add_argument("--takeup", default="constant", choices=TAKEUP,
                   help="'constant': round-4 q' (every recorded result); 'f': item F's claim probability")
    a.add_argument("--takeup-setting", default="round4",
                   choices=["round4", "dwp_caseload_fye2025", "flags_only", "full"],
                   help="item F's named q' (takeup.SETTINGS); only with --takeup f")
    a.add_argument("--takeup-elasticity", type=float, default=0.0,
                   help="item F's entitlement gradient (sensitivity; F cites 0.46 and 0.78); only with --takeup f")
    a.add_argument("--out", type=Path, default=ARRAY_ROOT)
    a.add_argument("--dividend-factor", type=float, default=None,
                   help="override: run at this one factor only (the smoke uses 1.00)")
    for flag in ("--plan", "--smoke", "--summarise", "--gate-statesim", "--gate-spells", "--compare-smoke"):
        a.add_argument(flag, action="store_true")
    preset = a.parse_known_args(argv)[0].preset
    if preset:
        a.set_defaults(**PRESETS[preset])
    args = a.parse_args(argv)
    if preset:
        check_preset_args(a, args)
        return args
    for name in ("families", "survivor_pay", "public_ratio", "max_runs", "compare_static"):
        if getattr(args, name) != a.get_default(name):
            a.error(f"--{name.replace('_', '-')} needs --preset")
    if args.smoke or args.compare_smoke:
        args.path, args.years, args.dynamics, args.rank, args.K = "single_cohort", [2027], "off", "person", 4
        args.masks, args.dividend_factor, args.closure = "single", 1.0, "round4"
    if len(args.inactive_share) > 1 and not args.plan:
        a.error("several --inactive-share values only with --plan")
    if not 0 <= args.immediate_share < 1:
        a.error("--immediate-share must lie in [0, 1)")
    if args.immediate_share and args.dynamics != "hazard":
        a.error("--immediate-share needs --dynamics hazard")
    if args.factors[0] >= args.factors[1]:
        a.error("--factors must be increasing")
    if args.takeup == "constant" and (args.takeup_setting != "round4" or args.takeup_elasticity):
        a.error("--takeup-setting and --takeup-elasticity need --takeup f")
    if args.takeup_elasticity < 0:
        a.error("--takeup-elasticity must be non-negative")
    if args.takeup != "constant" and not (args.plan or args.summarise):
        a.error("--takeup is a scoring choice: use it with --plan or --summarise (runs do not depend on it)")
    if args.rho is not None and args.closure != "c":
        a.error("--rho needs --closure c")
    if args.kappa is not None and args.closure == "b":
        a.error("--kappa is not defined for closure (b): its rule min(U, lam S_t) is on the gross saving")
    if args.rho is not None and not 0 <= args.rho <= 1:
        a.error("--rho must lie in [0, 1]")
    try:
        closure_params(args, args.closure)
    except ValueError as e:
        a.error(str(e))
    if not 0 <= args.price_household_share <= 1:
        a.error("--price-household-share must lie in [0, 1]")
    if args.price_household_share != 0.0 and not args.summarise:
        a.error("--price-household-share is a scoring choice: use it with --summarise")
    if args.hazard_scale <= 0:
        a.error("--hazard-scale must be positive")
    if args.hazard_scale != 1.0 and (args.dynamics != "hazard" or not (args.plan or args.summarise)):
        a.error("--hazard-scale is a scoring choice with --dynamics hazard: use it with --plan or --summarise")
    if args.hazard_scale != 1.0 and args.closure == "b":
        a.error("closure (b) arrays depend on the dynamics they were made with; --hazard-scale needs new (b) runs")
    return args


def check_preset_args(a, args) -> None:
    """Flags that a preset does not read are an error, never silently ignored."""
    read = {"preset", "families", "survivor_pay", "public_ratio", "max_runs", "compare_static", "path",
            "years", "K", "masks", "rank", "rule", "factors", "penalty", "rho", "kappa", "out", "plan", "summarise"}
    ignored = [k for k, v in vars(args).items() if k not in read and v != a.get_default(k)]
    if ignored:
        a.error(f"--preset does not read {ignored}: scoring settings are the rows of MAIN_ROWS")
    if args.survivor_pay == "none" and args.public_ratio != mc.ev.PUBLIC_RATIO:
        a.error("--public-ratio needs --survivor-pay occupation or rho: otherwise every ratio is a scoring row")
    if not 0 <= args.public_ratio <= 1:
        a.error("--public-ratio must lie in [0, 1]")
    if args.survivor_pay != "rho" and (args.rho is not None or args.kappa is not None):
        a.error("--rho and --kappa need --survivor-pay rho: otherwise both ends of kappa are scored from the same runs")
    if args.rho not in (None, ec.RHO_C):
        a.error("--rho is fixed at 0.15 in the preset")
    if args.kappa not in (None, *ec.MAIN_KAPPAS):
        a.error("--kappa must be 1 or 0.3 in the preset")
    if args.penalty is not None and not 0 <= args.penalty < 1:
        a.error("--penalty must lie in [0, 1)")
    if not 1.0 <= args.factors[0] < args.factors[1]:
        a.error("--factors must start at 1 or above and increase")
    args.years = args.years or list(MAIN_YEARS)
    if args.path == "single_cohort":
        args.years = [MAIN_YEARS[0]]


def main(argv=None) -> None:  # pragma: no cover - remote
    args = parse(sys.argv[1:] if argv is None else argv)
    if args.preset:
        run_main(args)
        return
    path = dp.PATHS[args.path]()
    SUMMARY_ROOT.mkdir(parents=True, exist_ok=True)
    if args.gate_statesim:
        res = gate_statesim(args.rule)
        (SUMMARY_ROOT / "gate_G1a.json").write_text(json.dumps(res, indent=2))
        print(json.dumps(res, indent=2))
        return
    if args.gate_spells:
        j = args.immediate_share
        res = gate_spells(args.rule, immediate_share=j)
        name = f"gate_spells_single_cohort_j{j:g}.json" if j else "gate_spells_single_cohort.json"
        (SUMMARY_ROOT / name).write_text(json.dumps(res, indent=2))
        return
    root = args.out / run_name(args)
    if args.compare_smoke:
        res = compare_smoke(root / "2027")
        (SUMMARY_ROOT / "gate_G1b.json").write_text(json.dumps(res, indent=2))
        print("G1b pass:", res["pass"])
        return
    ts = [t for t, y in enumerate(path.years) if not args.years or y in args.years]
    if args.summarise:
        dyn = None if args.smoke else dyn_settings(args)
        tu = takeup_settings(args)
        prm = closure_params(args, args.closure)
        prm = None if prm == ec.ClosureParams() and args.closure != "c" else prm
        rho = rho_of(args) if args.closure == "c" else None
        res = [summarise_year(root / str(path.years[t]), closure=args.closure, dyn=dyn, takeup=tu, params=prm,
                              rho=rho, price_household_share=args.price_household_share,
                              real_terms=args.real_terms) for t in ts]
        (SUMMARY_ROOT / f"{plan_name(args)}_{args.closure}{takeup_tag(tu)}{params_tag(args)}_summary.json").write_text(
            json.dumps(res, indent=2, default=float))
        print(json.dumps(res, indent=2, default=float))
        return
    variants = args.inactive_share if args.dynamics == "hazard" else [None]
    need_lam = args.plan or args.closure == "b"
    loaded: dict = {}
    lam: dict = {}
    plans: dict = {v: [] for v in variants}
    p0 = path.simulation_period(0)
    for t in ([0] if need_lam and 0 not in ts else []) + ts:
        period = path.simulation_period(t)
        if period not in loaded:
            loaded.clear()
            gc.collect()
            loaded[period] = load_year(period)
        d = loaded[period]
        cohorts, rank = cohorts_and_rank(d, path, args)
        for v in variants:
            dyn = dynamics(dyn_settings(args, v))
            if need_lam and v not in lam:
                if period != p0:
                    raise RuntimeError("lam must be computed on the first year's period")
                lam[v] = closure_lambda(d, args, dyn)
            if t not in ts:
                continue
            eng = make_engine(d, cohorts, rank, args, dyn)
            if args.plan:
                p = year_plan(eng, d, path, t, closure=args.closure, lam=lam.get(v), factors=factors_of(args),
                              params={c: closure_params(args, c) for c in CLOSURES}, rho=rho_of(args))
                p["n_runs"] = len(p.pop("runs")) * len(factors_of(args)) + 1  # plus the baseline
                p["dyn"] = dyn_settings(args, v)
                if takeup_settings(args) is not None:  # recorded only; no plan quantity depends on take-up
                    p["takeup"] = takeup_settings(args)
                plans[v].append(p)
                print(json.dumps({k: p[k] for k in ("year", "unemployed", "n_runs")}, default=float),
                      {c: round(a["profit"] / 1e9, 3) for c, a in p["accounts"].items()}, flush=True)
                continue
            out = root / str(path.years[t])
            if (out / "DONE").exists():
                if json.loads((out / "plan.json").read_text()).get("args") != run_args(args, t):
                    raise RuntimeError(f"{out} is done under other settings; use another --out")
                check_provenance(json.loads((out / "plan.json").read_text()), out)
                print(f"[{path.years[t]}] already done", flush=True)
                continue
            run_year(d, eng, rank, path, t, out, args, lam=lam.get(v))
    if args.plan:
        for v in variants:
            (SUMMARY_ROOT / f"{plan_name(args, v)}{takeup_tag(takeup_settings(args))}{params_tag(args)}_plan.json"
             ).write_text(
                json.dumps(plans[v], indent=2, default=float))


if __name__ == "__main__":
    main()
