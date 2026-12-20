"""Offline tests for analysis/dynamics/spells_round4_rerun.py."""

import importlib.util
from pathlib import Path

import pytest

from statesim import engine

_PATH = Path(__file__).resolve().parents[2] / "analysis" / "dynamics" / "spells_round4_rerun.py"
_spec = importlib.util.spec_from_file_location("spells_round4_rerun", _PATH)
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)


def test_no_inactivity_reproduces_round4_spell_weights():
    w = rr.run_point_weights(0.0)
    for k, v in engine.SPELL_WEIGHTS.items():
        assert w[k] == pytest.approx(v, abs=1e-3)
    assert engine.lost_pay_share(w) == pytest.approx(engine.lost_pay_share(), abs=1e-3)


@pytest.mark.parametrize("share", [0.0, None, 0.412])
def test_weights_sum_to_one(share):
    assert sum(rr.run_point_weights(share).values()) == pytest.approx(1.0, abs=1e-9)


def test_inactivity_moves_mass_to_full_year():
    w0, wd, wr = (rr.run_point_weights(s) for s in (0.0, None, 0.412))
    assert w0[12] < wd[12] < wr[12]
    assert engine.lost_pay_share(w0) < engine.lost_pay_share(wd) < engine.lost_pay_share(wr)


def test_zero_jsa_mix_pays_no_jsa_months():
    assert rr.zero_jsa_mix(6, 999.0, 10.0, 20.0) == pytest.approx(0.5 * 10 + 0.5 * 20)
    assert rr.zero_jsa_mix(0, 999.0, 10.0, 20.0) == pytest.approx(20.0)
    assert rr.zero_jsa_mix(12, 999.0, 10.0, 20.0) == pytest.approx(10.0)
