"""Distributional outputs for a saved path year, from saved arrays only (no simulation).

Asked for in the literature review of 12 December 2026
(docs/dynamics/literature/review_2026-12-12.md, items 2 and 3):

* ``poverty_by_group_pp``: change in absolute (fixed-line) BHC and AHC poverty
  for children (under 16), working-age adults in households with and without
  children, and pensioners (66 or over: the state pension age in 2027-28; it
  starts rising to 67 in 2026-28, so the split is approximate);
* ``relative_poverty_pp``: BHC and AHC poverty on a floating line: the saved
  baseline line scaled by the ratio of the shocked to the baseline median of
  the mixture of all scored states (the mixture the Gini uses);
* ``income_change_by_decile_pct``: change in mean equivalised household net
  income (BHC) by baseline decile of people;
* ``net_income_change_bn`` and ``net_income_change_per_displaced_gbp``: the
  net fall in household net income over all households (displaced losses less
  survivor and dividend gains), in total and per expected person displaced to
  date. It is not the loss borne by displaced households. Households with no
  baseline income are counted as unchanged. In the year's prices unless
  ``real_terms_factor`` is given.

Outcomes are captured around ``statesim.results.summarise`` as in
``year_diagnostics.py``, so scoring is exactly the published one. Only
aggregates are returned.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics")]

import run_path as rp  # noqa: E402
from statesim import results as sr  # noqa: E402

CHILD_MAX, PENSION_AGE = 16, 66
GROUPS = ("children", "working_age_with_children", "working_age_no_children", "pensioners")


def weighted_median(x: np.ndarray, w: np.ndarray) -> float:
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return float(x[o][np.searchsorted(c, c[-1] / 2)])


def person_groups(age: np.ndarray, hh_index: np.ndarray, n_hh: int) -> dict:
    """Boolean person masks for ``GROUPS``."""
    child = age < CHILD_MAX
    pens = age >= PENSION_AGE
    hh_child = np.bincount(hh_index, weights=child.astype(float), minlength=n_hh) > 0
    wa = ~child & ~pens
    return {"children": child, "working_age_with_children": wa & hh_child[hh_index],
            "working_age_no_children": wa & ~hh_child[hh_index], "pensioners": pens}


def distribution(out: Path, real_terms_factor: float = 1.0, **kw) -> dict:
    """``kw`` goes to ``run_path.summarise_year``."""
    got: dict = {"parts": []}
    original = sr.summarise

    def capture(st, gen, mult=None):
        n = st.n_hh
        got.update(eq=np.zeros(n), bhc=np.zeros(n), ahc=np.zeros(n), base=st.base)

        def tee():
            for w, o in gen:
                got["eq"] += w * o["eq"]
                got["bhc"] += w * (o["eq"] < o["thr"])
                got["ahc"] += w * (o["eqa"] < o["thra"])
                got["parts"].append((w, o["eq"], o["eqa"]))
                yield w, o
        return original(st, tee(), mult)

    with mock.patch.object(sr, "summarise", capture):
        res = rp.summarise_year(out, **kw)
    b = got["base"]
    hw, hn = b["hh_w"], b["hh_n"]
    pw = hw * hn
    for k, s in (("bhc", ""), ("ahc", "_ahc")):  # the capture must reproduce the summary
        base_poor = b[f"equiv_hbai_household_net_income{s}"] < b[f"poverty_threshold_{k}"]
        if abs(100 * (pw * (got[k] - base_poor)).sum() / pw.sum() - res[f"pov_{k}_pp"]) > 1e-9:
            raise RuntimeError(f"captured {k} poverty does not match the summary")

    z = np.load(out / "engine.npz")
    hh, age, w_p = z["hh_index"], z["age"], z["weight"]
    groups = person_groups(age, hh, len(hw))
    by_group = {}
    for g, m in groups.items():
        row = {}
        for k, s in (("bhc", ""), ("ahc", "_ahc")):
            base_poor = (b[f"equiv_hbai_household_net_income{s}"] < b[f"poverty_threshold_{k}"]).astype(float)
            row[k] = float(100 * (w_p[m] * (got[k] - base_poor)[hh[m]]).sum() / w_p[m].sum())
        by_group[g] = row

    rel = {}
    for k, s, i in (("bhc", "", 1), ("ahc", "_ahc", 2)):
        base_eq = b[f"equiv_hbai_household_net_income{s}"]
        m0 = weighted_median(base_eq, pw)
        vals = np.concatenate([p[i] for p in got["parts"]])
        wts = np.concatenate([p[0] * pw for p in got["parts"]])
        m1 = weighted_median(vals, wts)
        line0 = b[f"poverty_threshold_{k}"]
        line1 = line0 * m1 / m0
        poor1 = sum(p[0] * (p[i] < line1) for p in got["parts"])
        # baseline on the baseline-median line (the HBAI 60% line is the saved threshold)
        rel[k] = {"pp": float(100 * (pw * (poor1 - (base_eq < line0))).sum() / pw.sum()),
                  "median_change_pct": float(100 * (m1 / m0 - 1))}

    base_eq = b["equiv_hbai_household_net_income"]
    o = np.argsort(base_eq)
    cum = np.cumsum(pw[o]) / pw.sum()
    dec = np.empty(len(base_eq), int)
    dec[o] = np.minimum((cum * 10).astype(int), 9)
    deciles = [float(100 * ((pw * got["eq"])[dec == d].sum() / (pw * base_eq)[dec == d].sum() - 1))
               for d in range(10)]

    hh_income0 = b["hbai_household_net_income"]
    ratio = np.divide(got["eq"], base_eq, out=np.ones_like(base_eq), where=base_eq != 0)
    hh_income1 = hh_income0 * ratio  # equivalisation is per household, so the ratio carries over
    loss_bn = float((hw * (hh_income0 - hh_income1)).sum() / 1e9) * real_terms_factor
    plan = json.loads((out / "plan.json").read_text())
    t = int(plan["args"]["t"])
    displaced = float((w_p * z["cohorts"][: t + 1].sum(axis=0))[z["eligible"].astype(bool)].sum())
    return {"year": res["year"], "poverty_by_group_pp": by_group, "relative_poverty_pp": rel,
            "income_change_by_decile_pct": deciles, "net_income_change_bn": loss_bn,
            "net_income_change_per_displaced_gbp": loss_bn * 1e9 / displaced if displaced else 0.0,
            "real_terms_factor": real_terms_factor,
            "displaced_to_date": displaced}
