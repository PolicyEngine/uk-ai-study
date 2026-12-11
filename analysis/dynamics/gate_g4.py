"""Gate G4: the 2008-10 recession backcast with spells on.

``analysis/recession_backcast.py`` displaces 2.6 per cent of employees for a
whole year and finds about +1 point of absolute BHC poverty, against an
outturn that did not rise. This script repeats it with the engine, so that
displaced people find work again at item C's rates. No new simulation: it
scores statesim's saved ``uplift_u0`` arrays (no survivor uplift, dividend
factor 1.00, K = 3, all masks). A recession has no AI saving to hand out, so
there is no closed account and no corporation tax line.

Two readings of the same gate:

- ``registered``: the gate as registered. The same 2.6% inflow, spells on.
  Its error falls almost by construction, because people who find work again
  lose less pay: the shock is smaller, not the model better.
- ``matched_*``: NOT pre-registered. The inflow is scaled so that the average
  number unemployed equals 2.6% of employees, which is what the 2.6 point rise
  in the unemployment rate measured. ``matched_flow3`` spreads it over three
  equal yearly cohorts and reads the third year; ``matched_year1`` is one cohort.

    python analysis/dynamics/gate_g4.py            # -> dynamics_results/gate_g4/gate_g4.json
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from statesim import engine as se  # noqa: E402
from uk_ai_study.dynamics import engine as de  # noqa: E402

OUT = ROOT / "dynamics_results" / "gate_g4"
#: rise in the LFS unemployment rate, 2008 Q1 to 2010 Q1, as in recession_backcast.py
TARGET = 0.026
#: low row of the immediate re-employment share, RED02 2008-13 (docs/dynamics/GATES.md, ruling (l))
J_RECESSION = 0.145
#: ONS LMS, read 2026-12-11. 2008 Q1 levels in thousands (MGSC unemployed, LF2M
#: inactive 16-64, MGRN employees) and rates in % for 2008 Q1 and 2010 Q1 (MGSX, LF2S).
ONS = {"unemployed_k": 1622, "inactive_k": 9130, "employees_k": 25582,
       "unemployment_rate": (5.2, 8.0), "inactivity_rate": (23.0, 23.6)}


def ons_rises() -> dict:
    """Rises in the two rates at the 2008 Q1 population, both as a share of
    employees, so that they share one base (levels would add population growth)."""
    u0, u1 = ONS["unemployment_rate"]
    i0, i1 = ONS["inactivity_rate"]
    return {"unemployed": ONS["unemployed_k"] / u0 * (u1 - u0) / ONS["employees_k"],
            "inactive": ONS["inactive_k"] / i0 * (i1 - i0) / ONS["employees_k"]}


#: Published outturns. Comparators only: nothing is fitted to them.
BENCHMARKS = {
    "ifs_c124_2007_08_to_2010_11_pp": {
        "absolute_bhc": -1.2, "absolute_ahc": 0.4, "absolute_ahc_significant": False,
        "bhc_by_group": {"working_age_no_children": 0.4, "working_age_parents": -1.0, "children": -2.4,
                         "pensioners": -3.3},
        "ahc_by_group": {"working_age_no_children": 2.1, "working_age_parents": 0.2, "children": -1.4,
                         "pensioners": -0.6},
        "source": "Cribb, Joyce and Phillips (2012), IFS Commentary C124, Tables 4.5 (AHC) and 4.6 (BHC); "
                  "line fixed at 60% of the 1996-97 median"},
    "bargain_et_al_2008_to_2010_pp": {
        "fixed_line_total": -1.9, "fixed_line_policy": -1.7, "fixed_line_other": -0.2,
        "relative_total": -0.3, "relative_policy": -1.0, "relative_other": 0.7,
        "gini_total": -1.4, "gini_policy": -1.0, "gini_other": -0.4,
        "source": "Bargain, Callan, Doorley and Keane (2013), IZA DP 7737, Table A.6 (Shorrocks-Shapley columns); "
                  "line fixed at 60% of the 2008 median. 'Other' is everything except tax-benefit policy, "
                  "not job loss alone"},
    "ons_lfs_2008q1_to_2010q1_pp": {
        "unemployment_rate_16plus": 2.8, "inactivity_rate_16_64": 0.6, "employment_rate_16_64": -2.8,
        "source": "ONS LMS series MGSX (5.2 to 8.0), LF2S (23.0 to 23.6), LF24 (73.0 to 70.2), read 2026-12-11. "
                  "Today's vintage has +2.8 for unemployment; the paper's 2.6 is kept"},
}


@dataclass(frozen=True)
class WholeYearOut:
    """Spells off: a whole year without pay, with ``jsa`` months of JSA."""

    jsa: int = de.JSA_MAX_MONTHS

    def year_states(self, band, lag):
        return {de.YearState(12, self.jsa if lag == 0 else 0, "out"): 1.0}

    def unemployed_share(self, band, lag):
        return 1.0

    def inactive_share(self, band, lag):
        return 0.0


def cohort_rates(dyn, target: float, profile, band: str = "all") -> list[float]:
    """Yearly displacement rates in the proportions of ``profile`` (first year
    first) whose average unemployed stock in the last year is ``target`` (share
    of employees)."""
    n = len(profile)
    k = target / sum(a * dyn.unemployed_share(band, n - 1 - c) for c, a in enumerate(profile))
    return [k * a for a in profile]


def inactive_to_unemployed(dyn, profile, band: str = "all") -> float:
    """Inactive per unemployed displaced person in the last year of ``profile``."""
    n = len(profile)
    stock = lambda f: sum(a * f(band, n - 1 - c) for c, a in enumerate(profile))  # noqa: E731
    return stock(dyn.inactive_share) / stock(dyn.unemployed_share)


def share_for_ratio(ratio: float, make, profile) -> float:
    """Inactive share at which ``make(share)`` has the given inactive/unemployed ratio (bisection)."""
    lo, hi = 0.0, 0.9
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if inactive_to_unemployed(make(mid), profile) < ratio else (lo, mid)
    return (lo + hi) / 2


def score(weights, outcome, hh_w, hh_n, base) -> dict:
    """Expected household poverty and pooled incomes over (weight, outcome) pairs.

    Returns per-household expected poverty indicators minus baseline (``d_bhc``,
    ``d_ahc``), and the changes in relative BHC poverty and the Gini, in points.
    """
    n = len(hh_w)
    pb, pa, total = np.zeros(n), np.zeros(n), np.zeros(n)
    vals, wts = [], []
    for key, wt in weights:
        o = outcome(key)
        total += wt
        pb += wt * (o["eq"] < o["thr"])
        pa += wt * (o["eqa"] < o["thra"])
        keep = wt * hh_w > 0
        vals.append(o["eq"][keep])
        wts.append((hh_w * hh_n * wt)[keep])
    if np.abs(total - 1).max() > 1e-9:
        raise RuntimeError("household weights do not sum to one")
    eq, w = base["equiv_hbai_household_net_income"], hh_w * hh_n
    v, vw = np.concatenate(vals), np.concatenate(wts)
    return {"d_bhc": pb - (eq < base["poverty_threshold_bhc"]),
            "d_ahc": pa - (base["equiv_hbai_household_net_income_ahc"] < base["poverty_threshold_ahc"]),
            "relative_bhc_pp": 100 * (relative_poverty(v, vw) - relative_poverty(eq, w)),
            "gini_pp": 100 * (se.gini(v, vw) - se.gini(eq, w))}


def relative_poverty(eq, w) -> float:
    """Share below 60% of the distribution's own weighted median."""
    order = np.argsort(eq)
    cw = np.cumsum(w[order])
    median = eq[order][np.searchsorted(cw, 0.5 * cw[-1])]
    return float(w[eq < 0.6 * median].sum() / cw[-1])


