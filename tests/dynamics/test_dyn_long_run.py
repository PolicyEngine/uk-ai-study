"""Crash-safe saving and the fixed long-run rows (no Microcosm)."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import long_run_score as lr  # noqa: E402
import run_path as rp  # noqa: E402

from uk_ai_study.dynamics import spells  # noqa: E402


def test_saved_runs_survive_and_damaged_ones_are_removed(tmp_path):
    f = tmp_path / "s00_flag_re.npz"
    assert not rp.saved_ok(f)
    rp.save_npz(f, x=np.arange(50_000.0))
    assert rp.saved_ok(f) and not list(tmp_path.glob("*.part"))
    f.write_bytes(f.read_bytes()[:2000])  # what a power cut used to leave
    assert not rp.saved_ok(f) and not f.exists()
    rp.save_npz(f, x=np.array([1.0, np.nan]))
    assert not rp.saved_ok(f) and not f.exists()


def test_j_is_solved_at_each_inactive_share():
    rate = spells.lfs_reemployment_rate("latest")
    for row in ("main", "inactive_0", "inactive_x02"):
        j, inactive, *_ = lr.ROWS[row]
        want = spells.immediate_share_from_reemployment_rate(rate, inactive_share=rp.inactive_value(inactive))
        assert j == pytest.approx(want, abs=6e-4)


def test_the_two_ends_use_the_two_array_sets():
    assert lr.arrays(*lr.ENDS["k0.3"]).name.endswith("uc-rk0.045")
    assert lr.arrays(*lr.ENDS["k1"]).name.endswith("uc-rk0.15")
    assert lr.arrays(1.0, 0.045) == lr.arrays(*lr.ENDS["k0.3"])
