"""Item C: spells, re-employment and exits to inactivity (no Microcosm needed)."""
from __future__ import annotations

import numpy as np
import pytest

from uk_ai_study.dynamics import spells as sp

BANDS = sp.AGE_BANDS


def test_unem01_2025_shares_reproduce_round4():
    assert np.round(100 * sp.stock_shares("all"), 1).tolist() == [59.1, 17.8, 12.9, 10.2]


def test_fitted_hazards_reproduce_round4():
    assert np.round(sp.hazards("all"), 3).tolist() == list(sp.ROUND4_HAZARDS)


@pytest.mark.parametrize("band", BANDS)
def test_steady_state_stock_reproduces_unem01_shares(band):
    np.testing.assert_allclose(sp.implied_shares(sp.hazards(band)), sp.stock_shares(band), atol=1e-10)


def test_round4_hazards_give_round4_shares():
    np.testing.assert_allclose(sp.implied_shares(sp.ROUND4_HAZARDS), sp.ROUND4_SHARES, atol=6e-4)


@pytest.mark.parametrize("band", BANDS)
def test_steady_state_stock_by_simulation(band):
    """A constant inflow run through the cohort path gives the UNEM01 stock shares (published data)."""
    t = np.arange(0, 240, 0.1)
    out = sp.state_probabilities(band, t, inactive_share=0.0)["out"]
    bins = [(0, 6), (6, 12), (12, 24), (24, 240)]
    stock = np.array([out[(t >= a) & (t < b)].sum() for a, b in bins])
    np.testing.assert_allclose(stock / stock.sum(), sp.stock_shares(band), atol=3e-3)
    if band == "all":
        np.testing.assert_allclose(stock / stock.sum(), [0.591, 0.178, 0.129, 0.102], atol=3e-3)


def test_absorbing_inactivity_closed_form():
    t = np.array([1.0, 6, 12, 30, 100])
    s = 0.3
    p = sp.state_probabilities("all", t, inactive_share=s, inactive_returns=False)
    surv = sp._survival(t, sp.hazards("all"))
    np.testing.assert_allclose(p["inactive"], s * (1 - surv), atol=1e-12)
    np.testing.assert_allclose(p["reemployed"], (1 - s) * (1 - surv), atol=1e-12)


def test_reentry_restarts_duration():
    """With returns on, unemployment exceeds the cohort survival (re-entrants), and the
    re-entrants face the 0-6 month hazard: in the long run 'out' is far above the
    12+ month survival tail alone would imply relative to the inactive pool."""
    t = np.array([24.0, 60.0])
    s = 0.412
    on = sp.state_probabilities("all", t, inactive_share=s)
    off = sp.state_probabilities("all", t, inactive_share=s, inactive_returns=False)
    surv = sp._survival(t, sp.hazards("all"))
    assert (on["out"] > surv).all() and np.allclose(off["out"], surv)
    # re-entrants at duration 0 leave fast: their stock is about inflow x mean short spell,
    # far below what a 12+ month hazard (0.068) would hold
    x = sp.x02_split()
    r_leave = sp._monthly_rate(x["h_i_to_e"] + x["h_i_to_u"])
    r_iu = r_leave * x["h_i_to_u"] / (x["h_i_to_e"] + x["h_i_to_u"])
    reentrants = on["out"][1] - surv[1]
    assert reentrants < on["inactive"][1] * r_iu / 0.068


def test_round4_mean_months_and_lost_pay_share():
    from statesim.engine import lost_pay_share

    v = sp._stock_integrals(sp.hazards("all"))
    exact = v[0] + v[1]  # integral of S over the first year
    assert sp.months_unemployed("all", inactive_share=0.0) == pytest.approx(exact, abs=1e-3)
    assert exact == pytest.approx(4.48, abs=5e-3)  # round 4: mean 4.48 months
    assert sp.lost_pay_share("all", inactive_share=0.0) == pytest.approx(lost_pay_share(), abs=1e-3)
    assert lost_pay_share() == pytest.approx(0.436, abs=5e-4)


def test_zero_inactive_share_is_round4_survival():
    t = np.array([0.0, 3, 6, 9, 12, 24, 36])
    p = sp.state_probabilities("all", t, inactive_share=0.0)
    np.testing.assert_allclose(p["out"], sp._survival(t, sp.hazards("all")), atol=1e-9)
    np.testing.assert_allclose(p["inactive"], 0.0)


@pytest.mark.parametrize("band", BANDS + ("18-24", 30, 61))
@pytest.mark.parametrize("kw", [{}, {"inactive_share": 0.0}, {"inactive_share": 0.412},
                                {"inactive_returns": False}, {"hazard_scale": 0.5},
                                {"never_return": 0.05}, {"window": "latest"}])
