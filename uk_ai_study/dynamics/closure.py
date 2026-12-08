"""Firm-side closure: where the labour cost that employers save goes.

A static accounting split, not a model of firm behaviour. Each £1 of labour cost
saved by private employers is split into mutually exclusive lines that sum to
the saving:

1. ``survivor_uplift``: the survivor wage uplift those employers pay (with
   employer NI), as in round-4 ``statesim.results.closed_account``.
2. ``price_pass_through``: a share ``pi`` of the net saving ``N = saved -
   survivor`` passed to buyers as lower prices.
3. ``non_profit_leakage``: a share ``1 - phi`` of what is left, spent on the
   inputs that replace the labour (AI services, capital costs) or otherwise not
   reported as taxable UK profit.
4. ``corporation_tax``: ``ct_rate`` times profit ``P = phi * (1 - pi) * N``.
5. ``retained_profit``: post-tax profit not paid out, ``(1 - payout)(1 - t)P``.
6. ``uk_household_dividends``: the share ``s`` of the payout that reaches UK
   households as taxable dividends, ``s * payout * (1 - t)P``.
7. ``overseas_and_institutional``: the remaining payout, to overseas owners and
   UK institutions (pension funds, insurers, other financial institutions)
   whose returns the household simulation does not tax in-year.

There is no reinvestment-to-wage-growth channel: that is general equilibrium
and belongs to OG-UK (Paper B). An optional memo line, ``memo_wage_shifting``,
records the part of corporation tax that workers might bear through lower
wages (Arulampalam, Devereux and Maffini 2012); it sits outside the sum and is
never fed back into survivor wages, because the workers' share of the rent is
already the survivor uplift.

Input definition. In round 4 ``labour_cost_saved`` is the expected first-year
labour cost saved by *private* employers only, and it includes pay, employer NI
and employer pension contributions (``statesim/results.py``), not wages plus NI
alone. ``survivor_cost`` is the survivor uplift those employers pay, with
employer NI. Both are finite non-negative scalars in £ (any unit, as long as
they share it). The caller must pass private-employer amounts only: public
employers' savings cannot become company profit (round-4 ``opencap`` runs use
``universe: all`` and must not be fed in unfiltered).

Sources and ranges for every parameter: ``docs/dynamics/closure.md``.
"""
from __future__ import annotations

import math
import numbers
from dataclasses import asdict, dataclass, replace

#: Line order of the account; these lines sum to ``labour_cost_saved``.
LINES = (
    "survivor_uplift",
    "price_pass_through",
    "non_profit_leakage",
    "corporation_tax",
    "retained_profit",
    "uk_household_dividends",
    "overseas_and_institutional",
)


@dataclass(frozen=True)
class ClosureParams:
    """Closure parameters. Defaults reproduce round 4 (``statesim.engine``).

    ct_rate: UK main rate of corporation tax from April 2023 (25%).
    payout: share of post-tax profit paid out [choice, round 4]; constructed
        ONS average range 0.36-0.82.
    uk_share: share ``s`` of the payout reaching UK households as taxable
        dividends [choice, round 4]; range 0.1-0.5. ONS direct household
        holdings of quoted shares are 11.6%; the lower end is set at 0.1.
    phi: share of the post-pass-through net saving that becomes taxable profit.
    pi: price pass-through share of the net saving; corners 0 and 1.
    wage_shift: share of corporation tax borne by workers (memo only).
    """

    ct_rate: float = 0.25
    payout: float = 0.5
    uk_share: float = 0.5
    phi: float = 1.0
    pi: float = 0.0
    wage_shift: float = 0.0

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must lie in [0, 1], got {value}")

    def with_(self, **kwargs) -> "ClosureParams":
        """Copy with some parameters changed."""
        return replace(self, **kwargs)


#: ONS sector accounts, private non-financial corporations, £m, current prices
#: (fetched from the ONS time-series API, December 2026). RVFT dividends paid
#: (D.421 use), ROAZ distributed income received (D.42 resource), RPLA taxes on
#: income (D.51) -- UKEA, seasonally adjusted, release 30 Sep 2026; FACU net
#: operating surplus (B.2n), Blue Book, release 30 Oct 2026.
PNFC_SERIES = {
    "year": (2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025),
    "RVFT": (178870, 160057, 173699, 199662, 198793, 170313, 210223, 198752, 207098, 229921, 188835),
    "ROAZ": (52664, 54665, 48733, 66634, 121355, 63795, 67237, 99140, 128486, 137082, 109450),
    "FACU": (211431, 205525, 215274, 219156, 227304, 213504, 230574, 263970, 292118, 275868, 265498),
    "RPLA": (38164, 41746, 43787, 45536, 42874, 43396, 55393, 68572, 75413, 79929, 84187),
}


