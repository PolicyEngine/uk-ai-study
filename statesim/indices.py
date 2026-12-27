"""The main case under six exposure indices, scored from the saved runs.

An index changes only who is likely to lose a job. Displacement probabilities
enter statesim/evidence.py as weights on the enumerated states, so the runs of
the main case serve every index and nothing is simulated. Total job losses stay
at 7 per cent of employees, public employees keep half the private odds, and
the profit account is recomputed for each index, because the workers displaced
have different pay.

Usage: python -m statesim.indices OUT.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from statesim import engine, evidence as ev, policy, wage_cuts as wc
from statesim.run import OUT_ROOT

EVIDENCE = Path(__file__).resolve().parents[1] / "results/evidence"
MAIN = "c_aioe"
MEASURES = (MAIN, "felten_aioe", "eloundou_beta", "dsit_aioe", "dsit_llm", "ilo_genai_2025")


def summary(st, p, dec) -> dict:
    """Who loses the job: rate by decile and the average pay of the displaced."""
    pp = st.pp
    by = lambda x: np.bincount(dec[pp["hh_index"]], weights=x, minlength=11)  # noqa: E731
    lose, emp = by(pp["weight"] * p), by(pp["weight"] * st.employed)
    return {"job_loss_rate_decile1_pct": float(100 * lose[1] / emp[1]), "job_loss_rate_decile10_pct": float(100 * lose[10] / emp[10]),
            "mean_pay_displaced": float((pp["weight"] * p) @ pp["earnings"] / (pp["weight"] @ p))}


def absorbed(st, p) -> float:
    """Income tax, employee NI and benefits as a share of pay lost, before profits (%)."""
    w, parts = st.base["hh_w"], ev.job_loss_parts(st, p)
    q = np.where(st.pp["rank"] < st.K, p, 0.0)
    lost = float((st.pp["weight"] * q) @ st.pp["earnings"]) * engine.lost_pay_share(engine.SPELL_WEIGHTS, st.cfg["penalty"])
    x = wc.pence(st.base, parts, w, lost)
    return x["income_tax"] + x["employee_ni"] + x["benefits"]


def main(path: str, root: Path = OUT_ROOT) -> None:  # pragma: no cover - needs the runs
    from uk_ai_study.checkpoint import certified_data_build_id, code_fingerprint
    from analysis.dynamics.index_runs import person_exposure
    st = ev.Setting(wc.BASE, root)
    pair, saved = (st, ev.Setting("src_f115", root)), st.exposure
    dec, out = policy.person_deciles(st), {}
    for m in MEASURES:
        st.exposure = person_exposure(st.pp["group"], st.employed, st.pp["weight"], m, "raw")
        if m == MAIN:
            assert np.allclose(st.exposure[st.employed], saved[st.employed]), "the saved exposure is not reproduced"
        p = ev.probabilities(st)
        r = {k: ev.evaluate(st, pair, kept=v) for k, v in ev.KEPT.items()}
        out[m] = {k: {q: x[q] for q in ("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "gini_change_pp", "expected_displaced_m")} for k, x in r.items()}
        out[m] |= summary(st, p, dec) | {"absorbed_pct": absorbed(st, p)}
        print(m, {k: round(v["cost_bn"], 2) for k, v in out[m].items() if isinstance(v, dict)}, round(out[m]["ai_free"]["pov_bhc_pp"], 3), flush=True)
    check(out)
    res = {"measures": out, "_metadata": {"certified_data_build_id": certified_data_build_id(), "code_fingerprint": code_fingerprint(Path(__file__))}}
    Path(path).write_text(json.dumps(res, indent=2))
    print("wrote", path)


def check(out: dict) -> None:  # pragma: no cover - needs the runs
    """The paper's own index gives the main case as published; every index displaces the same number."""
    base = json.loads((EVIDENCE / "evidence_results.json").read_text())
    total = json.loads((EVIDENCE / "deciles.json").read_text())["absorbed_pct"]["total"][-1]
    assert abs(out[MAIN]["absorbed_pct"] - total) < 1e-6
    for k in ev.KEPT:
        for q in ("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "gini_change_pp"):
            assert abs(out[MAIN][k][q] - base[k]["rule_exposure"][q]) < 1e-9, (k, q)
        n = [x[k]["expected_displaced_m"] for x in out.values()]
        assert max(n) / min(n) - 1 < 1e-6


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1])
