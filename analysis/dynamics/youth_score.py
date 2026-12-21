"""Score item I (youth hiring margin) from the saved long-run arrays: no simulations.

Rows, for 2027-28 to 2029-30 at both ends of the AI-cost range
(docs/dynamics/youth_hiring.md, sections 5 and 6):

- share s = 0, 0.25 (central), 0.5 and 1 (stress row, fails G2 after 2027-28):
  the non-hire channel gets no contributory JSA;
- s = 0.25 with the non-hire channel left on JSA (splits "who" from "state");
- s = 0.25 with 16-24 hazards for the non-hire channel.

Survivor pay is held at the main case's rate: rho is solved per year so that
closure (c) pays survivors the uplift the runs used (decision 4), and is
reported. Writes aggregates only to ``dynamics_results/run_path/youth/``.

    python analysis/dynamics/youth_score.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import long_run_score as lr  # noqa: E402
import run_path as rp  # noqa: E402

from uk_ai_study.dynamics import engine as de  # noqa: E402
from uk_ai_study.dynamics import paths as dp  # noqa: E402
from uk_ai_study.dynamics import youth as yh  # noqa: E402

OUT = rp.SUMMARY_ROOT / "youth"
YEARS = (2027, 2028, 2029)
#: name: (share, non-hire channel on JSA, 16-24 hazards for the non-hire channel)
ROWS = {f"s{s:g}": (s, False, False) for s in yh.SHARES}
ROWS["s0.25_with_jsa"] = (0.25, True, False)
ROWS["s0.25_young_hazards"] = (0.25, False, True)


def factory(r: yh.Reallocation, with_jsa: bool, young_hazards: bool, dyn_setting: dict):
    """An engine builder for ``run_path.summarise_year``."""
    def build(people, cohorts, rank, K, dynamics, masks, q):
        nh = rp.dynamics({**dyn_setting, "age_bands": "by-age"}) if young_hazards else dynamics
        nh = nh if with_jsa else yh.NoJSA(nh)
        return yh.TwoChannelEngine(people, r.layoff, r.nonhire, rank, K, dynamics, nh, masks=masks, q=q)
    return build


def score(d: Path, kappa: float, rho: float, row: tuple, ages: tuple = yh.YOUNG_AGES) -> dict:
    share, with_jsa, young_hazards = row
    plan = json.loads((d / "plan.json").read_text())
    z = dict(np.load(d / "engine.npz"))
    a = plan["args"]
    t, K = int(a["t"]), int(a["K"])
    w, el = z["weight"], z["eligible"].astype(bool)
    young = yh.is_young(z["age"], ages) & el
    r = yh.reallocate(z["cohorts"], w, el, young, share)
    yh.check(r, z["cohorts"], w)  # I1
    kw = lr.settings(kappa, rho, lr.ROWS["main"])
    people = de.People(z["hh_index"], w, el, z["age"], int(z["hh_index"].max()) + 1)
    build = factory(r, with_jsa, young_hazards, kw["dyn"])
    eng = build(people, z["cohorts"], z["rank"], K, rp.dynamics(kw["dyn"]), rp.MASKS[a["masks"]](K), None)
    acc = eng.account(t, dp.PATHS[a["path"]](), closure="c", params=kw["params"], rho=rho,
                      earnings=z["earnings"], employer_ni=z["employer_ni"], employer_pension=z["employer_pension"],
                      complementarity=z["complementarity"], baseline_dividends=float((w * z["dividends"]).sum()))
    ran = plan["account"]["survivor_uplift_rate"]
    rho_hold = yh.rho_holding_survivor_pay(ran, acc["uplift_base"], acc["cumulative_pay_displaced"], kappa)
    res = rp.summarise_year(d, **{**kw, "rho": rho_hold}, engine=build)
    realised = float((w * r.nonhire[: t + 1].sum(axis=0)).sum() / (w * eng.displaced_by(t)).sum())
    if share and share < 1 and abs(realised - share) > 1e-9:
        raise RuntimeError(f"realised share {realised} differs from {share}")
    p_t = eng.displaced_by(t)
    res.update(share=share, with_jsa=with_jsa, young_hazards=young_hazards, rho_holding_survivor_pay=rho_hold,
               realised_share=realised, young_share_of_displaced=float((w * p_t)[young].sum() / (w * p_t)[el].sum()),
               g2_pass=res["coverage"]["gap_share"] < 0.01)
    return res


def table(res: dict) -> str:
    lines = ["| Year | AI costs | Row | Net cost, £bn | Change from s = 0 | BHC, pt | AHC, pt | Unemployed, 000s "
             "| ρ | Coverage gap |", "|---|---|---|---|---|---|---|---|---|---|"]
    for y in map(str, YEARS):
        for end, label in (("k0.3", "70% of wages saved"), ("k1", "nothing")):
            base = res.get(f"{end}_s0", {}).get(y)
            for name in ROWS:
                r = res.get(f"{end}_{name}", {}).get(y)
                if not (r and base):
                    continue
                c, c0 = r[f"cost_bn_{lr.BASE}_prices"], base[f"cost_bn_{lr.BASE}_prices"]
                flag = "" if r["g2_pass"] else " (fails G2)"
                lines.append(f"| {y}-{(int(y) + 1) % 100} | {label} | {name}{flag} | {c:.2f} | {c - c0:+.2f} "
                             f"| {r['pov_bhc_pp']:+.3f} | {r['pov_ahc_pp']:+.3f} | {r['stocks']['unemployed'] / 1e3:.0f} "
                             f"| {r['rho_holding_survivor_pay']:.3f} | {r['coverage']['gap_share']:.2%} |")
    return "\n".join(lines) + "\n"


def main() -> None:  # pragma: no cover - needs the saved arrays
    saved = json.loads((lr.OUT / "results.json").read_text())
    res: dict = {}
    for end, (kappa, rho) in lr.ENDS.items():
        for name, row in ROWS.items():
            for y in YEARS:
                r = score(lr.arrays(kappa, rho) / str(y), kappa, rho, row)
                if name == "s0":  # I2: s = 0 reproduces the main case
                    m = saved[f"{end}_main"][str(y)]
                    for k in ("cost_bn", "pov_bhc_pp", "pov_ahc_pp"):
                        if abs(r[k] - m[k]) > 1e-9:
                            raise RuntimeError(f"I2 fails: {end} {y} {k} {r[k]} against {m[k]}")
                res.setdefault(f"{end}_{name}", {})[str(y)] = r
                print(end, name, y, round(r[f"cost_bn_{lr.BASE}_prices"], 3), round(r["pov_bhc_pp"], 3),
                      round(r["rho_holding_survivor_pay"], 4), round(r["coverage"]["gap_share"], 4), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=2, default=float) + "\n")
    (OUT / "table.md").write_text(
        "# Item I: youth hiring margin\n\nWritten by `analysis/dynamics/youth_score.py` from the saved long-run arrays "
        "(no new simulations). 2027-28 prices; a minus sign is a gain to the government. Survivor pay is held at the "
        "main case's rate, so ρ floats. s = 1 is a stress row. Poverty levels are not validated.\n\n" + table(res))


if __name__ == "__main__":
    main()
