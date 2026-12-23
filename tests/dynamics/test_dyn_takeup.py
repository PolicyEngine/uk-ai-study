"""Unit tests for uk_ai_study.dynamics.takeup (item F). Fakes only, no Microcosm."""
import numpy as np
import pytest

from statesim import engine
from uk_ai_study.dynamics import takeup as tk

ENT = np.array([0.0, 500.0, 2000.0, 6000.0, 12000.0])


def test_round4_q_reproduced_from_measured_rates():
    q = tk.q_from_rates(tk.R_EXISTING_UNEMPLOYED, tk.R0_DISPLACED_FLAGS)
    assert q == pytest.approx(0.514, abs=1e-3)
    assert round(q, 2) == engine.TAKEUP_Q == tk.SETTINGS["round4"]
    assert tk.takeup_rate(q) == pytest.approx(tk.R_EXISTING_UNEMPLOYED)


def test_dwp_lower_sensitivity_below_round4():
    q = tk.SETTINGS["dwp_caseload_fye2025"]
    assert q == pytest.approx((0.72 - tk.R0_DISPLACED_FLAGS) / (1 - tk.R0_DISPLACED_FLAGS))
    assert 0 < q < engine.TAKEUP_Q
    assert tk.SETTINGS["flags_only"] == 0.0 and tk.SETTINGS["full"] == 1.0


def test_defaults_match_round4_mode_mix():
    flag = np.array([True, True, False, False, False])
    p = tk.claim_probability(ENT, np.full(5, 3.0), flag)
    assert p.tolist() == [0.0, 1.0, engine.TAKEUP_Q, engine.TAKEUP_Q, engine.TAKEUP_Q]


def test_mix_change_reproduces_statesim_takeup_mix():
    rng = np.random.default_rng(0)
    base_flag, y_flag, base_claim, y_claim = rng.normal(size=(4, 50)) * 1000
    q = engine.TAKEUP_Q
    p = tk.claim_probability(np.ones(50), np.zeros(50), np.zeros(50, bool))
    ours = base_flag + tk.mix_change(p, y_claim - base_claim, y_flag - base_flag)
    np.testing.assert_allclose(ours, engine.takeup_mix(q, base_flag, y_flag, base_claim, y_claim))


def test_spell_length_does_not_change_default_takeup():
    flag = np.zeros(5, bool)
    p0 = tk.claim_probability(ENT, np.zeros(5), flag)
    for m in (3.0, 6.0, 12.0, 30.0):
        np.testing.assert_array_equal(tk.claim_probability(ENT, np.full(5, m), flag), p0)


@pytest.mark.parametrize("eps", [0.0, 0.46, 0.78, 2.0])
@pytest.mark.parametrize("q", [0.0, 0.40, 0.75, 1.0])
def test_bounded_and_monotone_in_entitlement(eps, q):
    e = np.linspace(0, 20000, 201)
    for flag in (False, True):
        p = tk.claim_probability(e, np.full(e.size, 4.0), np.full(e.size, flag), q=q,
                                 elasticity=eps, ref_entitlement=4000.0)
        assert np.all((p >= 0) & (p <= 1))
        assert np.all(np.diff(p) >= 0)
        assert p[0] == 0.0


def test_gradient_leaves_q_at_reference_entitlement():
    p = tk.claim_probability([4000.0], [2.0], [False], elasticity=0.46, ref_entitlement=4000.0)
    assert p[0] == pytest.approx(engine.TAKEUP_Q)


def test_persistence_across_years_with_falling_entitlement():
    flag = np.zeros(4, bool)
    years = [np.array([8000.0, 8000, 8000, 8000]),
             np.array([3000.0, 8000, 0.0, 1000]),
             np.array([1000.0, 8000, 5000, 500])]
    kw = dict(elasticity=0.78, ref_entitlement=4000.0)
    p = tk.claim_probability(years[0], np.zeros(4), flag, **kw)
    history = [p]
    for t, e in enumerate(years[1:], start=1):
        p = tk.claim_probability(e, np.full(4, 12.0 * t), flag, prior=p, **kw)
        history.append(p)
    h = np.array(history)
    # unit 0 and 3 stay entitled: never below their year-1 probability
    assert np.all(np.diff(h[:, 0]) >= 0) and np.all(np.diff(h[:, 3]) >= 0)
    assert h[2, 0] == h[0, 0]
    # unit 2 loses entitlement in year 2 (no claim), regains in year 3 (fresh decision)
    assert h[1, 2] == 0.0
    assert h[2, 2] == pytest.approx(tk.claim_probability([5000.0], [0.0], [False], **kw)[0])


