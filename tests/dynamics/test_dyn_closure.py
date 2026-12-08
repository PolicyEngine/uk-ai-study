"""Unit tests for the firm-side closure (uk_ai_study/dynamics/closure.py)."""
import csv
import itertools
from pathlib import Path

import pytest

from statesim import engine
from uk_ai_study.dynamics.closure import (CASES, LINES, ClosureParams, account,
                                          dividend_factor)

#: round-4 central inputs (docs/referee/data/central_k4_2026-11-19.json, exposure)
SAVED, SURVIVOR = 53.42542699665354, 28.95218904838853
BASE_DIV = 95.87604901520503
GRID = (0.0, 0.1, 0.36, 0.5, 0.82, 1.0)
DATA = Path(__file__).resolve().parents[2] / "uk_ai_study" / "dynamics" / "data"


@pytest.mark.parametrize("pi,phi,payout,s", itertools.product((0.0, 0.5, 1.0), GRID, GRID, GRID))
def test_lines_sum_to_100_per_pound(pi, phi, payout, s):
    acc = account(SAVED, SURVIVOR, ClosureParams(pi=pi, phi=phi, payout=payout, uk_share=s))
    assert sum(acc[k] for k in LINES) == pytest.approx(SAVED)
    assert sum(acc["per_100"].values()) == pytest.approx(100.0)


def test_reproduces_round4_central_case():
    acc = account(SAVED, SURVIVOR)
    assert round(acc["profit"], 1) == 24.5
    assert round(acc["corporation_tax"], 1) == 6.1
    assert round(acc["uk_household_payout"], 1) == 4.6
    assert dividend_factor(acc, BASE_DIV) == pytest.approx(1.0478610890043243)


@pytest.mark.parametrize("saved,survivor", [(SAVED, SURVIVOR), (100.0, 40.0), (10.0, 0.0)])
def test_matches_statesim_engine_at_defaults(saved, survivor):
    acc, ref = account(saved, survivor), engine.closed_account(saved, survivor)
    for k in ("profit", "corporation_tax", "uk_household_payout"):
        assert acc[k] == pytest.approx(ref[k])


def test_defaults_match_statesim_constants():
    p = ClosureParams()
    assert (p.ct_rate, p.payout, p.uk_share) == (engine.CT_RATE, engine.PAYOUT, engine.UK_SHARE)
    assert (p.phi, p.pi, p.wage_shift) == (1.0, 0.0, 0.0)


def _series(field, key, values, **fixed):
    return [account(SAVED, SURVIVOR, ClosureParams(**{key: v}, **fixed))[field] for v in values]


def _increasing(xs):
    return all(b > a for a, b in zip(xs, xs[1:]))


def test_monotone_in_s():
    # UK-household dividends rise in s; the overseas/institutional residual falls
    # by the same amount; tax and profit do not move.
    uk = _series("uk_household_dividends", "uk_share", GRID)
    rest = _series("overseas_and_institutional", "uk_share", GRID)
    assert _increasing(uk) and _increasing(rest[::-1])
    assert len(set(round(x, 12) for x in _series("corporation_tax", "uk_share", GRID))) == 1


def test_monotone_in_phi():
    # Profit, tax and UK dividends rise in phi; leakage falls.
    for field in ("profit", "corporation_tax", "uk_household_dividends"):
        assert _increasing(_series(field, "phi", GRID))
    assert _increasing(_series("non_profit_leakage", "phi", GRID)[::-1])


def test_monotone_in_pi_and_corners():
    assert _increasing(_series("profit", "pi", GRID)[::-1])
    full = account(SAVED, SURVIVOR, ClosureParams(pi=1.0))
    assert full["profit"] == 0 and full["corporation_tax"] == 0
    assert full["price_pass_through"] == pytest.approx(SAVED - SURVIVOR)


def test_wage_shifting_is_memo_only():
    a = account(SAVED, SURVIVOR)
    b = account(SAVED, SURVIVOR, ClosureParams(wage_shift=0.49))
    assert all(a[k] == b[k] for k in LINES)
    assert a["memo_wage_shifting"] == 0
    assert b["memo_wage_shifting"] == pytest.approx(0.49 * b["corporation_tax"])


def test_survivor_cost_above_saving_gives_negative_profit_lines():
    acc = account(10.0, 12.0)
    assert acc["profit"] < 0 and acc["corporation_tax"] < 0
    assert sum(acc[k] for k in LINES) == pytest.approx(10.0)


def test_rejects_out_of_range_inputs():
    with pytest.raises(ValueError):
        ClosureParams(uk_share=1.2)
    with pytest.raises(ValueError):
        ClosureParams(pi=-0.1)
    with pytest.raises(ValueError):
        account(-1.0, 0.0)
    assert account(0.0, 0.0)["per_100"]["corporation_tax"] == 0.0


def test_cases_bracket_reference():
    acc = {k: account(SAVED, SURVIVOR, p) for k, p in CASES.items()}
    lo, ref, hi = acc["lower_bound"], acc["reference"], acc["upper_bound"]
    assert lo["uk_household_dividends"] < ref["uk_household_dividends"] < hi["uk_household_dividends"]
    assert lo["corporation_tax"] < ref["corporation_tax"] == pytest.approx(hi["corporation_tax"])
    # magnitudes recorded in docs/dynamics/closure.md
    assert round(lo["corporation_tax"], 1) == 3.1
    assert round(lo["uk_household_dividends"], 1) == 0.3
    assert round(hi["uk_household_dividends"], 1) == 7.5


def test_ownership_csv_sums_and_headline_shares():
    with open(DATA / "ownership_ons_quoted_2024.csv") as f:
        rows = {r["sector"]: r for r in csv.DictReader(f)}
    total = rows.pop("Total")
    assert sum(float(r["value_bn"]) for r in rows.values()) == pytest.approx(float(total["value_bn"]), abs=0.2)
    assert sum(float(r["share_pct"]) for r in rows.values()) == pytest.approx(100.0, abs=0.2)
    assert float(rows["Rest of the world"]["share_pct"]) == 58.8
    assert float(rows["Individuals"]["share_pct"]) == 11.6
    # the s range must start at or below the quoted-share floor for individuals
    assert 0.1 <= float(rows["Individuals"]["share_pct"]) / 100 <= 0.5
