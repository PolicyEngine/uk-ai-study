"""One setting for every AI-exposure index (dynamics item A, issue #30).

``exposure(groups, measure, normalisation)`` returns a per-person score from
SOC2020 major-group codes 1-9 under any packaged or extra index:

- packaged (``uk_ai_study/data``, PolicyEngine/populace#325): ``c_aioe``
  (default), ``felten_aioe``, ``eloundou_beta``, ``dsit_aioe``, ``dsit_llm``;
- extra (``uk_ai_study/dynamics/data``, built by
  ``analysis/dynamics/build_index_crosswalks.py``): ``ilo_genai_2025``, the ILO
  refined GenAI exposure index (Gmyrek et al. 2025, ILO Working Paper 140),
  plus two labelled sensitivity variants of its crosswalk.

Normalisations (always computed over all nine groups, never over the subset
passed in, so a group's value does not depend on the call):

- ``"min_shift"`` (default): x - min over the nine groups. The least-exposed
  group scores 0. Identical to the person-level shift in
  ``uk_ai_study.shocks._employee_groups`` whenever every group has employees.
- ``"rank"``: (rank - 1) / 8 with average ranks for ties; bottom group 0, top
  group 1. Unweighted (the eq 3.4 quota already multiplies by employment).
  A robustness normalisation: it turns near-ties into full steps.
- ``"raw"``: the index as published (after crosswalk and aggregation).

Unknown or missing codes return NaN; as in ``uk_ai_study.exposure``, the
caller imputes them (the pipeline gives employees without a SOC code the
employment-weighted mean of the matched employed, computed on the values
returned here).
"""

from __future__ import annotations

from importlib import resources

import numpy as np
import pandas as pd

VALID_MAJOR_GROUPS = tuple(range(1, 10))
PACKAGED_MEASURES = ("c_aioe", "felten_aioe", "eloundou_beta", "dsit_aioe", "dsit_llm")
EXTRA_MEASURES = ("ilo_genai_2025",)
#: Crosswalk sensitivities of the ILO index (not separate indices).
SENSITIVITY_MEASURES = ("ilo_genai_2025_entry_weighted", "ilo_genai_2025_task_mean")
MEASURES = PACKAGED_MEASURES + EXTRA_MEASURES
NORMALISATIONS = ("min_shift", "rank", "raw")


def _csv(package: str, name: str) -> pd.DataFrame:
    return pd.read_csv(str(resources.files(package) / "data" / name))


def major_group_table() -> pd.DataFrame:
    """Raw major-group values of every index, indexed by group 1-9."""
    packaged = _csv("uk_ai_study", "uk_soc2020_major_group_ai_exposure.csv")
    extra = _csv("uk_ai_study.dynamics", "exposure_extra_major_group.csv")
    table = packaged.set_index("soc2020_major_group")[list(PACKAGED_MEASURES)].join(
        extra.set_index("soc2020_major_group")[list(EXTRA_MEASURES + SENSITIVITY_MEASURES)]
    )
    if list(table.index) != list(VALID_MAJOR_GROUPS) or table.isna().any().any():
        raise ValueError("major-group exposure table must cover groups 1-9 with no gaps")
    return table


def unit_group_table() -> pd.DataFrame:
    """Raw unit-group (4-digit SOC2020) values of every index, 412 rows."""
    packaged = pd.read_csv(
        str(resources.files("uk_ai_study") / "data" / "uk_soc2020_ai_exposure.csv"),
        dtype={"soc2020_code": str},
    )
    extra = pd.read_csv(
        str(resources.files("uk_ai_study.dynamics") / "data" / "exposure_extra_unit_group.csv"),
        dtype={"soc2020_code": str},
    )
    cols = ["soc2020_code", *EXTRA_MEASURES, *SENSITIVITY_MEASURES, "ashe_2025_jobs"]
    out = packaged[["soc2020_code", "soc_title", *PACKAGED_MEASURES]].merge(
        extra[cols], on="soc2020_code", how="left", validate="one_to_one"
    )
    return out.set_index("soc2020_code")


def normalise(values: pd.Series, normalisation: str = "min_shift") -> pd.Series:
    """Normalise a nine-group series (see module docstring)."""
    if normalisation == "raw":
        return values.astype(float)
    if normalisation == "min_shift":
        return values - values.min()
    if normalisation == "rank":
        n = values.notna().sum()
        if n < 2:
            raise ValueError("rank normalisation needs at least two groups")
        return (values.rank(method="average") - 1.0) / (n - 1.0)
    raise ValueError(f"unknown normalisation {normalisation!r}; choose from {NORMALISATIONS}")


def group_values(measure: str = "c_aioe", normalisation: str = "min_shift") -> pd.Series:
    """Normalised value of one index for each major group 1-9."""
    table = major_group_table()
    if measure not in MEASURES + SENSITIVITY_MEASURES:
        raise ValueError(f"unknown measure {measure!r}; choose from {MEASURES + SENSITIVITY_MEASURES}")
    return normalise(table[measure], normalisation)


def exposure(
    groups: np.ndarray | pd.Series,
    measure: str = "c_aioe",
    normalisation: str = "min_shift",
) -> np.ndarray:
    """Per-person exposure from SOC2020 major-group codes 1-9.

    Unknown/missing codes (including any other value) return NaN.
    """
    values = group_values(measure, normalisation)
    codes = pd.to_numeric(pd.Series(np.asarray(groups)), errors="coerce")
    codes = codes.where(codes.isin(VALID_MAJOR_GROUPS))
    return codes.map(values).to_numpy(dtype=float)


def spearman(a: pd.Series, b: pd.Series) -> tuple[float, int]:
    """Spearman rank correlation over pairwise-complete rows, and that n.

    Pearson on average ranks (no scipy in the project environment).
    """
    both = pd.concat([a, b], axis=1).dropna()
    ranks = both.rank(method="average")
    return float(ranks.iloc[:, 0].corr(ranks.iloc[:, 1])), len(both)
