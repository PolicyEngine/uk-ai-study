"""Offline tests for analysis/dynamics/index_runs.py (no Microcosm)."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from uk_ai_study.dynamics.indices import PACKAGED_MEASURES
from uk_ai_study.exposure import exposure_for_major_group

_PATH = Path(__file__).resolve().parents[2] / "analysis" / "dynamics" / "index_runs.py"
_spec = importlib.util.spec_from_file_location("index_runs", _PATH)
runs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runs)


def _people():
    groups = np.array([1, 2, 4, 4, 9, np.nan, 3, np.nan])
    employed = np.array([True, True, True, False, True, True, True, False])
    weights = np.array([1.0, 2.0, 1.5, 1.0, 3.0, 2.0, 1.0, 1.0])
    return groups, employed, weights


@pytest.mark.parametrize("measure", PACKAGED_MEASURES)
def test_min_shift_matches_canonical_person_table(measure):
    """Same raw values and fill rule as uk_ai_study.runner.build_person_table."""
    groups, employed, weights = _people()
    got = runs.person_exposure(groups, employed, weights, measure, "min_shift")
    raw = exposure_for_major_group(pd.Series(groups), measure)
    ok = np.isfinite(raw) & employed
    mean = np.average(raw[ok], weights=weights[ok])
    np.testing.assert_allclose(got, np.where(np.isfinite(raw), raw, mean))


@pytest.mark.parametrize("measure", runs.DEFAULT_MEASURES)
def test_every_default_measure_is_finite_with_fill(measure):
    groups, employed, weights = _people()
    for norm in ("min_shift", "rank"):
        assert np.isfinite(runs.person_exposure(groups, employed, weights, measure, norm)).all()


@pytest.mark.parametrize("measure", runs.DEFAULT_MEASURES)
def test_rank_values_have_minimum_zero_so_shift_is_noop(measure):
    v = runs.person_exposure(np.arange(1, 10), np.ones(9, bool), np.ones(9), measure, "rank")
    assert v.min() == pytest.approx(0.0)
    assert v.max() == pytest.approx(1.0)


def _cells(shift=1.0):
    rng = np.random.default_rng(0)
    rows = []
    for measure, d in (("c_aioe", 0.0), ("ilo_genai_2025", shift), ("dsit_llm", 0.0)):
        for s in range(20):
            row = {"measure": measure, "normalisation": "min_shift", "seed": s, "data_build": "b1"}
            for m in runs.METRICS:
                row[m] = 5.0 + rng.normal(0, 0.5) + (d if m == "exchequer_cost_bn" else 0.0)
            row["transition_share_decile10_pct"] = row["transition_share_decile1_pct"] + 3
            rows.append(row)
    return pd.DataFrame(rows)


def test_summary_per_seed_differences():
    out = runs.summarise(_cells())
    ilo = out["indices"]["ilo_genai_2025|min_shift"]
    d = ilo["diff_vs_reference"]["exchequer_cost_bn"]
    assert d["draws"] == 20
    assert d["mean_diff"] == pytest.approx(1.0, abs=0.4)
    assert d["t"] == pytest.approx(d["mean_diff"] / d["se"])
    assert "cost_correlation_with_reference" in ilo
    assert "diff_vs_reference" not in out["indices"]["c_aioe|min_shift"]
    assert ilo["conclusions"]["decile10_above_decile1_every_draw"]
    assert out["warnings"] == []


def test_summary_mc_se_is_sd_over_root_n():
    e = runs.summarise(_cells())["indices"]["c_aioe|min_shift"]["exchequer_cost_bn"]
    assert e["se"] == pytest.approx(e["sd"] / np.sqrt(20))


def test_summary_flags_mixed_builds_and_unequal_draws():
    cells = _cells()
    cells.loc[0, "data_build"] = "b2"
    cells = cells[~((cells["measure"] == "dsit_llm") & (cells["seed"] > 9))]
    w = runs.summarise(cells)["warnings"]
    assert any("data build" in x for x in w)
    assert any("unequal draw counts" in x for x in w)


def test_reproduction_check(tmp_path):
    frozen = tmp_path / "f.json"
    frozen.write_text(json.dumps({"results": {"c_aioe": {"exchequer_cost_bn": 7.329972224}}}))
    runs.check_reproduction(7.329972224, frozen)
    with pytest.raises(SystemExit):
        runs.check_reproduction(7.33, frozen)


def test_atomic_write_roundtrip(tmp_path):
    p = tmp_path / "cells.csv"
    runs._write_atomic(_cells(), p)
    assert len(pd.read_csv(p)) == 60
    assert not p.with_suffix(".csv.tmp").exists()
