"""C-AIOE major-group table reproduces from packaged unit-group data (#14 1f).
Offline; reads only uk_ai_study/data/."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

import verify_exposure_crosswalk as vx  # noqa: E402


def test_major_group_aggregation_reproduces_packaged_table():
    table, max_diff = vx.compare()
    assert max_diff < vx.TOL
    assert int(table["n_weighted"].sum()) == 340
    assert len(table) == 9