def constructed_payout(series: dict = PNFC_SERIES) -> dict:
    """Constructed average payout by year: (RVFT - ROAZ) / (FACU - RPLA).

    An author's construction, not a published ratio (docs/dynamics/closure.md).
    """
    return {y: (pd - rc) / (nos - tx) for y, pd, rc, nos, tx in
            zip(series["year"], series["RVFT"], series["ROAZ"], series["FACU"], series["RPLA"])}


#: Named parameter sets (docs/dynamics/closure.md, "Cases"). Lower and upper
#: are bounds on UK-household dividends that compound extremes, not scenarios;
#: payout bounds are the min and max of ``constructed_payout()``, rounded. Price pass-through is a
#: separate axis, applied to the reference case.
CASES = {
    "lower_bound": ClosureParams(phi=0.5, payout=0.36, uk_share=0.1),
    "reference": ClosureParams(),
    "upper_bound": ClosureParams(phi=1.0, payout=0.82, uk_share=0.5),
    "reference_pi_mid": ClosureParams(pi=0.5),
    "reference_pi_full": ClosureParams(pi=1.0),
}


def account(labour_cost_saved: float, survivor_cost: float,
            params: ClosureParams | None = None) -> dict:
    """Accounting split of the labour cost saved by private employers.

    Returns a dict with the seven ``LINES`` (same unit as the inputs), their
    shares of ``labour_cost_saved`` per £100 under ``"per_100"``, the round-4
    keys ``profit``, ``corporation_tax`` and ``uk_household_payout`` (equal to
    ``uk_household_dividends``), the memo ``memo_wage_shifting`` and the flag
    ``net_saving_negative``.

    Inputs are finite non-negative scalars. If survivors cost more than the
    saving, the net saving is negative and every line except the survivor
    uplift turns negative in proportion: price pass-through becomes a price
    rise, leakage and profit turn negative, corporation tax falls (no
    loss-relief timing), and ``dividend_factor`` drops below 1. The lines still
    sum to the saving; the caller decides how to treat that case.
    """
    p = params or ClosureParams()
    for name, value in (("labour_cost_saved", labour_cost_saved), ("survivor_cost", survivor_cost)):
        if not isinstance(value, numbers.Real) or not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a finite non-negative scalar, got {value!r}")
    net = labour_cost_saved - survivor_cost
    price = p.pi * net
    leakage = (1.0 - p.phi) * (1.0 - p.pi) * net
    profit = p.phi * (1.0 - p.pi) * net
    tax = p.ct_rate * profit
    post_tax = profit - tax
    paid_out = p.payout * post_tax
    uk = p.uk_share * paid_out
    lines = {
        "survivor_uplift": survivor_cost,
        "price_pass_through": price,
        "non_profit_leakage": leakage,
        "corporation_tax": tax,
        "retained_profit": post_tax - paid_out,
        "uk_household_dividends": uk,
        "overseas_and_institutional": paid_out - uk,
    }
    # per_100 is undefined when nothing is saved; NaN rather than a silent zero
    per_100 = ({k: 100.0 * v / labour_cost_saved for k, v in lines.items()}
               if labour_cost_saved > 0 else {k: math.nan for k in lines})
    return {
        **lines,
        "per_100": per_100,
        "labour_cost_saved": labour_cost_saved,
        "net_saving": net,
        "profit": profit,
        "uk_household_payout": uk,
        "memo_wage_shifting": p.wage_shift * tax,
        "net_saving_negative": net < 0,
        "params": asdict(p),
    }


def dividend_factor(acc: dict, baseline_dividends: float) -> float:
    """Multiplier on baseline person-level ``dividend_income`` (round-4 rule).

    The UK-household line is allocated pro rata to baseline taxable dividends,
    so every recipient's dividends scale by the same factor
    (docs/dynamics/closure.md, "Allocation across households").
    """
    if baseline_dividends <= 0:
        raise ValueError("baseline_dividends must be positive")
    return 1.0 + acc["uk_household_dividends"] / baseline_dividends
