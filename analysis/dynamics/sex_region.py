"""Who is displaced to date, by sex and region (literature review item 12).

Needs one baseline load of the survey data, to read sex and region, which the
saved arrays do not hold; the person order is checked against ``engine.npz``.
For the main case (linear path, risk ranks) and item I at s = 0.25, in
2027-28 to 2029-30: the share of the displaced to date in each group, beside
the group's share of private employees. Public-repo rule: implied counts are
rounded to 10,000 and any group under 100,000 is merged before anything is
written (regions are grouped for this reason). Aggregates only.

    python analysis/dynamics/sex_region.py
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

from uk_ai_study.dynamics import youth as yh  # noqa: E402

OUT = rp.SUMMARY_ROOT / "robustness" / "sex_region.json"
YEARS = (2027, 2028, 2029)
REGION_GROUPS = {  # two groups: with four, London and the nations each fall under 100,000 displaced
    "London, South and East of England": ("LONDON", "SOUTH_EAST", "SOUTH_WEST", "EAST_OF_ENGLAND"),
    "Rest of the UK": ("NORTH_EAST", "NORTH_WEST", "YORKSHIRE", "EAST_MIDLANDS", "WEST_MIDLANDS",
                       "SCOTLAND", "WALES", "NORTHERN_IRELAND"),
}
MIN_CELL, ROUND = 100_000, 10_000


def shares(p: np.ndarray, labels: np.ndarray, groups: dict) -> dict:
    """Weighted count and share of ``p`` (expected people) in each group; labels must all be grouped."""
    known = np.concatenate([np.isin(labels, g) for g in groups.values()]).reshape(len(groups), -1)
    if not known.any(axis=0)[p > 0].all():
        raise ValueError("a label outside the groups")
    tot = p.sum()
    return {k: {"count": float(p[np.isin(labels, g)].sum()), "share": float(p[np.isin(labels, g)].sum() / tot)}
            for k, g in groups.items()}


def public(cells: dict) -> dict | str:
    """Round counts to 10,000. If any cell is under 100,000 the whole split is
    withheld (the other shares would reveal it): returns ``"withheld"``."""
    if any(v["count"] < MIN_CELL for v in cells.values()):
        return "withheld"
    return {k: {"count_rounded": int(round(v["count"] / ROUND) * ROUND), "share": round(v["share"], 3)}
            for k, v in cells.items()}


def main() -> None:  # pragma: no cover - needs Microcosm and the saved arrays
    from uk_ai_study.data import microsimulation

    sim = microsimulation()
    period = 2027
    sex = np.asarray(sim.calculate("gender", period=period, map_to="person").values).astype(str)
    region = np.asarray(sim.calculate("region", period=period, map_to="person").values).astype(str)
    sex_groups = {"Women": ("FEMALE",), "Men": ("MALE",)}
    res: dict = {}
    for y in map(str, YEARS):
        z = dict(np.load(lr.arrays(*lr.ENDS["k0.3"]) / y / "engine.npz"))
        if len(sex) != len(z["weight"]) or not np.allclose(
                np.asarray(sim.calculate("age", period=period, map_to="person").values, float), z["age"]):
            raise RuntimeError("the survey load does not match the saved person order")
        t = int(json.loads((lr.arrays(*lr.ENDS["k0.3"]) / y / "plan.json").read_text())["args"]["t"])
        w, el = z["weight"], z["eligible"].astype(bool)
        base = w * el
        cases = {"main": z["cohorts"],
                 "item_i_s0.25": yh.reallocate(z["cohorts"], w, el, yh.is_young(z["age"]) & el, 0.25).total}
        row = {"private_employees": {"sex": public(shares(base, sex, sex_groups)),
                                     "region": public(shares(base, region, REGION_GROUPS))}}
        for name, coh in cases.items():
            p = coh[: t + 1].sum(axis=0) * base
            row[name] = {"sex": public(shares(p, sex, sex_groups)), "region": public(shares(p, region, REGION_GROUPS))}
        res[y] = row
        print(y, json.dumps(row["main"]), flush=True)
    OUT.write_text(json.dumps(res, indent=2) + "\n")


if __name__ == "__main__":
    main()