def test_probabilities_sum_to_one(band, kw):
    t = np.linspace(0, 240, 97)
    p = sp.state_probabilities(band, t, **kw)
    total = p["out"] + p["reemployed"] + p["inactive"]
    np.testing.assert_allclose(total, 1.0, atol=1e-9)
    for v in p.values():
        assert (v >= -1e-12).all() and (v <= 1 + 1e-12).all()


def test_scalar_lag_returns_floats():
    p = sp.state_probabilities("all", 12)
    assert set(p) == {"out", "reemployed", "inactive"} and all(isinstance(v, float) for v in p.values())


@pytest.mark.parametrize("band", BANDS)
def test_hazard_scaling_monotone(band):
    ks = np.linspace(*sp.HAZARD_SCALE_RANGE, 6)
    t = np.array([3.0, 6, 12, 24])
    outs = np.array([sp.state_probabilities(band, t, hazard_scale=k)["out"] for k in ks])
    assert (np.diff(outs, axis=0) < 0).all()  # faster exit, fewer still out
    months = [sp.months_unemployed(band, hazard_scale=k) for k in ks]
    assert (np.diff(months) < 0).all()


def test_inactive_share_monotone_and_default():
    d = sp.derived_inactive_share()
    raw = sp.x02_split()["inactive_share"]
    assert 0.24 < d < 0.27 and 0.40 < raw < 0.42 and d < raw
    ss = [0.0, d, raw]
    re12 = [sp.state_probabilities("all", 12, inactive_share=s)["reemployed"] for s in ss]
    assert re12[0] > re12[1] > re12[2]
    assert sp.state_probabilities("all", 12) == sp.state_probabilities("all", 12, inactive_share=d)


def test_default_matches_x02_job_finding():
    """By construction the job-finding flow out of the steady-state stock equals X02 U->E."""
    q = sp.stock_quarterly_exit("all") * (1 - sp.derived_inactive_share())
    assert q == pytest.approx(sp.x02_split()["h_u_to_e"] / 100, abs=1e-12)


def test_upward_wright_consistency():
    """Over 60% re-employed at one year, over 70% at two, unemployed below 15% at 12 months."""
    for s in (sp.derived_inactive_share(), sp.x02_split()["inactive_share"]):
        p12 = sp.state_probabilities("all", 12, inactive_share=s)
        p24 = sp.state_probabilities("all", 24, inactive_share=s)
        assert p12["reemployed"] > 0.60 and p24["reemployed"] > 0.70 and p12["out"] < 0.15


def test_inactivity_returns_and_absorbing():
    s = sp.derived_inactive_share()
    ret = sp.state_probabilities("all", 120, inactive_share=s)
    absorb = sp.state_probabilities("all", 120, inactive_share=s, inactive_returns=False)
    assert ret["inactive"] < 0.01
    assert absorb["inactive"] == pytest.approx(s, abs=0.01)


def test_never_return_floor():
    p = sp.state_probabilities("all", 240, never_return=0.05)
    assert p["inactive"] >= 0.05
    with pytest.raises(ValueError):
        sp.state_probabilities("all", 12, never_return=0.2)


def test_age_bands_and_mapping():
    assert sp.normalise_band(17) == sp.normalise_band("16-17") == "16-24"
    assert sp.normalise_band(49) == "25-49" and sp.normalise_band(50) == "50+"
    m = [sp.months_unemployed(b, inactive_share=0.0) for b in ("16-24", "25-49", "50+")]
    assert m[0] < m[1] < m[2]  # spells lengthen with age
    with pytest.raises(KeyError):
        sp.normalise_band("65+")


def test_band_levels_add_up_to_total():
    lv = sp._unem01_window()
    total = lv["16+"]
    parts = sp._levels("16-24") + lv["25-49"] + lv["50+"]
    np.testing.assert_allclose(parts, total)
    direct = lv["16-17"][:3] + lv["18-24"][:3]
    np.testing.assert_allclose(sp._levels("16-24")[:3], direct, rtol=0.01)


def test_implied_16_17_long_duration_matches_published_where_unsuppressed():
    """The residual's 24+ column (which pins h3) implies the published 16-17 value."""
    rows = [r for r in sp._read(sp.UNEM01_CSV) if r["period"].endswith("2025")]
    by = {(r["period"], r["band"]): r for r in rows}
    checked = 0
    for (period, band), r in by.items():
        if band != "16-17" or r["gt24"] == "":
            continue
        implied = (float(by[(period, "16+")]["gt24"]) - float(by[(period, "18-24")]["gt24"])
                   - float(by[(period, "25-49")]["gt24"]) - float(by[(period, "50+")]["gt24"]))
        assert implied == pytest.approx(float(r["gt24"]), abs=1.0)
        checked += 1
    assert checked == 3


