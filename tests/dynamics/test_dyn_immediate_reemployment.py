"""Immediate re-employment share j (item C and HazardDynamics) and gate UW (no Microcosm needed)."""
from __future__ import annotations

import numpy as np
import pytest

from uk_ai_study.dynamics import engine as de
from uk_ai_study.dynamics import spells as sp
from uk_ai_study.dynamics import uw_gate

SHARES = (0.0, None, 0.412)
LAGS = np.arange(0, 120.05, 0.25)


@pytest.mark.parametrize("share", SHARES)
def test_j_zero_is_bit_identical(share):
    a = sp.state_probabilities("all", LAGS, inactive_share=share)
    b = sp.state_probabilities("all", LAGS, inactive_share=share, immediate_share=0.0)
    for k in a:
        assert np.array_equal(a[k], b[k])
    assert sp.lost_pay_share(inactive_share=share) == sp.lost_pay_share(inactive_share=share, immediate_share=0)


@pytest.mark.parametrize("share", SHARES)
@pytest.mark.parametrize("j", (0.1, 0.25, 0.5))
def test_j_mixes_hazard_path_with_reemployment_at_zero(share, j):
    base = sp.state_probabilities("all", LAGS, inactive_share=share)
    got = sp.state_probabilities("all", LAGS, inactive_share=share, immediate_share=j)
    np.testing.assert_allclose(got["out"], (1 - j) * base["out"], atol=1e-15)
    np.testing.assert_allclose(got["inactive"], (1 - j) * base["inactive"], atol=1e-15)
    np.testing.assert_allclose(got["reemployed"], j + (1 - j) * base["reemployed"], atol=1e-15)
    np.testing.assert_allclose(sum(got.values()), 1.0, atol=1e-12)
    assert sp.state_probabilities("all", 0.0, inactive_share=share, immediate_share=j)["reemployed"] == pytest.approx(j)


def test_j_applied_after_never_return():
    j, nr = 0.2, 0.03
    base = sp.state_probabilities("all", LAGS, never_return=nr)
    got = sp.state_probabilities("all", LAGS, never_return=nr, immediate_share=j)
    np.testing.assert_allclose(got["reemployed"], j + (1 - j) * base["reemployed"], atol=1e-15)


@pytest.mark.parametrize("bad", (-0.1, 1.0, 1.5))
def test_j_out_of_range(bad):
    with pytest.raises(ValueError):
        sp.state_probabilities("all", 1.0, immediate_share=bad)
    with pytest.raises(ValueError):
        de.HazardDynamics(de.spells_state_probabilities(), immediate_share=bad)


@pytest.mark.parametrize("share", SHARES)
def test_lost_pay_linear_in_j(share):
    l0 = sp.lost_pay_share(inactive_share=share)
    for j in (0.1, 0.3):
        assert sp.lost_pay_share(inactive_share=share, immediate_share=j) == pytest.approx(
            (1 - j) * l0 + j * sp.DEFAULT_PENALTY, abs=1e-12)


@pytest.mark.parametrize("share", SHARES)
def test_calibrated_j_hits_target(share):
    j = sp.immediate_share_for_loss(0.367, inactive_share=share)
    assert 0 < j < 1
    assert sp.lost_pay_share(inactive_share=share, immediate_share=j) == pytest.approx(0.367, abs=1e-12)


@pytest.mark.parametrize("share", SHARES)
def test_lfs_j_hits_reemployment_rate(share):
    j = sp.immediate_share_from_reemployment_rate(0.40, inactive_share=share)
    got = sp.expected_months("all", 0.0, 3.0, inactive_share=share, immediate_share=j)["reemployed"] / 3
    assert got == pytest.approx(0.40, abs=1e-12)


