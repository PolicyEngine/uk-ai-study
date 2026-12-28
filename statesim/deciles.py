"""The main case by decile of household income, scored from the saved runs.

Deciles hold a tenth of people each and are fixed at the baseline: households
are ranked by equivalised HBAI income before housing costs. Money is summed
over the households of a decile, so a percentage is the decile's total change
over its total net income without AI. Outcomes are expectations over the states
of statesim/evidence.py; nothing is drawn at random and nothing is simulated.

The pay-cut column reads the saved run of statesim/wage_cuts.py, which removes
the same expected pay from the same people.

Usage: python -m statesim.deciles OUT.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from statesim import engine, evidence as ev, policy, wage_cuts as wc
from statesim.run import OUT_ROOT

EVIDENCE = Path(__file__).resolve().parents[1] / "results/evidence"
GROUPS = [*range(1, 11), "all"]


def sums(values, w, dec) -> np.ndarray:
    """Weighted sum of a household array in each decile, then in total."""
    s = np.bincount(dec, weights=w * values, minlength=11)[1:]
    return np.append(s, s.sum())


def income_change(base, gen, fac) -> tuple:
    """Expected change in net income (£ per household), in all states and in those with a job loss.

    ``gen`` yields (household weight, outcome); its first item is the state with no job lost."""
    total, hit, p_hit = (np.zeros(len(base)) for _ in range(3))
    for i, (wt, o) in enumerate(gen):
        d = wt * (np.divide(o["eq"], fac, out=np.zeros(len(base)), where=fac > 0) - base)
        total += d
        if i:
            hit += d
            p_hit += wt
    return total, hit, p_hit


def table(st, pair, root) -> dict:  # pragma: no cover - needs the runs
    w, n, pp = st.base["hh_w"], st.base["hh_n"], st.pp
    dec, p = policy.person_deciles(st), ev.probabilities(st)
    fac, _ = policy.factors(st)
    base = np.divide(st.base["equiv_hbai_household_net_income"], fac, out=np.zeros(st.n_hh), where=fac > 0)
    to_hh = lambda x: np.bincount(pp["hh_index"], weights=x, minlength=st.n_hh)  # noqa: E731
    v = wc.VARIANTS["main"]
    pay = to_hh(wc.cuts(st, v) * pp["earnings"])
    net = sums(base, w, dec)
    parts = ev.job_loss_parts(st, p)
    back = {k: sign * (parts[k] - st.base[k]) for k, sign in
            (("income_tax", -1), ("national_insurance", -1), ("household_benefits", 1))}
    change, acc = {}, {}
    for label, kept in wc.KEPT.items():
        a = ev.account(st, p, None, kept)
        alpha = (a["dividend_factor"] - 1) / (pair[1].cfg["dividend_factor"] - 1)
        change[label] = income_change(base, ev.combos(st, p, engine.SPELL_WEIGHTS, ev.UC_Q, ev.JSA_TAKEUP, pair, alpha), fac)
        o = wc.as_outcome(wc.pay_cut_outcome(st, root, "main", label))
        acc[label] = income_change(base, [(np.ones(st.n_hh), o)], fac)[0]
    pct = lambda x: (100 * sums(x, w, dec) / net).tolist()  # noqa: E731
    hit, p_hit = change["ai_free"][1:]
    lost = sums(pay, w, dec)
    out = {
        "groups": GROUPS, "people_m": (sums(n, w, dec) / 1e6).tolist(), "net_income_bn": (net / 1e9).tolist(),
        "employees_losing_job_pct": (100 * sums(to_hh(pp["weight"] * p), 1.0, dec)
                                     / sums(to_hh(pp["weight"] * st.employed), 1.0, dec)).tolist(),
        "pay_lost_bn": (lost / 1e9).tolist(), "pay_lost_pct_of_net_income": pct(pay),
        "net_income_change_pct": {k: pct(c[0]) for k, c in change.items()},
        "net_income_change_if_job_lost_pct": (100 * sums(hit, w, dec) / sums(p_hit * base, w, dec)).tolist(),
        "pay_cut_net_income_change_pct": {k: pct(c) for k, c in acc.items()},
        "absorbed_pct": {**{k: (100 * sums(b, w, dec) / lost).tolist() for k, b in back.items()},
                         "total": (100 * sums(sum(back.values()), w, dec) / lost).tolist()},
        "net_income_change_bn": {k: (sums(c[0], w, dec) / 1e9).tolist() for k, c in change.items()},
        "smallest_sample_households": int(np.bincount(dec, minlength=11)[1:].min() // 10 * 10),
    }
    rng, draws = np.random.default_rng(20261227), []
    for _ in range(200):  # households resampled, deciles and profit account fixed
        m = np.bincount(rng.integers(0, st.n_hh, st.n_hh), minlength=st.n_hh) * w
        b = sums(base, m, dec)
        draws.append((sums(change["ai_free"][0], m, dec) / b, sums(acc["ai_free"], m, dec) / b,
                      sums(change["ai_free"][0] - acc["ai_free"], m, dec) / b))
    se = 100 * np.std(draws, axis=0, ddof=1)
    alpha = (ev.account(st, p)["dividend_factor"] - 1) / (pair[1].cfg["dividend_factor"] - 1)
    job = wc.per_household(st, ev.combos(st, p, engine.SPELL_WEIGHTS, ev.UC_Q, ev.JSA_TAKEUP, pair, alpha))
    se_job = wc.bootstrap(st, job, [np.zeros(st.n_hh)] * 3, pay)
    out["main_case_se"] = {k: se_job[k] for k in ("cost_bn", "pov_bhc_pp", "pov_ahc_pp")}  # AI free; corporation tax held fixed
    out["se_pp"] = dict(zip(("ai_free", "pay_cut_ai_free", "job_loss_minus_pay_cut"), se.tolist()))
    check(out, float(w @ (st.base["gov_balance"] - parts["gov_balance"])))
    return out


def check(t: dict, household_side: float) -> None:  # pragma: no cover - needs the runs
    """The deciles add up to numbers the paper already reports."""
    m = json.loads((EVIDENCE / "wage_cuts.json").read_text())["variants"]["main"]
    q = m["pence"]["job_loss"]
    assert abs(t["pay_lost_bn"][-1] / m["gross_loss_bn"] - 1) < 1e-6
    assert abs(t["absorbed_pct"]["total"][-1] - q["income_tax"] - q["employee_ni"] - q["benefits"]) < 1e-3
    assert abs(household_side / 1e9 / (q["total"] / 100 * m["gross_loss_bn"]) - 1) < 1e-6
    assert abs(t["employees_losing_job_pct"][-1] - 7) < 0.01
    assert max(t["people_m"][:10]) / min(t["people_m"][:10]) < 1.01


def main(path: str, root: Path = OUT_ROOT) -> None:  # pragma: no cover - needs the runs
    st = ev.Setting(wc.BASE, root)
    res = table(st, (st, ev.Setting("src_f115", root)), root)
    from uk_ai_study.checkpoint import certified_data_build_id, code_fingerprint
    res["_metadata"] = {"certified_data_build_id": certified_data_build_id(), "code_fingerprint": code_fingerprint(Path(__file__))}
    Path(path).write_text(json.dumps(res, indent=2))
    print("wrote", path)


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1])
