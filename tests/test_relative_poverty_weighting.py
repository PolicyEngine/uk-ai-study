"""Relative poverty uses a PERSON-weighted median (uk-ai-study#14, item 2b).

HBAI's unit of analysis is the individual, so the contemporary median of
equivalised household income must count each household once per member.
The study computes relative poverty on two code paths and both are pinned
here on the audit's example:

    three equally weighted households, sizes 1, 1 and 5,
    equivalised incomes 20k, 20k, 40k.

    person-weighted:    7 people, 2 at 20k and 5 at 40k -> median 40k,
                        line 0.6 * 40k = 24k, so the 2 people at 20k are
                        poor: rate 2/7 = 28.57%.
    household-weighted: 3 households, 2 at 20k -> median 20k, line 12k,
                        nobody poor: rate 0%.

1. analysis/recession_backcast.py::relative_poverty_rate — the backcast's own
   helper, fed person-level equivalised income and person weights.
2. policyengine-uk's in_relative_poverty_bhc (used by
   analysis/monte_carlo_families.py::sim_metrics). Its formula
   (policyengine_uk/variables/household/income/in_relative_poverty_bhc.py,
   policyengine-uk 3.0.1) is:

       person_weight = household("household_weight", period) * household(
           "household_count_people", period
       )
       median_income = MicroSeries(income, weights=person_weight).median()
       return income < (median_income * 0.6)

   It is tested on a three-household simulation with the equivalised income
   set directly, so only the median weighting is under test.
"""

import sys
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.filterwarnings("ignore:Accessing .values on a MicroSeries")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

from recession_backcast import relative_poverty_rate  # noqa: E402
from uk_ai_study.data import PERIOD  # noqa: E402

SIZES = [1, 1, 5]
EQUIV_INCOME = [20_000.0, 20_000.0, 40_000.0]
PERSON_RATE = 2 / 7


def test_backcast_helper_uses_person_weighted_median():
    # One row per person, as metrics() passes it (map_to="person").
    income = np.repeat(EQUIV_INCOME, SIZES)
    weights = np.ones(len(income))
    assert relative_poverty_rate(income, weights) == pytest.approx(PERSON_RATE)
    assert relative_poverty_rate(income, weights) == pytest.approx(0.2857, abs=1e-4)


def test_backcast_helper_household_rows_would_give_zero():
    # The contrast the audit warns about: feeding one row per household
    # (household weights) gives median 20k, line 12k and nobody poor.
    income = np.array(EQUIV_INCOME)
    assert relative_poverty_rate(income, np.ones(3)) == 0.0


@pytest.fixture(scope="module")
def three_household_sim():
    from policyengine_uk import Microsimulation

    people, households = {}, {}
    for h, size in enumerate(SIZES):
        members = []
        for i in range(size):
            pid = f"h{h}p{i}"
            people[pid] = {"age": {PERIOD: 40 if i == 0 else 10}}
            members.append(pid)
        households[f"h{h}"] = {
            "members": members,
            "household_weight": {PERIOD: 1.0},
        }
    benunits = {f"b{h}": {"members": hh["members"]} for h, hh in enumerate(households.values())}
    sim = Microsimulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    sim.set_input("equiv_hbai_household_net_income", PERIOD, np.array(EQUIV_INCOME))
    return sim


def test_policyengine_flag_uses_person_weighted_median(three_household_sim):
    sim = three_household_sim
    counts = sim.calculate("household_count_people", PERIOD).values
    assert list(counts) == SIZES
    flag = sim.calculate("in_relative_poverty_bhc", PERIOD).values
    # median 40k (person-weighted), line 24k: the two 20k households are poor,
    # the 40k household is not. A household-weighted median (20k) would flag
    # nobody.
    assert list(flag) == [True, True, False]


def test_monte_carlo_person_rate_is_two_sevenths(three_household_sim):
    # The way monte_carlo_families.sim_metrics aggregates the flag:
    # np.average(person_calc(s, "in_relative_poverty_bhc"), weights=pw).
    sim = three_household_sim
    flag = sim.calculate("in_relative_poverty_bhc", PERIOD, map_to="person").values
    pw = sim.calculate("person_weight", PERIOD, map_to="person").values
    assert np.average(flag, weights=pw) == pytest.approx(PERSON_RATE)
