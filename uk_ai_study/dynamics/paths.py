"""Scenario and macro paths by year for the multi-year cohort engine (item B).

The engine takes the macro path as an input (PLAN.md, "Where this lives"): the
share of BASELINE employees displaced in each year, the survivor wage uplift
and the capital-return increase. Nothing here is estimated; every default is
either a round-4 convention [repo] or an author's choice [choice], recorded in
docs/dynamics/engine.md.

Conventions
- Year index t = 0 .. 9 is tax year 2027-28 .. 2036-37 (PolicyEngine period
  2027 .. 2036). A cohort is displaced at the start of its tax year, as in
  statesim, so year t holds cohorts at lags 0 .. t.
- Cumulative displacement C_t includes year t's cohort.
- Survivor uplift and capital-return increase phase in with cumulative
  displacement: x_t = x_full * C_t / FULL_RATE (0.26 points of uplift a year
  on the linear path).
- policyengine-uk projects the Microcosm 2024 dataset only to 2032
  (``PROJECTION_END_YEAR`` in policyengine_uk/data/economic_assumptions.py);
  later years run at period 2032 with their own cohort composition and are
  labelled "projection at constant 2032 policy and prices"
  (docs/dynamics/GATES.md, step 0).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

#: tax years 2027-28 .. 2036-37, by the calendar year they start in
HORIZON = tuple(range(2027, 2037))
#: JR16 central: 7% of baseline employees displaced in total [repo]
FULL_RATE = 0.07
#: JR16 central survivor uplift at full displacement [repo]
FULL_UPLIFT = 0.026
#: open-capital return increase at full displacement (+0.4pt on 1.005%) [repo]
FULL_CAPITAL_RETURN_INCREASE = 0.004
#: last year policyengine-uk 2.174.1 projects its dataset to [repo, read in code]
DATA_PROJECTION_END_YEAR = 2032
#: CPI index by simulation period: policyengine-uk 2.174.1, unchanged in 3.0.1,
#: gov.economic_assumptions.indices.obr.consumer_price_index, read 2026-12-11.
#: Stops at the last data year, because later years run at period 2032.
CPI = {2027: 1.71697, 2028: 1.75303, 2029: 1.78984, 2030: 1.82582, 2031: 1.86234, 2032: 1.89959}
#: headline window: years 1-5 sit inside the OBR forecast; 6-10 are projection
HEADLINE_YEARS = 5
#: front-loaded logistic sensitivity [choice; Fable 5.2 review: slope 0.7-0.8]
LOGISTIC_MIDPOINT, LOGISTIC_SLOPE = 3.0, 0.75


@dataclass(frozen=True)
class ScenarioPath:
    """Annual displacement shares and the macro path they imply."""

    name: str
    displacement: tuple[float, ...]
    years: tuple[int, ...] = HORIZON
    full_rate: float = FULL_RATE
    full_uplift: float = FULL_UPLIFT
    full_capital_return_increase: float = FULL_CAPITAL_RETURN_INCREASE
    cumulative: tuple[float, ...] = field(init=False)

    def __post_init__(self):
        if len(self.displacement) != len(self.years):
            raise ValueError("one displacement share per year")
        if any(d < 0 for d in self.displacement):
            raise ValueError("displacement shares must be non-negative")
        cum, total = [], 0.0
        for d in self.displacement:
            total += d
            cum.append(total)
        if total > 1:
            raise ValueError("cumulative displacement exceeds all employees")
        object.__setattr__(self, "cumulative", tuple(cum))

    def __len__(self) -> int:
        return len(self.years)

    def phase(self, t: int) -> float:
        """Cumulative displacement in year t as a share of the full 7%."""
        return self.cumulative[t] / self.full_rate

    def survivor_uplift(self, t: int) -> float:
        return self.full_uplift * self.phase(t)

    def capital_return_increase(self, t: int) -> float:
        """Used only by the open-capital variant; central uses item E's account."""
        return self.full_capital_return_increase * self.phase(t)

    def simulation_period(self, t: int) -> int:
        return min(self.years[t], DATA_PROJECTION_END_YEAR)

    def is_projection(self, t: int) -> bool:
        """Outside the headline window (years 6-10) or past the data projection."""
        return t >= HEADLINE_YEARS or self.years[t] > DATA_PROJECTION_END_YEAR

    def table(self) -> list[dict]:
        return [{"year": y, "t": t, "displacement": self.displacement[t], "cumulative": self.cumulative[t],
                 "survivor_uplift": self.survivor_uplift(t),
                 "capital_return_increase": self.capital_return_increase(t),
                 "simulation_period": self.simulation_period(t), "projection": self.is_projection(t)}
                for t, y in enumerate(self.years)]


def real_terms_factor(year: int, base: int = 2027) -> float:
    """Multiplier from the prices a path year was simulated in to ``base`` prices.

    Path years after 2032 are simulated at 2032 policy and prices, so they use
    the 2032 index and not their own year's.
    """
    return CPI[base] / CPI[min(year, DATA_PROJECTION_END_YEAR)]


def linear_path(annual: float = FULL_RATE / len(HORIZON), years: tuple[int, ...] = HORIZON) -> ScenarioPath:
    """Central path: the same share of baseline employees every year (0.7%)."""
    return ScenarioPath("linear", tuple(annual for _ in years), years)


def logistic_path(total: float = FULL_RATE, midpoint: float = LOGISTIC_MIDPOINT,
                  slope: float = LOGISTIC_SLOPE, years: tuple[int, ...] = HORIZON) -> ScenarioPath:
    """Front-loaded adoption with the same cumulative total.

    C_k = total * (L(k) - L(0)) / (L(n) - L(0)) at the end of year k = 1..n,
    with L the logistic curve of the given midpoint (years) and slope (1/yr).
    """
    n = len(years)
    lg = lambda x: 1.0 / (1.0 + math.exp(-slope * (x - midpoint)))  # noqa: E731
    cum = [total * (lg(k) - lg(0)) / (lg(n) - lg(0)) for k in range(1, n + 1)]
    ann = [cum[0]] + [cum[k] - cum[k - 1] for k in range(1, n)]
    return ScenarioPath("logistic", tuple(ann), years)


def single_cohort_path(rate: float = FULL_RATE, years: tuple[int, ...] = HORIZON[:1]) -> ScenarioPath:
    """One cohort in the first year (the year-1 reproduction of statesim's 7%)."""
    return ScenarioPath("single_cohort", (rate,) + tuple(0.0 for _ in years[1:]), years)


#: change in employment that UK firms expect from AI over the next three years:
#: a fall of 1.36% (Yotzov et al. 2026, table 4; Bank of England Decision Maker Panel)
SURVEY_JOB_LOSS, SURVEY_YEARS = 0.0136, 3


def survey_path(years: tuple[int, ...] = HORIZON) -> ScenarioPath:
    """What UK firms expect: ``SURVEY_JOB_LOSS`` spread evenly over three years.
    Every later year keeps the same pace, which is our extrapolation."""
    return ScenarioPath("survey", tuple(SURVEY_JOB_LOSS / SURVEY_YEARS for _ in years), years)


PATHS = {"survey": survey_path, "linear": linear_path, "logistic": logistic_path, "single_cohort": single_cohort_path}
