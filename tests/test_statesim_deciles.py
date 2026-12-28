"""Tests for statesim/deciles.py on made-up numbers (no Microcosm)."""
import numpy as np
import pytest

from statesim import deciles as d


def test_sums_give_ten_deciles_then_the_total():
    s = d.sums(np.array([1.0, 2.0, 3.0]), np.array([1.0, 10.0, 100.0]), np.array([1, 10, 10]))
    assert len(s) == len(d.GROUPS) == 11
    assert (s[0], s[9], s[10]) == (1.0, 320.0, 321.0) and not s[1:9].any()


def test_income_change_separates_households_that_lose_a_job():
    base, fac = np.array([100.0, 50.0]), np.array([0.5, 2.0])  # equivalised: 50 and 100
    gen = [(np.array([0.9, 1.0]), {"eq": np.array([51.0, 100.0])}),  # nobody loses a job; 2 of dividends
           (np.array([0.1, 0.0]), {"eq": np.array([30.0, 0.0])})]
    total, hit, p_hit = d.income_change(base, gen, fac)
    assert total == pytest.approx([0.9 * 2 - 0.1 * 40, 0.0])
    assert hit == pytest.approx([-4.0, 0.0]) and p_hit == pytest.approx([0.1, 0.0])


def test_households_without_a_factor_do_not_change():
    total, _, _ = d.income_change(np.array([0.0]), [(np.ones(1), {"eq": np.zeros(1)})], np.zeros(1))
    assert total == pytest.approx([0.0])