def person_groups(age, hh_index, n_hh) -> dict:
    """Person masks close to the IFS groups: by age and whether anyone in the
    household is under 18 (the IFS uses dependent children in the family, and
    State Pension age, 60 for women in 2008)."""
    child = age < 18
    with_child = np.zeros(n_hh, bool)
    with_child[hh_index[child]] = True
    work = ~child & (age < 65)
    return {"working_age_no_children": work & ~with_child[hh_index],
            "working_age_parents": work & with_child[hh_index], "children": child, "pensioners": age >= 65}


def bootstrap_se(d, w, draws: int = 500, seed: int = 20261211) -> float:
    """Household-bootstrap s.e. of a population mean change, in points."""
    rng, n = np.random.default_rng(seed), len(d)
    est = []
    for _ in range(draws):
        m = np.bincount(rng.integers(0, n, n), minlength=n)
        est.append(100 * (m * w * d).sum() / (m * w).sum())
    return float(np.std(est, ddof=1))


def main() -> None:  # pragma: no cover - needs statesim's saved arrays
    from statesim import results as sr

    st = sr.Setting("uplift_u0")
    if st.cfg["wage_uplift"] != 0 or st.cfg["dividend_factor"] != 1:
        raise RuntimeError("uplift_u0 must have no uplift and a dividend factor of 1")
    pp, base = st.pp, st.base
    people = de.People(pp["hh_index"], pp["weight"], pp["eligible"].astype(bool), pp["age"], st.n_hh)
    employees = float(pp["weight"][st.employed].sum())
    inclusion = lambda r: de.rule_probabilities(  # noqa: E731
        "uniform", r, weight=pp["weight"], eligible=pp["eligible"], employed=st.employed, group=pp["group"],
        exposure=st.exposure, age=pp["age"], earnings=pp["earnings"])
    hazard = lambda j=0.0, **kw: de.HazardDynamics(  # noqa: E731
        de.spells_state_probabilities(**kw), immediate_share=j)
    default, q = hazard(), se.TAKEUP_Q
    one, flow = (1,), (1, 1, 1)
    rises = ons_rises()
    share = share_for_ratio(rises["inactive"] / rises["unemployed"], lambda x: hazard(inactive_share=x), flow)
    # name: (dynamics, inflow profile, unemployed stock to match or None, q)
    cases = {
        "bridge_whole_year_survey_takeup": (WholeYearOut(), one, None, 0.0),
        "bridge_whole_year_no_jsa_survey_takeup": (WholeYearOut(0), one, None, 0.0),
        "bridge_whole_year": (WholeYearOut(), one, None, q),
        "registered": (default, one, None, q),
        "registered_survey_takeup": (default, one, None, 0.0),
        "matched_year1": (default, one, TARGET, q),
        "matched_flow3": (default, flow, TARGET, q),
        "matched_flow3_survey_takeup": (default, flow, TARGET, 0.0),
        "matched_flow3_no_inactivity": (hazard(inactive_share=0.0), flow, TARGET, q),
        "matched_flow3_ons_inactivity": (hazard(inactive_share=share), flow, TARGET, q),
        "matched_flow3_no_returns": (hazard(inactive_returns=False), flow, TARGET, q),
        "matched_flow3_half_hazards": (hazard(hazard_scale=0.5), flow, TARGET, q),
        "matched_flow3_j0.145": (hazard(J_RECESSION), flow, TARGET, q),
        "matched_front_loaded": (default, (3, 2, 1), TARGET, q),
        "matched_front_loaded_half_hazards": (hazard(hazard_scale=0.5), (3, 2, 1), TARGET, q),
        "bridge_whole_year_ons_stock": (WholeYearOut(), one, rises["unemployed"], q),
        "matched_flow3_ons_stock": (default, flow, rises["unemployed"], q),
    }
    w = base["hh_w"] * base["hh_n"]
    groups = person_groups(pp["age"], pp["hh_index"], st.n_hh)
    by_group = lambda d: {k: 100 * float(np.average(d[pp["hh_index"][m]], weights=pp["weight"][m]))  # noqa: E731
                          for k, m in groups.items()}
    rows = {}
    for name, (dyn, profile, stock, qk) in cases.items():
        rates = [TARGET] if stock is None else cohort_rates(dyn, stock, profile)
        cohorts = de.cohort_probabilities(inclusion, np.cumsum(rates))
        eng = de.CohortEngine(people, cohorts, pp["rank"], st.K, dyn, q=qk)
        t = len(profile) - 1

        def outcome(key):
            b, m, ys = key
            return de.household_outcome(lambda r: st.run(f"s{b:02d}_{m}_{r}"), ys)

        s = score(eng.weights(t), outcome, base["hh_w"], base["hh_n"], base)
        rows[name] = {
            "displaced_by_year_pct_employees": [100 * r for r in rates],
            "displaced_total_pct_employees": 100 * sum(rates), "takeup_q": qk,
            "unemployed_pct_employees": 100 * eng.unemployed(t) / employees,
            "inactive_pct_employees": 100 * sum(r * dyn.inactive_share("all", t - c) for c, r in enumerate(rates)),
            "lost_pay_pct_employees": 100 * float((eng.lost_pay_share(t) * pp["weight"]).sum()) / employees,
            "coverage_gap_share": eng.coverage(t)["gap_share"],
            "absolute_bhc_pp": 100 * float((w * s["d_bhc"]).sum() / w.sum()),
            "absolute_bhc_se": bootstrap_se(s["d_bhc"], w),
            "absolute_ahc_pp": 100 * float((w * s["d_ahc"]).sum() / w.sum()),
            "absolute_ahc_se": bootstrap_se(s["d_ahc"], w),
            "largest_household_bhc_pp": 100 * float(np.abs(w * s["d_bhc"]).max() / w.sum()),
            "relative_bhc_pp": s["relative_bhc_pp"], "gini_pp": s["gini_pp"],
            "absolute_bhc_by_group_pp": by_group(s["d_bhc"]), "absolute_ahc_by_group_pp": by_group(s["d_ahc"])}
        print(name, json.dumps({k: rows[name][k] for k in (
            "displaced_total_pct_employees", "unemployed_pct_employees", "inactive_pct_employees",
            "absolute_bhc_pp", "absolute_ahc_pp", "absolute_bhc_by_group_pp", "absolute_ahc_by_group_pp")},
            default=float), flush=True)

    old = json.loads((ROOT / "results" / "robustness" / "recession_backcast.json").read_text())
    off, reg, mat = (rows[k]["absolute_bhc_pp"] for k in ("bridge_whole_year", "registered", "matched_flow3"))
    # registered rule: the error against a flat outturn must shrink (which also
    # rules out a change of sign by more than its own size); measured from the
    # bridge row, not the paper's +0.99, so that only the spells differ
    ok = lambda new, ref: bool(abs(new) < abs(ref))  # noqa: E731
    res = {"target_unemployment_rise_pct": 100 * TARGET, "arrays": "uplift_u0", "config": st.cfg,
           "recession_backcast_json": {"mean": old["mean"], "sd_across_seeds": old["sd_across_seeds"]},
           "benchmarks": BENCHMARKS,
           "ons_rises_pct_employees": {k: 100 * v for k, v in rises.items()},
           "inactive_share_matching_ons_ratio": share, "rows": rows,
           "verdict": {"registered_rule_same_inflow": ok(reg, off),
                       "same_rule_matched_stock_not_preregistered": ok(mat, off)}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "gate_g4.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res["verdict"]))


if __name__ == "__main__":
    main()