def test_all_ages_rate_windows():
    """RED02 all-ages means; the old 1998-2003 rate covers over-41s only and sits below them."""
    assert sp.lfs_reemployment_rate("uw") == pytest.approx(0.439, abs=5e-4)
    assert sp.lfs_reemployment_rate("latest") == pytest.approx(0.388, abs=5e-4)
    assert sp.lfs_reemployment_rate("uw", "50+") < np.mean(list(sp.LFS_REEMPLOYMENT_RATE_OVER41.values()))
    assert np.mean(list(sp.LFS_REEMPLOYMENT_RATE_OVER41.values())) < sp.lfs_reemployment_rate("uw")
    with pytest.raises(KeyError):
        sp.lfs_reemployment_rate("1998-2003")


def test_gate_uw_passes_at_default_share_with_period_matched_j():
    s = sp.derived_inactive_share()
    j = sp.immediate_share_from_reemployment_rate(sp.lfs_reemployment_rate("uw"), inactive_share=s)
    assert j == pytest.approx(0.306, abs=5e-4)
    assert uw_gate.evaluate(inactive_share=s, immediate_share=j)["pass"]
    assert sp.immediate_share_from_reemployment_rate(
        sp.lfs_reemployment_rate("latest"), inactive_share=s) == pytest.approx(0.244, abs=5e-4)


def test_solvers_refuse_a_given_j():
    with pytest.raises(ValueError):
        sp.immediate_share_for_loss(0.367, immediate_share=0.1)
    with pytest.raises(ValueError):
        sp.immediate_share_from_reemployment_rate(0.4, immediate_share=0.1)


# ------------------------------------------------------------------ HazardDynamics
def _dyn(share=None, j=0.0, jsa="unemployed", via="engine"):
    if via == "engine":
        return de.HazardDynamics(de.spells_state_probabilities(inactive_share=share), jsa=jsa, immediate_share=j)
    return de.HazardDynamics(de.spells_state_probabilities(inactive_share=share, immediate_share=j), jsa=jsa)


@pytest.mark.parametrize("share", SHARES)
@pytest.mark.parametrize("jsa", ("unemployed", "round4"))
def test_hazard_dynamics_j_zero_identical(share, jsa):
    a, b = _dyn(share, 0.0, jsa), de.HazardDynamics(de.spells_state_probabilities(inactive_share=share), jsa=jsa)
    for lag in range(4):
        assert a.year_states("all", lag) == b.year_states("all", lag)


@pytest.mark.parametrize("share", SHARES)
@pytest.mark.parametrize("jsa", ("unemployed", "round4"))
@pytest.mark.parametrize("j", (0.19, 0.42))
def test_hazard_dynamics_year_states_mix(share, jsa, j):
    """year_states(j) = (1 - j) year_states(0) + j on YearState(0, 0, 're'); check is zero."""
    d0, dj = _dyn(share, 0.0, jsa), _dyn(share, j, jsa)
    pf = 1 - sp.DEFAULT_PENALTY
    for lag in range(10):
        want = {k: (1 - j) * v for k, v in d0.year_states("all", lag).items()}
        k0 = de.YearState(0, 0, "re", pf)
        want[k0] = want.get(k0, 0.0) + j
        got = dj.year_states("all", lag)
        assert set(got) == set(want)
        for k in want:
            assert got[k] == pytest.approx(want[k], abs=1e-12)
        assert dj.check("all", lag) <= 1e-12
    jsa0 = sum(p * s.jsa_months for s, p in d0.year_states("all", 0).items())
    jsaj = sum(p * s.jsa_months for s, p in dj.year_states("all", 0).items())
    assert jsaj == pytest.approx((1 - j) * jsa0, abs=1e-12)


@pytest.mark.parametrize("j", (0.19, 0.42))
def test_engine_field_equals_c_argument(j):
    a, b = _dyn(None, j, via="engine"), _dyn(None, j, via="c")
    for lag in range(3):
        sa, sb = a.year_states("all", lag), b.year_states("all", lag)
        assert set(sa) == set(sb)
        for k in sa:
            assert sa[k] == pytest.approx(sb[k], abs=1e-12)


