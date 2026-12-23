"""Offline tests of the path-year diagnostics on a fake saved year."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "analysis" / "dynamics"), str(Path(__file__).parent)]
import run_path as rp  # noqa: E402
import test_dyn_wiring as tw  # noqa: E402
import year_diagnostics as yd  # noqa: E402

DYN = yd.C_DYN


@pytest.fixture
def year(tmp_path):
    tw._fake_year(tmp_path)
    return tmp_path


@pytest.mark.parametrize("closure", ("round4", "a"))
def test_matches_summary_and_components_add_up(year, closure):
    d = yd.year_diagnostics(year, boot=20, closure=closure, dyn=DYN)
    r = rp.summarise_year(year, closure=closure, dyn=DYN)
    for k, v in d["summary"].items():
        assert v == r[k]
    c = d["cost_components_bn"]
    parts = c["displacement"] + c["survivor_uplift"] + c["dividends"] + c["corporation_tax"]
    assert parts == pytest.approx(c["net_cost"], abs=1e-9)
    assert all(np.isfinite(d["bootstrap_se"][k]) for k in ("cost_bn", "pov_bhc_pp", "pov_ahc_pp"))


def test_rate_without_a_household_is_the_rescored_rate(year):
    """Leaving the household out of the weights gives the same rate."""
    d = yd.year_diagnostics(year, boot=2, closure="round4", dyn=DYN)
    row = d["largest_households"]["bhc"][0]
    z = dict(np.load(year / "baseline_flag.npz"))
    z["hh_w"][row["household"]] = 0.0
    np.savez(year / "baseline_flag.npz", **z)
    assert rp.summarise_year(year, closure="round4", dyn=DYN)["pov_bhc_pp"] == pytest.approx(
        row["rate_without_pp"], abs=1e-9)


def test_public_record_has_no_household_numbers_or_weights(year):
    text = json.dumps(yd.public(yd.year_diagnostics(year, boot=2, closure="round4", dyn=DYN)))
    assert "people_weight" not in text and "largest_households" not in text and "contribution_pp" not in text and '"household"' not in text
