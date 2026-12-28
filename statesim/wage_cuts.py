"""Pay cuts against job losses in the main case, for the same loss of earnings.

The job-loss side is the main case of statesim/evidence.py (setting src_f100,
no new simulations). In the pay-cut world nobody loses a job. Each employee's
annual pay falls by the share they lose in expectation in the main case,

    cut_i = p_i * lost_pay_share,

where p_i is the main-case probability of losing the job (7 per cent of
employees, in proportion to occupational exposure, public employees at half
the private odds) and lost_pay_share covers the months out of work and the
lower pay on return. Expected earnings lost are therefore equal person by
person, and only the way the loss arrives differs. Nothing is random, so one
simulation gives each result.

This is a device for splitting one loss two ways, not a scenario of what AI
would do to pay. Part of the job-loss side is itself lower pay: the 10.6 per
cent cut on return.

Private employers' saving goes through the same closed profit account as in the
main case, so the dividend factor of each pay-cut run is set to its own
account. Pension contributions fall with pay, as they do with months out of
work in the main case; a variant holds them fixed. No National Living Wage
floor is applied (see statesim/evidence.py).

Usage: python -m statesim.wage_cuts run [VARIANT ...]
       python -m statesim.wage_cuts score OUT.json
"""
from __future__ import annotations

import gc
import json
import sys
import time
from pathlib import Path

import numpy as np

from statesim import engine, evidence as ev, ni
from statesim.run import OUT_ROOT, outcomes
from uk_ai_study import shocks

BASE, NAME = "src_f100", "wage_cuts"
FULL_YEAR = {12: 1.0}
PENSION = ("employee_pension_contributions", "pension_contributions_via_salary_sacrifice",
           "pension_contributions_via_bonus_sacrifice", "personal_pension_contributions",
           "employer_pension_contributions")
TAXES = ev.TAXES
_V = {"rule": "exposure", "spells": None, "pension": "with_pay", "uc": "flag"}
#: every variant is run without the profit account (kept 0), with AI free (1)
#: and with AI costing 70 per cent of the saving (0.3)
VARIANTS = {
    "main": _V,
    "uniform": {**_V, "rule": "uniform"},
    "junior": {**_V, "rule": "junior"},
    "full_year": {**_V, "spells": FULL_YEAR},
    "pension_fixed": {**_V, "pension": "fixed"},
    "uc_claim": {**_V, "uc": "claim"},  # upper limit: every family with a cut claims what it is due
}
KEPT = {"no_profit": 0.0, "ai_free": 1.0, "ai_costs_70pct": 0.3}


# ---------------------------------------------------------------- the pay cut
def probabilities(st, rule: str) -> np.ndarray:
    """Main-case odds, zero for people outside the first K employees of a household.

    They never lose a job in the enumerated states, so they are not cut either."""
    return np.where(st.pp["rank"] < st.K, ev.probabilities(st, rule), 0.0)


def cuts(st, variant: dict) -> np.ndarray:
    """Share of annual pay each employee loses: main-case probability times loss."""
    spells = variant["spells"] or engine.SPELL_WEIGHTS
    return probabilities(st, variant["rule"]) * engine.lost_pay_share(spells, st.cfg["penalty"])


def account(st, cut, kept: float, pension: str = "with_pay") -> dict:
    """The main case's closed account, with pay cuts as the source of the saving."""
    pp, w, e = st.pp, st.pp["weight"], st.pp["earnings"]
    public = pp["sector"] == "PUBLIC"
    private = pp["eligible"].astype(bool) & ~public
    lost_ni = ni.employer_saving(e, e * (1 - cut), 0, pp["age"], st.ni_rates)  # same rule as the main case
    pen = cut * pp["employer_pension"] * (pension == "with_pay")
    saved = float((w * (cut * e + lost_ni + pen))[private].sum())
    acc = engine.closed_account(kept * saved, 0.0)
    acc.update(labour_cost_saved=saved, public_employer_ni=float((w * lost_ni)[public].sum()),
               public_pay_saved=kept * float((w * cut * e)[public].sum()),
               dividend_factor=1 + acc["uk_household_payout"] / float((w * pp["dividends"]).sum()))
    return acc


# ---------------------------------------------------------------- scoring
def pence(base, new, w, gross: float) -> dict:
    """Pence of each pound of gross pay lost that falls on the government."""
    d = {k: float(w @ (new[k] - base[k])) / gross * 100 for k in TAXES + ("household_benefits", "gov_balance")}
    out = {"income_tax": -d["income_tax"], "employee_ni": -d["national_insurance"], "employer_ni": -d["ni_employer"],
           "benefits": d["household_benefits"], "total": -d["gov_balance"]}
    out["other"] = out["total"] - sum(out[k] for k in ("income_tax", "employee_ni", "employer_ni", "benefits"))
    return out


