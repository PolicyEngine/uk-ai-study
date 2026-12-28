"""Tests for statesim/indices.py on made-up numbers (no Microcosm)."""
from types import SimpleNamespace

import numpy as np
import pytest

from statesim import indices as ix
from uk_ai_study.dynamics.indices import exposure


def test_summary_gives_the_rate_by_decile_and_the_pay_of_the_displaced():
    st = SimpleNamespace(employed=np.array([True, True, True]), pp={
        "hh_index": np.array([0, 0, 1]), "weight": np.array([1.0, 1.0, 2.0]),
        "earnings": np.array([10.0, 30.0, 100.0])})
    s = ix.summary(st, np.array([0.1, 0.1, 0.4]), np.array([1, 10]))
    assert s["job_loss_rate_decile1_pct"] == pytest.approx(10)
    assert s["job_loss_rate_decile10_pct"] == pytest.approx(40)
    assert s["mean_pay_displaced"] == pytest.approx((1 + 3 + 80) / 1.0)


def test_every_index_scores_all_nine_occupation_groups():
    for m in ix.MEASURES:
        assert np.isfinite(exposure(np.arange(1, 10), m, "raw")).all(), m