def test_engine_field_works_with_stub():
    """The 0-month state also holds jobs found early in the year (tent binning), so compare with the mix."""
    k0 = de.YearState(0, 0, "re", 1 - sp.DEFAULT_PENALTY)
    y0 = de.HazardDynamics(de.hazard_state_probabilities()).year_states("all", 0)
    ys = de.HazardDynamics(de.hazard_state_probabilities(), immediate_share=0.3).year_states("all", 0)
    assert ys[k0] == pytest.approx(0.7 * y0[k0] + 0.3, abs=1e-12)
    assert sum(ys.values()) == pytest.approx(1.0, abs=1e-12)


# ------------------------------------------------------------------ gate UW
def test_uw_tables_shape():
    for rows in sp.UPWARD_WRIGHT_PAY_INCL_ZEROS.values():
        assert [(lo, hi) for lo, hi, _, _ in rows] == list(uw_gate.WINDOWS)
        assert all(est < 0 and se > 0 for _, _, est, se in rows)


def test_uw_year1_reproduces_lit_review_numbers():
    """labour_market.md issue 1: year-1 loss 0.436 at share 0 and 0.561 at the default."""
    assert uw_gate.profile(inactive_share=0.0)[0] == pytest.approx(0.436, abs=5e-4)
    assert uw_gate.profile()[0] == pytest.approx(0.561, abs=5e-4)


@pytest.mark.parametrize("share", (0.0, None))
def test_engine_profile_matches_spells(share):
    for j in (0.0, 0.2):
        dyn = _dyn(share, j)
        np.testing.assert_allclose(uw_gate.engine_profile(dyn), uw_gate.profile(inactive_share=share,
                                                                                immediate_share=j), atol=2e-4)


def test_uw_score_ci():
    model = [-est for _, _, est, _ in sp.UPWARD_WRIGHT_PAY_INCL_ZEROS["psm_table7"]]
    sc = uw_gate.score(model)
    assert sc["psm_table7"]["all_in_ci95"]
    far = [m + 0.2 for m in model]
    assert not uw_gate.score(far)["psm_table7"]["all_in_ci95"]


# ------------------------------------------------------------------ run_path settings
def _rp():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "analysis" / "dynamics" / "run_path.py"
    spec = importlib.util.spec_from_file_location("run_path_j", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_run_path_names_unchanged_at_j_zero():
    rp = _rp()
    args = rp.parse(["--summarise"])
    s = rp.dyn_settings(args)
    assert "immediate_share" not in s
    assert rp.dyn_tag(s) == "hazard-idefault-all-jsaunemployed"
    assert rp.dynamics(s).immediate_share == 0.0


def test_run_path_j_flag():
    rp = _rp()
    args = rp.parse(["--summarise", "--immediate-share", "0.253"])
    s = rp.dyn_settings(args)
    assert s["immediate_share"] == 0.253
    assert rp.dyn_tag(s) == "hazard-idefault-all-jsaunemployed-j0.253"
    assert rp.dynamics(s).immediate_share == 0.253
    with pytest.raises(SystemExit):
        rp.parse(["--immediate-share", "1.0"])
    with pytest.raises(SystemExit):
        rp.parse(["--dynamics", "off", "--immediate-share", "0.2"])


def test_uw_pay_restated_scores():
    model = uw_gate.profile(immediate_share=0.0)
    a = uw_gate.score(model, pay_denominator=True)["psm_table7"]["windows"][0]
    r = uw_gate.PAY_OVER_TOTAL_INCOME_R0["psm_table7"]
    assert a["uw"] == pytest.approx(0.367 / r) and a["se"] == pytest.approx(0.028 / r)


def test_uw_states_window_means():
    st = uw_gate.states(inactive_share=0.0)
    assert st["unemployed_mean_0_3m"] > st["unemployed_3m"]
    assert st["unemployed_mean_9_12m"] > st["unemployed_12m"]