def as_outcome(t: dict) -> dict:
    return {"gov": t["gov_balance"], "eq": t["equiv_hbai_household_net_income"],
            "eqa": t["equiv_hbai_household_net_income_ahc"],
            "thr": t["poverty_threshold_bhc"], "thra": t["poverty_threshold_ahc"]}


def per_household(st, gen) -> tuple:
    """Expected cost and probability of poverty (BHC, AHC) of every household."""
    b = as_outcome(st.base)
    cost, pb, pa = b["gov"].copy(), -1.0 * (b["eq"] < b["thr"]), -1.0 * (b["eqa"] < b["thra"])
    for wt, o in gen:
        cost -= wt * o["gov"]
        pb += wt * (o["eq"] < o["thr"])
        pa += wt * (o["eqa"] < o["thra"])
    return cost, pb, pa


def bootstrap(st, job, cut, gross_h, boot=200) -> dict:
    """Household-bootstrap standard errors of the differences, pay cut minus job loss.

    Households are resampled; weights, probabilities and the profit account are fixed."""
    w, n = st.base["hh_w"], st.base["hh_n"]
    d = [c - j for c, j in zip(cut, job)]
    rng, draws = np.random.default_rng(20261227), []
    for _ in range(boot):
        m = np.bincount(rng.integers(0, st.n_hh, st.n_hh), minlength=st.n_hh) * w
        pop = (m * n).sum()
        draws.append((m @ d[0] / 1e9, 100 * (m * n) @ d[1] / pop, 100 * (m * n) @ d[2] / pop,
                      100 * (m @ d[0]) / (m @ gross_h)))
    return dict(zip(("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "pence_per_pound"),
                    np.std(draws, axis=0, ddof=1).tolist()))


def pay_cut_outcome(st, root, name: str, label: str) -> dict:  # pragma: no cover - needs the runs
    """Saved household results of a pay-cut run, on the main case's baseline.

    In ``uc_claim`` the families hit also claim UC they left unclaimed before,
    which is not a cost of the cut, so the same flags with no cut are taken off."""
    t = dict(np.load(root / NAME / f"{name}_{label}.npz"))
    if name == "uc_claim":
        zero = np.load(root / NAME / "uc_claim_zero.npz")
        for k in TAXES + ("household_benefits", "gov_balance", "equiv_hbai_household_net_income",
                          "equiv_hbai_household_net_income_ahc"):
            t[k] = st.base[k] + t[k] - zero[k]
    return t


def compare(root: Path, name: str, basis: str) -> dict:  # pragma: no cover - needs the runs
    from statesim import results
    v, st = VARIANTS[name], ev.Setting(BASE, root, basis)
    pair = (st, ev.Setting("src_f115", root, basis))
    w, e, hw = st.pp["weight"], st.pp["earnings"], st.base["hh_w"]
    spells, cut, p = v["spells"] or engine.SPELL_WEIGHTS, cuts(st, v), probabilities(st, v["rule"])
    gross = float((w * cut * e).sum())
    gross_h = np.bincount(st.pp["hh_index"], weights=cut * e, minlength=st.n_hh)
    assert abs(hw @ gross_h / gross - 1) < 1e-9
    r = {"gross_loss_bn": gross / 1e9, "mean_cut_pct": 100 * gross / float((w * e).sum()), "largest_cut_pct": float(100 * cut.max()),
         "loss_from_lower_pay_on_return_pct": 100 * (1 - sum(ws * int(s) / 12 for s, ws in spells.items())
                                                     / engine.lost_pay_share(spells, st.cfg["penalty"])),
         "pence": {"job_loss": pence(st.base, ev.job_loss_parts(st, p, spells), hw, gross),
                   "pay_cut": pence(st.base, pay_cut_outcome(st, root, name, "no_profit"), hw, gross)}}
    one = np.ones(st.n_hh)
    for label, kept in KEPT.items():
        jacc, cacc = ev.account(st, p, spells, kept), account(st, cut, kept, v["pension"])
        alpha = (jacc["dividend_factor"] - 1) / (pair[1].cfg["dividend_factor"] - 1)
        o = as_outcome(pay_cut_outcome(st, root, name, label))
        gen = lambda: ev.combos(st, p, spells, ev.UC_Q, ev.JSA_TAKEUP, pair, alpha)  # noqa: E731,B023
        job, new = results.summarise(st, gen()), results.summarise(st, [(one, o)])
        for x, a in ((job, jacc), (new, cacc)):
            x["household_side_bn"] = x["cost_bn"]
            x["cost_bn"] -= (a["corporation_tax"] + a["public_employer_ni"]) / 1e9
            x["pence_per_pound"] = 100 * x["cost_bn"] * 1e9 / gross
            for k in ("corporation_tax", "public_employer_ni", "labour_cost_saved"):
                x[f"{k}_bn"] = a[k] / 1e9
            x["dividend_factor"] = a["dividend_factor"]
        r[label] = {"job_loss": job, "pay_cut": new}
        if basis == "period" and name == "main":
            r[label]["difference_se"] = bootstrap(st, per_household(st, gen()), per_household(st, [(one, o)]), gross_h)
    return r


def score(path: str, root: Path = OUT_ROOT) -> None:  # pragma: no cover - needs the runs
    done = [n for n in VARIANTS if all((root / NAME / f"{n}_{k}.npz").exists() for k in KEPT)]
    res = {"variants": {n: compare(root, n, "period") for n in done},
           "annual_ni": {n: compare(root, n, "annual") for n in done if n == "main"}}
    from uk_ai_study.checkpoint import certified_data_build_id, code_fingerprint
    res["_metadata"] = {"certified_data_build_id": certified_data_build_id(),
                        "code_fingerprint": code_fingerprint(Path(__file__)), "variants": VARIANTS, "kept": KEPT}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(res, indent=2))
    print("wrote", path)