def test_pay_factor():
    assert sp.pay_factor(0) == pytest.approx(0.9)
    np.testing.assert_allclose(sp.pay_factor(np.array([0, 3, 9])), 0.9)
    assert sp.pay_factor(2, penalty=0.0) == 1.0 and sp.pay_factor(2, penalty=0.2) == pytest.approx(0.8)
    with pytest.raises(ValueError):
        sp.pay_factor(1, penalty=0.25)
    uw = sp.pay_factor(np.array([0.5, 2, 4, 6, 8, 15]), profile="upward_wright_2019")
    np.testing.assert_allclose(uw, 1 - np.array([0.106, 0.145, 0.119, 0.112, 0.101, 0.101]))


def test_lost_pay_share_rises_with_inactivity_and_penalty():
    a = sp.lost_pay_share("all", inactive_share=0.0)
    b = sp.lost_pay_share("all")
    c = sp.lost_pay_share("all", penalty=0.2)
    assert a < b < c < 1


def test_fit_rejects_bad_shares():
    with pytest.raises(ValueError):
        sp.fit_hazards((0.5, 0.5, 0.0, 0.0))


# --------------------------------------------------------------------------
# optional LFS panel refinement, on a synthetic panel
# --------------------------------------------------------------------------


def _synthetic_panel(tmp_path):
    import pandas as pd

    rng = np.random.default_rng(0)
    n = 4000
    status = np.empty((n, 5), dtype=int)
    status[:, 0] = rng.choice([1, 5, 6], size=n, p=[0.6, 0.2, 0.2])
    for q in range(1, 5):
        prev = status[:, q - 1]
        u = rng.random(n)
        nxt = np.where(prev == 5, np.where(u < 0.3, 1, np.where(u < 0.5, 6, 5)),
                       np.where(prev == 1, np.where(u < 0.02, 5, 1), np.where(u < 0.05, 1, 6)))
        status[:, q] = nxt
    df = pd.DataFrame(status, columns=[f"INCAC05{q}" for q in range(1, 6)])
    df["AGE1"] = rng.integers(16, 70, size=n)
    df["LGWT22"] = 1.0
    path = tmp_path / "lgwt22_5q_jm22_jm23.tab"
    df.to_csv(path, sep="\t", index=False)
    return path


def test_lfs_panels_synthetic(tmp_path):
    from uk_ai_study.dynamics import lfs_panels

    panel = lfs_panels.load_panels([_synthetic_panel(tmp_path)])
    res = lfs_panels.summarise(panel)
    allu = res[(res.population == "all_unemployed") & (res.band == "all")].iloc[0]
    assert allu.p_to_e == pytest.approx(0.3, abs=0.03)
    assert allu.p_to_i == pytest.approx(0.2, abs=0.03)
    assert allu.inactive_share == pytest.approx(0.4, abs=0.04)
    assert set(res.band) == {"16-24", "25-49", "50+", "all"}
    sums = res.p_still + res.p_to_e + res.p_to_i
    np.testing.assert_allclose(sums, 1.0)


def test_lfs_recent_job_losers_selection():
    """Hand-built panel: only E(q-1) -> U(q) people enter the job-loser population."""
    import pandas as pd

    from uk_ai_study.dynamics import lfs_panels

    rows = [
        # E, U, E: job loser re-employed (pair q=1)
        ([1, 5, 1, 1, 1], 30, 1.0),
        # E, U, I: job loser to inactivity (pair q=1)
        ([1, 5, 6, 6, 6], 30, 1.0),
        # E, U, U, I: two job-loser pairs? only q=1 qualifies (q=2 has U at q-1)
        ([1, 5, 5, 6, 6], 30, 2.0),
        # I, U, E: entrant, not a job loser
        ([6, 5, 1, 1, 1], 30, 5.0),
        # missing next status is dropped
        ([1, 5, -9, 1, 1], 30, 5.0),
    ]
    df = pd.DataFrame([r[0] for r in rows], columns=lfs_panels.INCAC_COLS)
    df["AGE1"] = [r[1] for r in rows]
    df["LGWT"] = [r[2] for r in rows]
    res = lfs_panels.transitions(df, "recent_job_losers").set_index("band")
    allr = res.loc["all"]
    assert allr.pairs == 3 and allr.weight == pytest.approx(4.0)
    assert allr.p_to_e == pytest.approx(0.25) and allr.p_to_i == pytest.approx(0.25)
    assert allr.p_still == pytest.approx(0.5)
    assert allr.inactive_share == pytest.approx(0.5)
