"""Gate G4 helpers on fakes (no Microcosm, no saved arrays)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analysis" / "dynamics"))

import gate_g4 as g  # noqa: E402

from uk_ai_study.dynamics import engine as de  # noqa: E402


@pytest.mark.parametrize("years", [1, 3])
@pytest.mark.parametrize("kw", [{}, {"hazard_scale": 0.5}, {"inactive_share": 0.0}])
def test_cohort_rate_hits_the_unemployed_stock_in_the_engine(years, kw):
    n = 400
    dyn = de.HazardDynamics(de.spells_state_probabilities(**kw))
    people = de.People(np.arange(n), np.full(n, 10.0), np.ones(n, bool), np.full(n, 40.0), n)
    rate = g.cohort_rate(dyn, g.TARGET, years)
    eng = de.CohortEngine(people, np.full((years, n), rate), np.zeros(n, int), 1, dyn)
    assert eng.unemployed(years - 1) / (10.0 * n) == pytest.approx(g.TARGET, rel=1e-12)
    assert rate * years > g.TARGET  # people find work, so more than the stock must be displaced


def test_whole_year_out_needs_no_scaling():
    assert g.cohort_rate(g.WholeYearOut(), 0.026, 1) == 0.026
    (state, p), = g.WholeYearOut(0).year_states("all", 0).items()
    assert (state.months_out, state.jsa_months, p) == (12, 0, 1.0)


def test_score_by_hand():
    w, n = np.array([1.0, 1.0]), np.array([1.0, 3.0])
    base = {"equiv_hbai_household_net_income": np.array([10.0, 10.0]), "poverty_threshold_bhc": np.array([6.0, 6.0]),
            "equiv_hbai_household_net_income_ahc": np.array([9.0, 4.0]), "poverty_threshold_ahc": np.array([5.0, 5.0])}
    same = {"eq": np.array([10.0, 10.0]), "eqa": np.array([9.0, 4.0]), "thr": np.full(2, 6.0), "thra": np.full(2, 5.0)}
    hit = {**same, "eq": np.array([2.0, 2.0]), "eqa": np.array([1.0, 1.0])}
    s = g.score([("same", np.array([0.5, 1.0])), ("hit", np.array([0.5, 0.0]))],
                {"same": same, "hit": hit}.__getitem__, w, n, base)
    assert s["d_bhc"].tolist() == [0.5, 0.0]
    assert s["d_ahc"].tolist() == [0.5, 0.0]  # household 2 is poor AHC in both
    assert s["relative_bhc_pp"] == pytest.approx(12.5)  # half of a one-person household out of four people
    with pytest.raises(RuntimeError):
        g.score([("same", np.array([0.5, 1.0]))], {"same": same}.__getitem__, w, n, base)


def test_bootstrap_se_is_zero_without_variation():
    assert g.bootstrap_se(np.full(50, 0.01), np.ones(50), draws=20) == pytest.approx(0, abs=1e-12)


def test_person_groups_partition_everyone():
    m = g.person_groups(np.array([40.0, 10.0, 30.0, 70.0]), np.array([0, 0, 1, 1]), 2)
    assert {k: np.flatnonzero(v).tolist() for k, v in m.items()} == {
        "working_age_no_children": [2], "working_age_parents": [0], "children": [1], "pensioners": [3]}
