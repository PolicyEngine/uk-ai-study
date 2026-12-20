"""Synthetic integration checks against the pinned model (uk-ai-study#14, 4d).

These run the study's own shock path end to end on tiny hand-built
households and assert FINAL tax-benefit outcomes, not only the shock
arithmetic:

    uk_ai_study.shocks.apply_shocks            (who is displaced, new pay)
    uk_ai_study.shocks.build_shocked_simulation (the displacement transition)
    policyengine-uk 3.0.1                       (tax, NI, UC, poverty)

build_shocked_simulation builds its shocked simulation with
uk_ai_study.data.microsimulation(), which loads Microcosm. Here that one
function is monkeypatched to build the same synthetic situation instead;
everything else is the production code. displacement_rate=1.0 with zero
wage uplift and zero capital shock displaces every employee in the
situation (one per case) and changes nothing else.

Hand-checked figures use 2027-28 law as the pinned model has it: personal
allowance 12,570, basic rate 20%, employee NI 8% and Class 4 6% above
12,570, UC taper 55%, benefit cap 22,020 a year for a couple outside London.
"""

import numpy as np
import pandas as pd
import pytest

from uk_ai_study.data import PERIOD
from uk_ai_study.shocks import ShockScenario, apply_shocks, build_shocked_simulation

pytestmark = pytest.mark.filterwarnings("ignore:Accessing .values on a MicroSeries")

Y = PERIOD
DISPLACE_ALL = ShockScenario("integration", 1.0, 0.0, 0.0)
FULL_TIME_HOURS = 37.5 * 52


def _person(age, **values):
    return {"age": {Y: age}, **{k: {Y: v} for k, v in values.items()}}


def _worker(age, **values):
    return _person(
        age, employment_status="FT_EMPLOYED", hours_worked=FULL_TIME_HOURS, **values
    )


def _household(people, rent=9_000):
    ids = list(people)
    return {
        "people": people,
        "benunits": {"bu": {"members": ids}},
        "households": {
            "hh": {
                "members": ids,
                "region": {Y: "NORTH_WEST"},
                "household_weight": {Y: 1.0},
                "rent": {Y: rent},
                "tenure_type": {Y: "RENT_PRIVATELY"},
            }
        },
    }


def _displace(situation, monkeypatch):
    """Baseline and shocked simulations through the study's own code."""
    from policyengine_uk import Microsimulation

    import uk_ai_study.data as data

    baseline = Microsimulation(situation=situation)
    employment = baseline.calculate("employment_income", Y).values
    n = len(employment)
    persons = pd.DataFrame(
        {
            "age": baseline.calculate("age", Y).values,
            "employment_income": employment,
            "savings_interest_income": np.zeros(n),
            "dividend_income": np.zeros(n),
            "weight": np.ones(n),
            "soc_major_group": np.full(n, 2.0),
            "exposure": np.zeros(n),
            "complementarity": np.full(n, 0.5),
        }
    )
    shocked_table = apply_shocks(persons, DISPLACE_ALL)
    assert shocked_table["displaced"].to_numpy().tolist() == list(employment > 0)
    monkeypatch.setattr(
        data, "microsimulation", lambda reform=None: Microsimulation(situation=situation)
    )
    shocked = build_shocked_simulation(baseline, shocked_table, Y)
    return baseline, shocked


def _get(sim, variable):
    return np.asarray(sim.calculate(variable, Y).values)


# (a) single employee on 35k, renting -------------------------------------


def test_single_employee_displaced(monkeypatch):
    sit = _household({"a": _worker(35, employment_income=35_000)})
    base, shocked = _displace(sit, monkeypatch)

    # transition applied to a genuinely employed baseline worker
    assert _get(base, "employment_status").astype(str)[0] == "FT_EMPLOYED"
    assert _get(shocked, "employment_status").astype(str)[0] == "UNEMPLOYED"
    assert _get(shocked, "hours_worked")[0] == 0

    # baseline: tax (35,000 - 12,570) x 20% = 4,486; NI x 8% = 1,794.40
    assert _get(base, "income_tax")[0] == pytest.approx(4_486, abs=1)
    assert _get(base, "ni_employee")[0] == pytest.approx(1_794.40, abs=1)
    assert _get(base, "universal_credit")[0] == pytest.approx(0, abs=1)

    # displaced: no pay, no income tax, no employee NI
    assert _get(shocked, "employment_income")[0] == 0
    assert _get(shocked, "income_tax")[0] == pytest.approx(0, abs=0.01)
    assert _get(shocked, "national_insurance")[0] == pytest.approx(0, abs=0.01)

    # UC with no earnings = maximum amount = standard allowance + housing
    # element (rent 9,000 is under the North West LHA, so it is met in full)
    standard = _get(shocked, "uc_standard_allowance")[0]
    assert _get(shocked, "uc_housing_costs_element")[0] == pytest.approx(9_000, abs=1)
    assert _get(shocked, "universal_credit")[0] == pytest.approx(standard + 9_000, abs=1)

    # net income falls, but by much less than the 35k gross loss
    net_before = _get(base, "hbai_household_net_income")[0]
    net_after = _get(shocked, "hbai_household_net_income")[0]
    assert net_after < net_before
    assert net_before - net_after < 35_000
    # the take-home lost is pay net of tax and NI, offset by the UC gained
    # and the 150 Warm Home Discount a UC recipient becomes entitled to
    assert _get(shocked, "warm_home_discount")[0] == pytest.approx(150, abs=0.01)
    assert net_before - net_after == pytest.approx(
        (35_000 - 4_486 - 1_794.40) - _get(shocked, "universal_credit")[0] - 150, abs=1
    )


