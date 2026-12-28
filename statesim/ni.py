"""Class 1 National Insurance by pay period, for people out of work part of a year.

The model charges Class 1 NI on annual earnings (employee NI on a twelfth of
annual earnings each month, employer NI on the annual total). The law charges
it on the earnings of each earnings period (Social Security Contributions and
Benefits Act 1992, sections 8 and 9; Social Security (Contributions)
Regulations 2001, SI 2001/1004, regulations 2 and 3). The two agree for someone paid evenly all
year. For someone out of work s months and then paid at annual rate y they do
not: the law charges

    (12 - s)/12 * NI(y),        the model NI((12 - s)/12 * y),

and the first is usually larger, because the thresholds of the months without
pay are lost (for employees on high pay it can be smaller, because the lower
rate above the upper earnings limit then starts sooner). ``gap`` is the
difference, to be added to the government's balance; the employee part is
taken from household income.

Assumptions: monthly earnings periods and whole months out of work. Company
directors, who have an annual earnings period (regulation 8), are not separated.
Benefits need no change: the in-work award is simulated on a full year at the
new pay rate, so it already nets off NI at that rate. State pension age is set
at 66, although it rises to 67 between April 2026 and April 2028; only some
employees aged 66 are affected.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

STATE_PENSION_AGE = 66  # no employee NI from state pension age (SSCBA 1992, s.6(3))
UNDER_21 = 21           # zero employer rate up to the upper secondary threshold (s.9A)
BASES = ("period", "annual")


@dataclass(frozen=True)
class Rates:
    primary: float      # annual primary threshold
    upper: float        # annual upper earnings limit
    main: float
    additional: float
    secondary: float    # annual secondary threshold
    employer: float
    upper_secondary: float  # annual upper secondary threshold, under 21


@lru_cache(maxsize=None)
def rates(period: int) -> Rates:  # pragma: no cover - needs policyengine_uk
    """The model's own Class 1 parameters for tax year ``period``."""
    from policyengine_uk.system import system
    p = system.parameters.gov.hmrc.national_insurance.class_1(f"{period}-06-01")
    ee, er = p.employee_scale, p.employer_scale
    upper = float(ee.thresholds[2]) * 52
    return Rates(float(ee.thresholds[1]) * 52, upper, float(ee.rates[1]), float(ee.rates[2]),
                 float(er.thresholds[1]) * 52, float(er.rates[1]), upper)


def employee(pay, age, r: Rates) -> np.ndarray:
    pay = np.asarray(pay, float)
    ni = r.main * np.clip(np.minimum(pay, r.upper) - r.primary, 0, None) + r.additional * np.clip(pay - r.upper, 0, None)
    return np.where(np.asarray(age) >= STATE_PENSION_AGE, 0.0, ni)


def employer(pay, age, r: Rates) -> np.ndarray:
    free = np.where(np.asarray(age) < UNDER_21, r.upper_secondary, r.secondary)
    return r.employer * np.clip(np.asarray(pay, float) - free, 0, None)


def gap(pay_rate, months_out: int, age, r: Rates) -> tuple[np.ndarray, np.ndarray]:
    """(employee, employer) NI due by pay period less NI on annual pay."""
    k = (12 - months_out) / 12
    pay_rate = np.asarray(pay_rate, float)
    return tuple(k * f(pay_rate, age, r) - f(k * pay_rate, age, r) for f in (employee, employer))


def employer_saving(earnings, pay_rate, months_out: int, age, r: Rates, basis: str = "period") -> np.ndarray:
    """Employer NI no longer paid on someone out ``months_out`` months, then paid at ``pay_rate``."""
    k = (12 - months_out) / 12
    after = k * employer(pay_rate, age, r) if basis == "period" else employer(k * np.asarray(pay_rate, float), age, r)
    return employer(earnings, age, r) - after