# ---------------------------------------------------------------- simulations
def run(names, root: Path = OUT_ROOT) -> None:  # pragma: no cover - needs Microcosm
    import displaced_takeup_runs as tk
    from uk_ai_study.data import PERIOD, microsimulation
    from uk_ai_study.runner import build_person_table

    st, out = ev.Setting(BASE, root), root / NAME
    out.mkdir(parents=True, exist_ok=True)
    sim = microsimulation()
    persons = build_person_table(sim, PERIOD)
    c = lambda v, m="person": sim.calculate(v, period=PERIOD, map_to=m).values  # noqa: E731
    pos = {h: i for i, h in enumerate(c("household_id", "household"))}
    hh_index = np.array([pos[h] for h in c("person_household_id")])
    earnings = persons["employment_income"].to_numpy(float)
    assert np.array_equal(hh_index, st.pp["hh_index"]) and np.array_equal(earnings, st.pp["earnings"])
    flags, person_bu, bu_id = np.asarray(c("would_claim_uc", "benunit"), bool), c("person_benunit_id"), c("benunit_id", "benunit")
    arrays = {v: c(v) for v in list(shocks.TRANSITION_ZEROED_VARIABLES) + ["employment_status"]}

    def simulate(key, cut, variant, factor, claim=None):
        if (out / f"{key}.npz").exists():
            return
        t0 = time.time()
        tab = persons.copy()
        tab["employment_income"] = earnings * (1 - cut)
        tab["dividend_income"] = st.pp["dividends"] * factor
        tab["displaced"] = np.zeros(len(tab), bool)
        new = shocks.build_shocked_simulation(None, tab, PERIOD, base_arrays=arrays)
        if variant["pension"] == "with_pay":
            for v in PENSION:
                new.set_input(v, PERIOD, np.asarray(arrays[v], float) * (1 - cut))
        if variant["uc"] == "claim":
            tk._set_checked(new, "would_claim_uc", flags | np.isin(bu_id, np.unique(person_bu[cut > 0 if claim is None else claim])))
        tmp = out / f".{key}.npz"
        np.savez_compressed(tmp, **outcomes(new, hh_index, st.n_hh, PERIOD))
        tmp.rename(out / f"{key}.npz")
        del new, tab
        gc.collect()
        print(f"[{NAME}] {key} {time.time() - t0:.1f}s", flush=True)

    simulate("check_zero", np.zeros(len(earnings)), _V, 1.0)
    zero, s00 = np.load(out / "check_zero.npz"), st.run("s00_all")
    assert all(np.array_equal(zero[k], s00[k]) for k in s00), "a zero cut must reproduce the main case with no job lost"
    print("CHECK PASSED: a zero cut reproduces s00_all", flush=True)
    for name in names or VARIANTS:
        v = VARIANTS[name]
        cut = cuts(st, v)
        if v["uc"] == "claim":
            simulate(f"{name}_zero", np.zeros(len(earnings)), v, 1.0, claim=cut > 0)
        for label, kept in KEPT.items():
            simulate(f"{name}_{label}", cut, v, account(st, cut, kept, v["pension"])["dividend_factor"])


if __name__ == "__main__":  # pragma: no cover
    run(sys.argv[2:]) if sys.argv[1] == "run" else score(sys.argv[2])