def test_persistence_is_identity_at_defaults():
    flag = np.array([False, True, False])
    e = np.array([3000.0, 3000.0, 3000.0])
    p1 = tk.claim_probability(e, np.zeros(3), flag)
    p2 = tk.claim_probability(e, np.full(3, 12.0), flag, prior=p1)
    np.testing.assert_array_equal(p1, p2)


def test_input_validation():
    with pytest.raises(ValueError):
        tk.claim_probability([1.0], [-1.0], [False])
    with pytest.raises(ValueError):
        tk.claim_probability([1.0], [1.0], [False], q=1.2)
    with pytest.raises(ValueError):
        tk.claim_probability([1.0], [1.0], [False], elasticity=0.5)
    with pytest.raises(ValueError):
        tk.claim_probability([np.nan], [1.0], [False])
    with pytest.raises(ValueError):
        tk.caseload_takeup([0.5], [0.0], [1.0])


def test_jsa_months_capped_per_spell_not_per_year():
    # spell of 9 months in year 1: 6 months JSA
    assert tk.jsa_months(0.0, 9.0) == 6.0
    # spell straddling the year end: 4 months in year 1, 8 more in year 2
    y1, y2 = tk.jsa_months(0.0, 4.0), tk.jsa_months(4.0, 8.0)
    assert (y1, y2) == (4.0, 2.0) and y1 + y2 == tk.JSA_MAX_MONTHS
    # long-term unemployed in year 2 get none
    assert tk.jsa_months(12.0, 12.0) == 0.0
    # round-4 benefit_mix uses min(s, 6) for a spell starting at the year start
    for s in (0, 3, 6, 9, 12):
        assert tk.jsa_months(0.0, float(s)) == min(s, 6)


def test_jsa_rates_and_age_cap():
    np.testing.assert_array_equal(tk.jsa_weekly_rate([18, 24, 25, 60]), [75.65, 75.65, 95.55, 95.55])
    assert tk.JSA_MAX_WEEKS * tk.JSA_RATE_25_PLUS == pytest.approx(2484.30)
    np.testing.assert_array_equal(tk.jsa_weekly_rate([24, 25], 99.0, 78.0), [78.0, 99.0])
    assert tk.jsa_upper_age(2027) == 67 and tk.jsa_upper_age(2036) == 67
    assert tk.jsa_upper_age(2027, round4=True) == 66
    with pytest.raises(ValueError):
        tk.jsa_upper_age(2044)


def test_expenditure_takeup_equals_caseload_at_flat_q():
    w = np.ones(5)
    p = tk.claim_probability(ENT, np.zeros(5), np.zeros(5, bool))
    assert tk.expenditure_takeup(p, ENT, w) == pytest.approx(tk.caseload_takeup(p, ENT, w))


def test_expenditure_takeup_exceeds_caseload_with_gradient():
    w = np.array([1.0, 3.0, 2.0, 1.0, 1.0])
    ref = float((ENT * w)[ENT > 0].sum() / w[ENT > 0].sum())
    for eps in tk.ANDERSON_MEYER_ELASTICITY:
        p = tk.claim_probability(ENT, np.zeros(5), np.zeros(5, bool), elasticity=eps, ref_entitlement=ref)
        assert tk.expenditure_takeup(p, ENT, w) > tk.caseload_takeup(p, ENT, w)
    # the DWP benchmark has the same direction
    assert tk.R_DWP_EXPENDITURE_FYE2025 > tk.R_DWP_CASELOAD_FYE2025


def test_gradient_implied_overall_elasticity_below_cited_range():
    # eps applied to q' implies an elasticity of r of eps * q'(1 - r0) / r at E_ref
    q, r0 = engine.TAKEUP_Q, tk.R0_DISPLACED_FLAGS
    r = tk.takeup_rate(q, r0)
    h = 1e-4
    lo, hi = (tk.claim_probability([4000 * (1 + d)], [0.0], [False], elasticity=0.78,
                                   ref_entitlement=4000.0)[0] for d in (-h, h))
    implied = (r0 + (1 - r0) * hi - (r0 + (1 - r0) * lo)) / (2 * h) / r
    assert implied == pytest.approx(0.78 * q * (1 - r0) / r, rel=1e-3)
    assert implied < min(tk.ANDERSON_MEYER_ELASTICITY)
