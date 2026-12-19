"""Baseline validation table: JSON schema, benchmark CSV and the row builder.

No simulation is run: the committed results/appendix/baseline_validation.json
(written by analysis/baseline_validation.py) is checked against the script's
REQUIRED_KEYS, and the emitter's row builder is exercised on a small model
dict.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))

import baseline_validation as bv  # noqa: E402
import emit_tex_values as etv  # noqa: E402

JSON_PATH = ROOT / "results" / "appendix" / "baseline_validation.json"


def _model() -> dict:
    return {key: 1.0 for key, *_ in etv.BV_LINES}


def test_json_has_every_required_key_and_build_stamp():
    d = json.loads(JSON_PATH.read_text())
    assert set(bv.REQUIRED_KEYS) <= set(d)
    assert {key for key, *_ in etv.BV_LINES} <= set(d)
    assert d["period"] == bv.PERIOD
    assert d["_metadata"]["certified_data_build_id"] == etv.certified_data_build_id()
    for k in ("absolute_poverty_bhc_rate", "relative_poverty_bhc_rate", "gini_bhc"):
        assert 0 < d[k] < 1
    assert d["employees_with_soc_m"] <= d["employees_m"] <= d["population_m"]
    assert d["ni_total_bn"] == pytest.approx(
        d["ni_employee_bn"] + d["ni_employer_bn"] + d["ni_self_employed_bn"])
    # cash benefits drop the in-kind and non-welfare items of household_benefits
    comps = d["benefit_components_bn"]
    assert sum(comps.values()) == pytest.approx(d["household_benefits_bn"], rel=1e-6)
    assert d["cash_benefits_bn"] == pytest.approx(
        sum(v for k, v in comps.items() if k not in bv.NOT_WELFARE))


def test_benchmark_csv_columns_sources_and_lines():
    d = etv.bv_benchmarks()
    assert d["value"].notna().all() and (d["value"] > 0).all()
    assert d["source"].str.len().gt(0).all()
    with_bench = {key for key, *_, has in etv.BV_LINES if has}
    assert set(d["line"]) == with_bench


def test_row_builder_one_row_per_benchmark_model_value_once():
    bench = pd.DataFrame({
        "line": ["population_m", "population_m"], "value": [70.0, 69.0],
        "unit": ["m", "m"], "year": ["mid-2027", "mid-2025"], "source": ["a", "b"],
        "url": ["x/tablea11principalprojectionuksummary", "y/annualmidyearpopulationestimates"],
        "note": ["", ""],
    })
    keys = {"population_m"}
    lines = etv.BV_LINES
    try:
        etv.BV_LINES = [ln for ln in lines if ln[0] in keys]
        rows = etv.baseline_validation_rows(_model(), bench).split("\n")
    finally:
        etv.BV_LINES = lines
    assert rows[0].startswith("Population (million) & $1.00$ & $70.00$ & \\citet{ons2026npp}, projection, mid-2027")
    assert rows[1].startswith(" &  & $69.00$ & \\citet{ons2026pop}")
    assert all(r.endswith(r"\\") for r in rows)


def test_row_builder_rejects_missing_or_stray_benchmarks():
    with pytest.raises(etv.Pending):  # a benchmarked line with no benchmark
        b = etv.bv_benchmarks()
        etv.baseline_validation_rows(_model(), b[b["line"] != "gini_bhc"])
    stray = pd.concat([etv.bv_benchmarks(), etv.bv_benchmarks().iloc[:1].assign(line="nope")])
    with pytest.raises(etv.Pending):
        etv.baseline_validation_rows(_model(), stray)


def test_year_label_dashes():
    assert etv.bv_year("2027-28 (forecast)") == "2027--28 (f)"
    assert etv.bv_year("Jan-Mar 2026") == "Jan--Mar 2026"
    assert etv.bv_year("mid-2027") == "mid-2027"


def test_thousands_separator_is_math_safe():
    bench = etv.bv_benchmarks()
    rows = etv.baseline_validation_rows({**_model(), "employment_income_bn": 1294.99}, bench)
    assert "$1{,}295.0$" in rows and "$1{,}234.8$" in rows
