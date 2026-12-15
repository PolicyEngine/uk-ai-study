"""Output-neutral saving base and distribution helpers (literature review 2026-12-12). Fakes only."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "analysis" / "dynamics")]

import distribution as ds  # noqa: E402

from test_dyn_closure_c import _engine  # noqa: E402

from uk_ai_study.dynamics import closure as ec  # noqa: E402


def test_net_base_is_the_labour_cost_lost_in_the_year():
    eng, path, arr = _engine()
    for t in range(len(path)):
        full = eng.account(t, path, closure="c", **arr)
        net = eng.account(t, path, closure="c", saving_base="net", **arr)
        assert "saving_base" not in full and net["saving_base"] == "net"
        assert net["labour_cost_saved"] == pytest.approx(full["lost_pay_saved_round4"])
        assert net["labour_cost_saved"] <= full["labour_cost_saved"] + 1e-9
        assert net["net_rent"] == pytest.approx(0.3 * net["labour_cost_saved"])
        assert net["survivor_uplift_paid"] == pytest.approx(0.15 * 0.3 * net["labour_cost_saved"])
        assert sum(net[k] for k in ec.LINES) == pytest.approx(net["labour_cost_saved"], rel=1e-12)
    with pytest.raises(ValueError, match="saving base"):
        eng.account(0, path, closure="c", saving_base="gross", **arr)


def test_holding_survivor_pay_on_the_net_base():
    eng, path, arr = _engine()
    t = len(path) - 1
    full = eng.account(t, path, closure="c", **arr)
    rho = 0.15 * full["cumulative_pay_displaced"] / full["lost_pay_saved_round4"]
    net = eng.account(t, path, closure="c", saving_base="net", rho=min(rho, 1.0), **arr)
    if rho <= 1:
        assert net["survivor_uplift_rate"] == pytest.approx(full["survivor_uplift_rate"])


def test_person_groups_partition_everyone():
    age = np.array([5, 30, 40, 70, 20, 80])
    hh = np.array([0, 0, 1, 1, 2, 2])
    g = ds.person_groups(age, hh, 3)
    total = sum(m.astype(int) for m in g.values())
    assert (total == 1).all()
    assert g["children"].tolist() == [True, False, False, False, False, False]
    assert g["working_age_with_children"].tolist() == [False, True, False, False, False, False]
    assert g["pensioners"].tolist() == [False, False, False, True, False, True]


def test_weighted_median():
    assert ds.weighted_median(np.array([1.0, 2.0, 3.0]), np.array([1.0, 1.0, 10.0])) == 3.0
    assert ds.weighted_median(np.array([3.0, 1.0, 2.0]), np.ones(3)) == 2.0


def test_penalty_option_names_and_pay():
    import run_path as rp
    a = rp.parse(["--path", "linear", "--years", "2027", "--closure", "c", "--penalty", "0.2"])
    assert rp.run_name(a).endswith("_uc-rk0.045_pen0.2") and rp.run_args(a, 0)["penalty"] == 0.2
    assert rp.dynamics(rp.dyn_settings(a)).pay_factor(0) == pytest.approx(0.8)
    b = rp.parse(["--path", "linear", "--years", "2027", "--closure", "c"])
    assert rp.run_name(b).endswith("_uc-rk0.045") and "penalty" not in rp.run_args(b, 0)
    assert "penalty" not in rp.dyn_settings(b)


def test_path_cohorts_scale_the_linear_cohort():
    import path_score as ps
    from uk_ai_study.dynamics import paths as dp
    lin = np.tile(np.array([0.001, 0.0, 0.002]), (10, 1))
    out = ps.path_cohorts(lin, dp.logistic_path(midpoint=5.0))
    assert out.sum(axis=0) == pytest.approx(lin.sum(axis=0))
    assert out[0] == pytest.approx(lin[0] * dp.logistic_path(midpoint=5.0).displacement[0] / 0.007)
    with pytest.raises(ValueError, match="proportional"):
        ps.path_cohorts(lin * np.arange(1, 11)[:, None], dp.logistic_path())


def test_numeric_saving_base_interpolates():
    eng, path, arr = _engine()
    t = len(path) - 1
    full = eng.account(t, path, closure="c", **arr)
    net = eng.account(t, path, closure="c", saving_base="net", **arr)
    mid = eng.account(t, path, closure="c", saving_base=0.5, **arr)
    assert mid["labour_cost_saved"] == pytest.approx((full["labour_cost_saved"] + net["labour_cost_saved"]) / 2)
    assert eng.account(t, path, closure="c", saving_base=1.0, **arr)["labour_cost_saved"] == pytest.approx(
        full["labour_cost_saved"])
    with pytest.raises(ValueError, match="numeric"):
        eng.account(t, path, closure="c", saving_base=1.5, **arr)
