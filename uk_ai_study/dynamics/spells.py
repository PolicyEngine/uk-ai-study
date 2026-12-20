"""Item C: job spells, re-employment and exits to inactivity for displaced workers.

What a displaced worker is doing ``m`` months after losing their job:

* ``out``: still unemployed, in a spell with a piecewise-constant monthly
  exit hazard (0-6, 6-12, 12+ months). The hazards are fitted exactly to the
  stock of unemployment by elapsed duration in ONS UNEM01 (2025 average),
  read as a steady state, as in round 4 (statesim.engine.SPELL_WEIGHTS,
  docs/referee/phase2-calibration.md), now also by age band.
* ``reemployed``: left unemployment for a job (absorbing: repeat job loss is
  outside this module).
* ``inactive``: left unemployment for economic inactivity.

A share ``immediate_share`` (j, default 0) of the displaced is re-employed at
lag 0 (job-to-job moves, notice periods) at the usual re-employment pay; the
rest follow the hazards. j = 0 reproduces every earlier result exactly.

UNEM01 exits include exits to inactivity. A share ``inactive_share`` of
unemployment exits goes to inactivity. The default (about 0.25 in 2025,
``derived_inactive_share``) makes the model's job-finding flow out of the
unemployed stock match the ONS X02 U->E hazard; the raw X02 share (about 0.41)
is the upper end of the range and 0 is the round-4 reading. People in
inactivity flow back to employment, and to unemployment at duration zero, at
the X02 hazards for the whole inactive stock.

See docs/dynamics/spells.md for sources, choices and checks. Pure numpy; the
fits read only the committed CSV extracts.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from math import exp, log
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent / "data"
UNEM01_CSV = DATA / "unem01_duration_stocks.csv"
X02_CSV = DATA / "x02_unemployment_flows.csv"
RED02_CSV = DATA / "red02_reemployment_rates.csv"

#: round-4 monthly exit hazards for 0-6, 6-12 and 12+ months (all aged 16+,
#: UNEM01 2025 average), statesim at e0f6522 / phase2-calibration.md
ROUND4_HAZARDS = (0.206, 0.192, 0.068)
#: UNEM01 stock shares behind ROUND4_HAZARDS: <6, 6-12, 12-24, 24+ months
ROUND4_SHARES = (0.591, 0.178, 0.129, 0.102)

#: age bands with their own hazards. 16-17 is pooled with 18-24: its 24+
#: month cell is suppressed in 9 of the 12 periods of 2025 and a two-year band
#: breaks the steady-state reading (people age out of it).
AGE_BANDS = ("all", "16-24", "25-49", "50+")
#: central window: the 12 rolling three-month UNEM01 periods labelled 2025
#: (Nov-Jan 2025 .. Oct-Dec 2025) and the four X02 calendar quarters of 2025.
#: 'latest' = the latest 12 UNEM01 periods and the latest four X02 quarters.
CALIBRATION_YEAR = "2025"

#: re-employment pay penalty, flat (Upward and Wright 2019); range 0-0.20
DEFAULT_PENALTY = 0.10
PENALTY_RANGE = (0.0, 0.20)
#: hazard-scaling sensitivity range (all hazards times k)
HAZARD_SCALE_RANGE = (0.5, 1.0)
#: upper bound of the off-by-default never-return sensitivity (share of cohort)
NEVER_RETURN_MAX = 0.05

#: Upward and Wright (2019), accepted manuscript Table 7 col. 2: matched
#: (PSM) effect of displacement on monthly pay of the re-employed, by years
#: since displacement. Upper bin edges in years and the loss in each bin.
UPWARD_WRIGHT_REEMPLOYED_PAY = ((1, 0.106), (3, 0.145), (5, 0.119), (7, 0.112), (10, 0.101))

#: Upward and Wright (2019), accepted manuscript, effect of displacement on
#: monthly pay including zeros (col. 1); Table 4's caption gives the denominator
#: as the treated's total income last month at r = 0 (not pay; GATES.md open point), by window of years since displacement: (lo, hi, estimate, s.e.).
#: Table 7: propensity-score matched; Table 4: fixed effects (unmatched);
#: Table D.2 col. 6: matched, control group restricted to employer stayers.
UPWARD_WRIGHT_PAY_INCL_ZEROS = {
    "psm_table7": ((0, 1, -0.367, 0.028), (1, 3, -0.230, 0.027), (3, 5, -0.179, 0.032),
                   (5, 7, -0.172, 0.036), (7, 10, -0.120, 0.051)),
    "fe_table4": ((0, 1, -0.382, 0.027), (1, 3, -0.259, 0.025), (3, 5, -0.219, 0.030),
                  (5, 7, -0.224, 0.031), (7, 10, -0.169, 0.042)),
    "psm_stayer_control_tableD2": ((0, 1, -0.399, 0.032), (1, 3, -0.322, 0.032), (3, 5, -0.337, 0.040),
                                   (5, 7, -0.382, 0.047), (7, 10, -0.374, 0.067)),
}

#: Windows for the all-ages LFS re-employment rate (``lfs_reemployment_rate``):
#: "uw" is every quarter of the ONS series inside Upward and Wright's BHPS
#: sample (1991-2007), used in gate UW; "latest" is the last 16 published
#: quarters, used for projections. ONS dropped the series after Q1 2018.
LFS_RATE_WINDOWS = {"uw": ((1997, 1), (2007, 4)), "latest": ((2014, 2), (2018, 1))}

#: The same rate for people aged OVER 41 only, September-August years (HC Deb
#: 30 October 2003 vol 412 cc351-2W). Until 11 December 2026 this was applied
#: to all ages by mistake. Kept for the record; nothing uses it as an input.
LFS_REEMPLOYMENT_RATE_OVER41 = {"1998-99": 0.387, "1999-00": 0.363, "2000-01": 0.418,
                         "2001-02": 0.406, "2002-03": 0.403}

_DT = 0.1  # months per integration step
_HORIZON = 240  # months


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------


def _read(path: Path) -> list[dict]:
    with open(path, newline="") as fh:
        return list(csv.DictReader(line for line in fh if not line.startswith("#")))


def _f(x: str) -> float:
    return float(x) if x not in ("", None) else float("nan")


@lru_cache(maxsize=None)
def _unem01_window(window: str = CALIBRATION_YEAR) -> dict:
    """Mean levels (<6, 6-12, >12, >24) over the 12 periods of ``window``, by source band."""
    allrows = _read(UNEM01_CSV)
    out: dict = {}
    for band in {r["band"] for r in allrows}:
        sel = [r for r in allrows if r["band"] == band]
        sel = sel[-12:] if window == "latest" else [r for r in sel if r["period"].endswith(window)]
        if len(sel) != 12:
            raise ValueError(f"{band}: expected 12 periods in {window}, found {len(sel)}")
        arr = np.array([[_f(r[k]) for k in ("lt6", "m6_12", "gt12", "gt24")] for r in sel])
        out[band] = arr.mean(axis=0)  # nan where any period is suppressed
    return out


def _levels(age_band: str, window: str = CALIBRATION_YEAR) -> np.ndarray:
    lv = _unem01_window(window)
    if age_band == "all":
        return lv["16+"]
    if age_band in ("25-49", "50+"):
        return lv[age_band]
    if age_band == "16-24":
        # residual of the 16+ total: the 16-17 24+ cell is suppressed, and the
        # residual keeps the bands adding up to the 16+ total exactly
        return lv["16+"] - lv["25-49"] - lv["50+"]
    raise KeyError(age_band)


def stock_shares(age_band: str = "all", window: str = CALIBRATION_YEAR) -> np.ndarray:
    """UNEM01 stock shares <6, 6-12, 12-24, 24+ months for ``age_band``."""
    lt6, m612, gt12, gt24 = _levels(normalise_band(age_band), window)
    v = np.array([lt6, m612, gt12 - gt24, gt24])
    return v / v.sum()


@lru_cache(maxsize=None)
def x02_split(window: str = CALIBRATION_YEAR) -> dict:
    """Mean X02 quarterly hazards (%) over the four quarters of ``window``.

    ``inactive_share`` = U->I / (U->E + U->I): the raw share of unemployment
    exits that go to inactivity (people aged 16-64, all unemployed).
    """
    rows = _read(X02_CSV)
    rows = rows[-4:] if window == "latest" else [r for r in rows if r["quarter"].endswith(window)]
    if len(rows) != 4:
        raise ValueError(f"expected 4 X02 quarters in {window}, found {len(rows)}")
    m = {k: float(np.mean([_f(r[k]) for r in rows])) for k in
         ("h_u_still", "h_u_to_e", "h_u_to_i", "h_i_to_e", "h_i_to_u")}
    m["inactive_share"] = m["h_u_to_i"] / (m["h_u_to_e"] + m["h_u_to_i"])
    return m


# --------------------------------------------------------------------------
# hazards
# --------------------------------------------------------------------------


def normalise_band(age_band) -> str:
    """Map an age (number) or a label to one of AGE_BANDS."""
    if isinstance(age_band, (int, float, np.integer, np.floating)):
        a = float(age_band)
        if a < 16:
            raise ValueError("age below 16")
        return "16-24" if a < 25 else "25-49" if a < 50 else "50+"
    s = str(age_band).strip()
    if s in ("16-17", "18-24"):
        return "16-24"
    if s in ("16+", "all", "All"):
        return "all"
    if s not in AGE_BANDS:
        raise KeyError(f"unknown age band {age_band!r}; use one of {AGE_BANDS} or an age")
    return s


def _stock_integrals(h) -> np.ndarray:
    """Integrals of the survival function over 0-6, 6-12, 12-24 and 24+ months."""
    h1, h2, h3 = h
    s6 = exp(-6 * h1)
    s12 = s6 * exp(-6 * h2)
    s24 = s12 * exp(-12 * h3)
    return np.array([(1 - s6) / h1, s6 * (1 - exp(-6 * h2)) / h2,
                     s12 * (1 - exp(-12 * h3)) / h3, s24 / h3])


def implied_shares(h) -> np.ndarray:
    """Steady-state stock shares by elapsed duration implied by hazards ``h``.

    With constant inflow, the stock's elapsed-duration density is proportional
    to the inflow survival function S(t), so shares are integrals of S.
    """
    v = _stock_integrals(h)
    return v / v.sum()


def fit_hazards(shares) -> tuple:
    """Exact piecewise-constant hazards (0-6, 6-12, 12+) matching four stock shares.

    The 24+ / 12-24 ratio pins h3 in closed form; h1 and h2 then solve the <6
    and 6-12 shares by Newton's method (residual below 1e-12, else an error).
    The fit is just-identified, so individual hazards are reduced-form.
    """
    a, b, c, d = (float(x) for x in shares)
    if min(a, b, c, d) <= 0 or abs(a + b + c + d - 1) > 1e-9:
        raise ValueError("shares must be positive and sum to one")
    q = d / c  # = exp(-12 h3) / (1 - exp(-12 h3))
    h3 = -log(q / (1 + q)) / 12

    def resid(x):
        v = implied_shares((x[0], x[1], h3))
        return np.array([v[0] - a, v[1] - b])

    x = np.array([0.2, 0.2])
    for _ in range(100):
        r = resid(x)
        if np.abs(r).max() < 1e-12:
            break
        eps = 1e-7
        jac = np.column_stack([(resid(x + eps * np.eye(2)[j]) - r) / eps for j in range(2)])
        step = np.linalg.solve(jac, r)
        lam = 1.0
        while (x - lam * step).min() <= 0:
            lam /= 2
        x = x - lam * step
    if np.abs(resid(x)).max() > 1e-10:
        raise RuntimeError(f"hazard fit did not converge for shares {shares}")
    return (float(x[0]), float(x[1]), float(h3))


@lru_cache(maxsize=None)
def hazards(age_band: str = "all", window: str = CALIBRATION_YEAR) -> tuple:
    """Fitted monthly exit hazards (0-6, 6-12, 12+ months) for ``age_band``."""
    return fit_hazards(tuple(stock_shares(age_band, window)))


def stock_quarterly_exit(age_band: str = "all", window: str = CALIBRATION_YEAR) -> float:
    """Share of the steady-state UNEM01 stock that leaves unemployment within 3 months.

    1 - (integral of S from 3 to infinity) / (integral of S from 0 to infinity);
    comparable to 1 - X02 'still in unemployment' (X02 covers ages 16-64).
    """
    h1, h2, h3 = hazards(normalise_band(age_band), window)
    return float(((1 - exp(-3 * h1)) / h1) / _stock_integrals((h1, h2, h3)).sum())


def derived_inactive_share(window: str = CALIBRATION_YEAR) -> float:
    """Default share of unemployment exits that go to inactivity (about 0.25 in 2025).

    Chosen so that the job-finding flow out of the UNEM01 steady-state stock
    equals the X02 U->E hazard, the better-measured flow:
    1 - (X02 U->E) / (UNEM01-implied quarterly exit). X02's excess total exit
    over the UNEM01 figure (49.1% vs 38.4% a quarter in 2025) is read as
    spurious U->I transitions from misclassification (Gomes 2009, Bank of
    England WP 367, p.8). The I->U return rate is still used at face value.
    """
    x = x02_split(window)
    return float(1 - (x["h_u_to_e"] / 100) / stock_quarterly_exit("all", window))


def _survival(t, h):
    h1, h2, h3 = h
    t = np.asarray(t, float)
    return np.where(t < 6, np.exp(-h1 * t),
                    np.where(t < 12, np.exp(-6 * h1 - h2 * (t - 6)),
                             np.exp(-6 * h1 - 6 * h2 - h3 * (t - 12))))


# --------------------------------------------------------------------------
# state probabilities
# --------------------------------------------------------------------------


def _monthly_rate(quarterly_pct: float) -> float:
    """Constant monthly rate with the given quarterly transition probability."""
    return -log(1 - quarterly_pct / 100) / 3


@lru_cache(maxsize=None)
def _path(band: str, window: str, hazard_scale: float, inactive_share: float,
          inactive_returns: bool) -> np.ndarray:
    """State shares (out, re-employed, inactive) on a 0.1-month grid; cohort displaced at t = 0.

    Unemployed mass is tracked by elapsed duration (step _DT) with exact
    within-step exit probabilities; exits split into employment and
    inactivity; inactivity returns to employment and to unemployment (at
    duration zero) at the X02 whole-inactive-stock rates.
    """
    h = np.array(hazards(band, window)) * hazard_scale
    n = int(round(_HORIZON / _DT))
    dur = np.arange(n + 1) * _DT
    rate = np.where(dur < 6 - 1e-9, h[0], np.where(dur < 12 - 1e-9, h[1], h[2]))
    p_exit = 1 - np.exp(-rate * _DT)
    if inactive_returns and inactive_share > 0:
        x = x02_split(window)
        # joint monthly leaving rate from the combined quarterly probability,
        # split in proportion to the two flows
        r_leave = _monthly_rate(x["h_i_to_e"] + x["h_i_to_u"])
        r_ie = r_leave * x["h_i_to_e"] / (x["h_i_to_e"] + x["h_i_to_u"])
        r_iu = r_leave - r_ie
    else:
        r_ie = r_iu = 0.0
    p_i_leave = 1 - exp(-(r_ie + r_iu) * _DT)
    frac_ie = r_ie / (r_ie + r_iu) if r_ie + r_iu > 0 else 0.0

    u = np.zeros(n + 1)
    u[0] = 1.0
    e = i = 0.0
    out = np.empty((n + 1, 3))
    out[0] = (1.0, 0.0, 0.0)
    for k in range(1, n + 1):
        exits = u * p_exit
        total_exit = exits.sum()
        i_leave = i * p_i_leave
        u = np.concatenate(([i_leave * (1 - frac_ie)], (u - exits)[:-1]))
        e += total_exit * (1 - inactive_share) + i_leave * frac_ie
        i += total_exit * inactive_share - i_leave
        out[k] = (u.sum(), e, i)
    out.setflags(write=False)
    return out


def state_probabilities(age_band="all", lag_months=0.0, *, hazard_scale: float = 1.0,
                        inactive_share: float | None = None, inactive_returns: bool = True,
                        never_return: float = 0.0, immediate_share: float = 0.0,
                        window: str = CALIBRATION_YEAR) -> dict:
    """P(out), P(re-employed), P(inactive) ``lag_months`` after displacement.

    ``age_band``: a scalar: one of AGE_BANDS, '16-17'/'18-24' (pooled into 16-24),
    or an age (call once per band for arrays of people).
    ``lag_months``: scalar or array in [0, 240]; linear interpolation on a 0.1-month grid.
    ``hazard_scale``: multiplies every exit hazard (sensitivity range 0.5-1).
    ``inactive_share``: share of unemployment exits to inactivity. None means
    ``derived_inactive_share(window)`` (about 0.25); 0 reproduces the round-4
    reading (every exit is a job); the raw X02 share (about 0.41) is the top of the range.
    ``inactive_returns``: inactivity flows back at X02 rates (False: absorbing, a stress case).
    ``never_return``: off by default; share of the cohort (0-0.05) whose
    unemployment exits all go to permanent inactivity (years 6-10 projection band only).
    ``immediate_share``: share j of the cohort re-employed at lag 0 (job-to-job
    moves, notice periods), applied last, after ``never_return``:
    P = (1 - j) P_hazards + j (0, 1, 0). 0 (the default) skips the step, so
    earlier results are reproduced exactly.
    ``window``: '2025' (central) or 'latest' (latest 12 UNEM01 periods, four X02 quarters).
    Returns floats for a scalar lag, arrays otherwise; the three sum to one.
    """
    s = derived_inactive_share(window) if inactive_share is None else float(inactive_share)
    if not 0 <= s <= 1:
        raise ValueError("inactive_share must lie in [0, 1]")
    if hazard_scale <= 0:
        raise ValueError("hazard_scale must be positive")
    if not 0 <= never_return <= NEVER_RETURN_MAX:
        raise ValueError(f"never_return must lie in [0, {NEVER_RETURN_MAX}]")
    j = float(immediate_share)
    if not 0 <= j < 1:
        raise ValueError("immediate_share must lie in [0, 1)")
    lag = np.asarray(lag_months, float)
    if (lag < 0).any() or (lag > _HORIZON).any():
        raise ValueError(f"lag_months must lie in [0, {_HORIZON}]")
    band = normalise_band(age_band)
    hs = round(float(hazard_scale), 9)
    path = _path(band, window, hs, round(s, 12), bool(inactive_returns))
    if never_return > 0:
        path = (1 - never_return) * path + never_return * _path(band, window, hs, 1.0, False)
    grid = np.arange(path.shape[0], dtype=float) * _DT
    res = {k: np.interp(lag, grid, path[:, c]) for c, k in enumerate(("out", "reemployed", "inactive"))}
    if j:  # skipped at j = 0, so earlier results are unchanged bit for bit
        res = {"out": (1 - j) * res["out"], "reemployed": j + (1 - j) * res["reemployed"],
               "inactive": (1 - j) * res["inactive"]}
    if lag.ndim == 0:
        return {k: float(v) for k, v in res.items()}
    return res


def _grid(start_month: float, end_month: float) -> np.ndarray:
    if end_month <= start_month:
        raise ValueError("end_month must exceed start_month")
    return np.linspace(start_month, end_month, max(int(round((end_month - start_month) / _DT)), 1) + 1)


def expected_months(age_band="all", start_month: float = 0.0, end_month: float = 12.0, **kw) -> dict:
    """Expected months out / re-employed / inactive between two lags (trapezoid on the 0.1-month grid)."""
    t = _grid(start_month, end_month)
    p = state_probabilities(age_band, t, **kw)
    return {k: float(np.trapezoid(v, t)) for k, v in p.items()}


def months_unemployed(age_band="all", start_month: float = 0.0, end_month: float = 12.0, **kw) -> float:
    """Expected months unemployed between two lags."""
    return expected_months(age_band, start_month, end_month, **kw)["out"]


def lost_pay_share(age_band="all", start_month: float = 0.0, end_month: float = 12.0, *,
                   penalty: float = DEFAULT_PENALTY, profile: str = "flat", **kw) -> float:
    """Expected share of pre-displacement pay lost between two lags.

    Months unemployed or inactive lose all pay; re-employed months lose
    1 - pay_factor. With inactive_share=0 over months 0-12 this matches
    statesim.engine.lost_pay_share() (0.436).
    """
    t = _grid(start_month, end_month)
    p = state_probabilities(age_band, t, **kw)
    loss = p["out"] + p["inactive"] + p["reemployed"] * (1 - pay_factor(t / 12, penalty, profile))
    return float(np.trapezoid(loss, t) / (end_month - start_month))


# --------------------------------------------------------------------------
# immediate re-employment share
# --------------------------------------------------------------------------


def _check_no_j(kw: dict) -> None:
    if kw.get("immediate_share"):
        raise ValueError("pass immediate_share=0 (or omit it): this function solves for it")


def lfs_reemployment_rate(window: str = "latest", age_band: str = "all") -> float:
    """Mean ONS LFS re-employment rate of redundant workers over a window (a share).

    The share of people made redundant in the three months before interview
    who are in employment at interview (RED02, May 2018 edition). ``window``
    is a key of ``LFS_RATE_WINDOWS``; ``age_band`` is a column of the CSV
    ("all", "16-24", "25-34", "35-49", "50+"). Simple mean of the published
    quarters; suppressed quarters are skipped.
    """
    lo, hi = LFS_RATE_WINDOWS[window]
    vals = [_f(r[age_band]) for r in _read(RED02_CSV) if lo <= (int(r["year"]), int(r["quarter"])) <= hi]
    return float(np.nanmean(vals)) / 100


def immediate_share_from_reemployment_rate(rate: float, age_band="all", window_months: float = 3.0, **kw) -> float:
    """j that makes the model's re-employment rate equal ``rate``.

    The ONS LFS re-employment rate is the share of people made redundant in the
    ``window_months`` (3) before interview who are employed at interview. With
    redundancy dates uniform over that window, the model's counterpart is the
    mean of P(re-employed) over lags 0-3 months, j + (1 - j) R0, where R0 is
    that mean at j = 0 (people who find a job within weeks through the
    hazards are netted off). So j = (rate - R0) / (1 - R0). ``kw`` goes to
    ``state_probabilities`` (inactive share etc.).
    """
    _check_no_j(kw)
    r0 = expected_months(age_band, 0.0, window_months, **kw)["reemployed"] / window_months
    return float((rate - r0) / (1 - r0))


def immediate_share_for_loss(target: float, age_band="all", start_month: float = 0.0, end_month: float = 12.0, *,
                             penalty: float = DEFAULT_PENALTY, profile: str = "flat", **kw) -> float:
    """j that makes ``lost_pay_share`` over the window equal ``target`` (a positive share).

    Calibration, not estimation. Lost pay is linear in j:
    L(j) = (1 - j) L(0) + j * mean(1 - pay_factor), so j is closed form.
    """
    _check_no_j(kw)
    l0 = lost_pay_share(age_band, start_month, end_month, penalty=penalty, profile=profile, **kw)
    t = _grid(start_month, end_month)
    lj = float(np.trapezoid(1 - pay_factor(t / 12, penalty, profile), t) / (end_month - start_month))
    return float((l0 - target) / (l0 - lj))


# --------------------------------------------------------------------------
# pay on re-employment
# --------------------------------------------------------------------------


def pay_factor(lag_years=0.0, penalty: float = DEFAULT_PENALTY, profile: str = "flat"):
    """Re-employment pay as a share of pre-displacement pay, ``lag_years`` after job loss.

    ``profile='flat'`` (default): 1 - penalty at every lag; penalty in [0, 0.2].
    ``profile='upward_wright_2019'``: 1 - the matched re-employed pay loss by
    years since displacement (Upward and Wright 2019, accepted manuscript
    Table 7 col. 2; 10.1% held beyond 10 years; ``penalty`` is ignored). The
    paper shows no recovery, so neither profile recovers.
    """
    lag = np.asarray(lag_years, float)
    if (lag < 0).any():
        raise ValueError("lag_years must be non-negative")
    if profile == "flat":
        lo, hi = PENALTY_RANGE
        if not lo <= penalty <= hi:
            raise ValueError(f"penalty must lie in [{lo}, {hi}]")
        out = np.full_like(lag, 1 - penalty)
    elif profile == "upward_wright_2019":
        edges = np.array([e for e, _ in UPWARD_WRIGHT_REEMPLOYED_PAY])
        loss = np.array([x for _, x in UPWARD_WRIGHT_REEMPLOYED_PAY])
        idx = np.minimum(np.searchsorted(edges, lag, side="right"), len(loss) - 1)
        out = 1 - loss[idx]
    else:
        raise ValueError(f"unknown profile {profile!r}")
    return float(out) if lag.ndim == 0 else out
