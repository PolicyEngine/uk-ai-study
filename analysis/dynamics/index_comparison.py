"""Compare every exposure index (dynamics item A, issue #30).

Offline: reads only the packaged CSVs through ``uk_ai_study.dynamics.indices``.
Prints, and writes to ``--out`` (default ``dynamics_results/indices``):

- spearman_unit_group.csv   pairwise Spearman over 4-digit SOC2020 unit
                            groups (pairwise-complete n in spearman_unit_group_n.csv)
- spearman_major_group.csv  pairwise Spearman over the nine major groups
- major_group_values.csv    raw, min-shift and rank values per group and index
- major_group_order.csv     group order (most to least exposed) per index
- top_bottom_unit_groups.csv  ten most and least exposed unit groups per index
- quota_shares.csv          illustrative eq 3.4 quota shares by group (ASHE 2025
                            jobs x normalised exposure; the model uses Microcosm
                            employee weights instead)
- checks.json               benchmark checks (ILO: group 4 first, ...)

Run: python analysis/dynamics/index_comparison.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from uk_ai_study.dynamics.indices import (  # noqa: E402
    MEASURES,
    NORMALISATIONS,
    SENSITIVITY_MEASURES,
    major_group_table,
    normalise,
    spearman,
    unit_group_table,
)

ALL = MEASURES + SENSITIVITY_MEASURES


def spearman_matrix(table: pd.DataFrame, columns) -> tuple[pd.DataFrame, pd.DataFrame]:
    rho = pd.DataFrame(index=columns, columns=columns, dtype=float)
    n = pd.DataFrame(index=columns, columns=columns, dtype=int)
    for a in columns:
        for b in columns:
            rho.loc[a, b], n.loc[a, b] = spearman(table[a], table[b])
    return rho, n


def top_bottom(unit: pd.DataFrame, k: int = 10) -> pd.DataFrame:
    rows = []
    for m in ALL:
        s = unit[m].dropna()
        for end, sel in (("top", s.nlargest(k)), ("bottom", s.nsmallest(k))):
            for pos, (code, value) in enumerate(sel.items(), 1):
                rows.append(
                    {"measure": m, "end": end, "position": pos, "soc2020_code": code,
                     "soc_title": unit.loc[code, "soc_title"], "value": value}
                )
    return pd.DataFrame(rows)


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--out", type=Path,
        default=Path(__file__).resolve().parents[2] / "dynamics_results" / "indices",
    )
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    unit = unit_group_table()
    major = major_group_table()

    rho_u, n_u = spearman_matrix(unit, ALL)
    rho_m, _ = spearman_matrix(major, ALL)
    values = pd.concat(
        {norm: major[list(ALL)].apply(normalise, normalisation=norm) for norm in NORMALISATIONS},
        axis=1,
    )
    order = pd.DataFrame({m: list(major[m].sort_values(ascending=False).index) for m in ALL})
    order.index = [f"rank_{i}" for i in range(1, 10)]
    tb = top_bottom(unit)
    jobs = pd.read_csv(
        Path(__file__).resolve().parents[2] / "uk_ai_study" / "data"
        / "uk_soc2020_major_group_ai_exposure.csv"
    ).set_index("soc2020_major_group")["employment_jobs_thousands"]
    shares = {}
    for norm in ("min_shift", "rank"):
        for m in ALL:
            raw_q = jobs * normalise(major[m], norm)
            shares[(norm, m)] = raw_q / raw_q.sum()
    shares = pd.DataFrame(shares)

    checks = {
        "ilo_group_4_first": int(major["ilo_genai_2025"].idxmax()) == 4,
        "ilo_order": [int(g) for g in order["ilo_genai_2025"]],
        "first_group_by_index": {m: int(major[m].idxmax()) for m in ALL},
        "zero_group_min_shift": {m: int(major[m].idxmin()) for m in ALL},
        "ilo_unit_groups_scored": int(unit["ilo_genai_2025"].notna().sum()),
        "unit_groups": len(unit),
    }

    rho_u.round(3).to_csv(args.out / "spearman_unit_group.csv")
    n_u.astype(int).to_csv(args.out / "spearman_unit_group_n.csv")
    rho_m.round(3).to_csv(args.out / "spearman_major_group.csv")
    values.round(4).to_csv(args.out / "major_group_values.csv")
    order.to_csv(args.out / "major_group_order.csv")
    tb.to_csv(args.out / "top_bottom_unit_groups.csv", index=False)
    shares.round(4).to_csv(args.out / "quota_shares.csv")
    (args.out / "checks.json").write_text(json.dumps(checks, indent=2) + "\n")

    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print("Spearman, unit groups (pairwise n: 412, or 408 with ILO):\n", rho_u.round(2))
        print("\nSpearman, major groups (n = 9):\n", rho_m.round(2))
        print("\nGroup order, most to least exposed:\n", order.T)
        print("\nIllustrative quota shares (ASHE jobs x min-shift):\n",
              shares["min_shift"].round(3))
        print("\nChecks:", json.dumps(checks, indent=1))
    return checks


if __name__ == "__main__":
    main()
