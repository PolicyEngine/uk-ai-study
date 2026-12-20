"""Constant-price conversion for path years."""

import pytest

from uk_ai_study.dynamics import paths as dp


def test_base_year_is_one_and_prices_rise():
    f = [dp.real_terms_factor(y) for y in dp.HORIZON]
    assert f[0] == 1.0
    assert all(a > b for a, b in zip(f[:6], f[1:6]))  # 2027 to 2032


def test_years_after_2032_use_the_prices_they_were_simulated_in():
    path = dp.linear_path()
    for t, y in enumerate(path.years):
        assert dp.real_terms_factor(y) == pytest.approx(dp.CPI[2027] / dp.CPI[path.simulation_period(t)])
