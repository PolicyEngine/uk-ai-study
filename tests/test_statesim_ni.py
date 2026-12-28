"""Tests for statesim/ni.py: hand-computed people, no model needed."""
import numpy as np
import pytest

from statesim import ni

R = ni.Rates(primary=12_000, upper=48_000, main=0.08, additional=0.02, secondary=6_000, employer=0.15, upper_secondary=48_000)


def test_one_person_by_hand():
    # paid 36,000 a year, out 6 months: six pay slips of 3,000.
    # by month: employee 6 x 8% x (3,000 - 1,000) = 960; employer 6 x 15% x (3,000 - 500) = 2,250
    # on annual pay of 18,000: 8% x 6,000 = 480; 15% x 12,000 = 1,800
    ee, er = ni.gap(np.array([36_000.0]), 6, np.array([40]), R)
    assert (ee[0], er[0]) == pytest.approx((480, 450))
    # the employer no longer pays 15% x 30,000 = 4,500, less the 2,250 still paid
    assert ni.employer_saving(36_000.0, 36_000.0, 6, 40, R) == pytest.approx(2_250)
    assert ni.employer_saving(36_000.0, 36_000.0, 6, 40, R, "annual") == pytest.approx(2_700)


def test_no_gap_for_people_in_or_out_all_year():
    pay, age = np.array([4_000.0, 20_000, 60_000, 150_000]), np.array([30, 19, 50, 70])
    for s in (0, 12):
        for g in ni.gap(pay, s, age, R):
            assert g == pytest.approx(np.zeros(4), abs=1e-9)
    # employer NI has one rate above its threshold, so the law never charges less
    assert all((ni.gap(pay, s, age, R)[1] >= -1e-9).all() for s in (3, 6, 9))


def test_high_pay_reaches_the_upper_limit_sooner_by_month():
    # 150,000 a year for 6 months: by month 6 x (8% x 3,000 + 2% x 8,500) = 2,460;
    # on 75,000 a year 8% x 36,000 + 2% x 27,000 = 3,420
    assert ni.gap(150_000.0, 6, 40, R)[0] == pytest.approx(2_460 - 3_420)


def test_age_rules():
    assert ni.employee(30_000.0, 66, R) == 0
    assert ni.employer(30_000.0, 20, R) == 0
    assert ni.employer(50_000.0, 20, R) == pytest.approx(300)