# (b) UC couple, two children, one earner on 18k, renting -----------------


def test_uc_family_earner_displaced(monkeypatch):
    sit = _household(
        {
            "a": _worker(35, employment_income=18_000),
            "b": _person(33),
            "c": _person(8),
            "d": _person(5),
        }
    )
    base, shocked = _displace(sit, monkeypatch)
    uc_max = _get(base, "uc_maximum_amount")[0]
    work_allowance = _get(base, "uc_work_allowance")[0]
    child_benefit = _get(shocked, "child_benefit")[0]

    # Baseline earned income for UC: 18,000 less tax and NI. Tax is
    # (18,000 - 12,570) x 20% = 1,086 less 252 marriage allowance from the
    # non-earning partner = 834; NI (18,000 - 12,570) x 8% = 434.40.
    net_earnings = 18_000 - 834 - 434.40
    assert _get(base, "income_tax")[0] == pytest.approx(834, abs=1)
    expected_base_uc = uc_max - 0.55 * (net_earnings - work_allowance)
    assert _get(base, "universal_credit")[0] == pytest.approx(expected_base_uc, abs=2)

    # Displaced: the taper deduction disappears, so the pre-cap award rises
    # to the maximum amount (+0.55 x 11,428 = +6,286)...
    pre_cap = _get(shocked, "universal_credit_pre_benefit_cap")[0]
    assert pre_cap == pytest.approx(uc_max, abs=1)
    assert pre_cap - _get(base, "universal_credit")[0] == pytest.approx(
        0.55 * (net_earnings - work_allowance), abs=2
    )

    # ...but with no earnings the benefit cap now applies (the baseline was
    # exempt through earnings), and it binds: UC + child benefit = 22,020.
    # The final rise is only about 988 a year. The reg. 82(1)(b) nine-month
    # grace period is not modelled in policyengine-uk, so the cap bites at
    # once.
    assert _get(base, "benefit_cap_reduction")[0] == pytest.approx(0, abs=0.01)
    assert _get(shocked, "benefit_cap_reduction")[0] == pytest.approx(
        uc_max + child_benefit - 22_020, abs=1
    )
    uc_after = _get(shocked, "universal_credit")[0]
    assert uc_after == pytest.approx(22_020 - child_benefit, abs=1)
    assert uc_after > _get(base, "universal_credit")[0]

    # household net income falls by less than the 18k gross
    drop = _get(base, "hbai_household_net_income")[0] - _get(
        shocked, "hbai_household_net_income"
    )[0]
    assert 0 < drop < 18_000


# (c) employee + self-employed: displacement keeps the self-employment -----


def test_mixed_earner_keeps_self_employment(monkeypatch):
    sit = _household(
        {"a": _worker(45, employment_income=20_000, self_employment_income=20_000)}
    )
    base, shocked = _displace(sit, monkeypatch)

    assert _get(shocked, "employment_income")[0] == 0
    assert _get(shocked, "self_employment_income")[0] == pytest.approx(20_000)

    # baseline tax (40,000 - 12,570) x 20% = 5,486; after, only the trade:
    # (20,000 - 12,570) x 20% = 1,486
    assert _get(base, "income_tax")[0] == pytest.approx(5_486, abs=1)
    assert _get(shocked, "income_tax")[0] == pytest.approx(1_486, abs=1)
    # employee NI (20,000 - 12,570) x 8% = 594.40 goes; Class 4 on the trade,
    # (20,000 - 12,570) x 6% = 445.80, stays
    assert _get(base, "ni_employee")[0] == pytest.approx(594.40, abs=1)
    assert _get(shocked, "ni_employee")[0] == pytest.approx(0, abs=0.01)
    assert _get(base, "ni_class_4")[0] == pytest.approx(445.80, abs=1)
    assert _get(shocked, "ni_class_4")[0] == pytest.approx(445.80, abs=1)

    # The transition also marks this person UNEMPLOYED with zero hours while
    # self-employed. That does not change the UC minimum income floor: in
    # policyengine-uk 3.0.1 uc_mif_applies depends on self-employment income
    # (and the work-related group), not on employment_status, so it applies
    # both before and after. UC earned income must not fall below the
    # person's own net trading income.
    assert _get(base, "uc_mif_applies")[0] and _get(shocked, "uc_mif_applies")[0]
    own_net_trade = 20_000 - 1_486 - 445.80
    assert _get(shocked, "uc_earned_income")[0] >= own_net_trade - _get(
        shocked, "uc_work_allowance"
    )[0] - 1


# (d) poverty flag crosses the absolute line ---------------------------------


def test_displacement_moves_household_into_absolute_poverty(monkeypatch):
    # The study's headline poverty measure is in_poverty_bhc (absolute line,
    # fixed across baseline and shock). A single-household simulation cannot
    # test relative poverty: its own median is the household itself.
    sit = _household({"a": _worker(35, employment_income=35_000)})
    base, shocked = _displace(sit, monkeypatch)
    line = _get(base, "poverty_threshold_bhc")[0]
    assert _get(shocked, "poverty_threshold_bhc")[0] == pytest.approx(line)

    before = _get(base, "equiv_hbai_household_net_income")[0]
    after = _get(shocked, "equiv_hbai_household_net_income")[0]
    assert before > line > after
    # equivalisation is 0.67 for a single adult, so equivalised income is
    # household net income / 0.67
    assert after == pytest.approx(_get(shocked, "hbai_household_net_income")[0] / 0.67, rel=1e-4)
    assert not _get(base, "in_poverty_bhc")[0]
    assert _get(shocked, "in_poverty_bhc")[0]
