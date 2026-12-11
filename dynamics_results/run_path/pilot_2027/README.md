# Two-year pilot, linear path (2027 and 2028)

Runs: 142 per year plus the baseline, dividend factors 0.95 and 1.20, pair masks at K=4.
Scored with hazard dynamics, default inactive share (0.253), all-ages band, JSA only in
unemployed months, constant take-up q'. Reviewed by Fable 5.2 on 11 December 2026; the corrections are below.

Amounts are in each year's own prices (nothing is deflated). Poverty is measured against each year's
baseline poverty line, which the shock does not move (an anchored line).

| Closure | Year | Net cost £bn | Corporation tax £bn | Cost before CT £bn | Survivor uplift £bn | Profit £bn | BHC pt | AHC pt | Gini pt |
|---|---|---|---|---|---|---|---|---|---|
| round4 | 2027 | 0.27 | 0.93 | 1.20 | 3.18 | 3.70 | +0.10 | +0.09 | +0.04 |
| round4 | 2028 | 0.09 | 1.07 | 1.16 | 6.45 | 4.29 | +0.13 | +0.06 | +0.06 |
| a | 2027 | -1.44 | 2.27 | 0.83 | 3.18 | 9.07 | +0.10 | +0.09 | +0.05 |
| a | 2028 | -4.48 | 4.66 | 0.18 | 6.45 | 18.64 | +0.13 | +0.05 | +0.10 |

## Why the 2028 cost falls

The survivor pay uplift in these arrays (the round-4 "u4" family, shared by closures round4 and a) is set
from cumulative displaced pay. Its rate doubles from 0.26% to 0.52% of the survivor wage bill as cumulative
displaced pay goes from £12.3bn to £25.1bn. The tax on it doubles too. In round 4 the extra tax (£1.65bn) offsets
all of the second cohort's extra displacement cost (£1.66bn), and the £0.18bn fall in net cost is extra corporation
and dividend tax. Under (a) the fall is mostly corporation tax (£2.39bn of £3.04bn). `year_diagnostics.py` splits the net cost (£bn; a minus sign is a gain to the government):

| Closure | Year | Displacement | Survivor uplift | Dividends | Corporation tax | Net cost | Bootstrap s.e. |
|---|---|---|---|---|---|---|---|
| round4 | 2027 | 2.99 | −1.54 | −0.25 | −0.92 | 0.27 | 0.04 |
| round4 | 2028 | 4.65 | −3.20 | −0.29 | −1.07 | 0.09 | 0.05 |
| a | 2027 | 2.99 | −1.54 | −0.62 | −2.27 | −1.44 | 0.05 |
| a | 2028 | 4.65 | −3.20 | −1.28 | −4.66 | −4.48 | 0.09 |
| b | 2027 | 2.99 | −1.41 | −0.27 | −1.00 | 0.32 | 0.04 |
| b | 2028 | 4.63 | −2.25 | −0.43 | −1.55 | 0.41 | 0.07 |

The net cost is a small difference between large terms. The bootstrap covers household sampling only, not
the assumptions, and it holds the firm account (profit, dividend factor, uplift rate) fixed. An approximate check
by Fable 5.2 that resamples the account too gives standard errors of the same order for (a): 0.05 and 0.11. The uplift also absorbs most of the labour cost saved in round 4, which is what turns its
profit negative later in the path (gate G7).

## Why the 2028 AHC poverty change falls: one sample household

**Correction (11 December 2026).** This file said that the uplift lifts low-paid workers out of poverty in
general. That was wrong. The uplift lifts one heavily weighted sample household, which sits just below the AHC
poverty line in the 2028 baseline, over the line. It is not a general effect. Dividends play no part, and the
smaller uplift under closure (c) does not lift the household over. It alone moves the 2028 AHC change by −0.07pt.

| Closure | 2027 AHC pt (s.e.) | 2028 AHC pt (s.e.) | 2027 without it | 2028 without it |
|---|---|---|---|---|
| round4 | +0.09 (0.02) | +0.06 (0.08) | +0.091 | +0.132 |
| a | +0.09 (0.02) | +0.05 (0.08) | +0.091 | +0.128 |
| b | +0.09 (0.02) | +0.08 (0.08) | +0.093 | +0.158 |

- Without that household the AHC change rises from 2027 to 2028 in every closure, as the BHC change does.
- The 2028 AHC standard error (0.08pt) is about as large as the estimate. **Do not read the 2028 AHC figure as a
  finding.** Read AHC changes with their standard error and the `largest_households` check. The BHC change
  (s.e. 0.02pt in 2028) does not have this problem to the same degree.

## Known limits of these runs

- **Interpolation.** Outcomes are interpolated between dividend factors 0.95 and 1.20. For households with no
  eligible worker, factor 1.00 should give back the baseline; it overstates the government balance by £0.017bn
  (2027) and £0.020bn (2028). Costs are therefore understated by at least that. The next runs should add one
  everyone-employed run a year at factor 1.00.
- **JSA tax, suspected.** The `tax{s}` runs tax JSA months that people at lags of a year or more do not receive.
  The estimated size is £0.006bn in 2028 and £0.016bn in 2036. Not fixed: it needs a new run type.

Round 4 stays as a labelled comparison only (Fable 5.2), because its uplift keeps growing with cumulative
displaced pay (about 2.6% of the wage bill by 2036 at this rate).

## Closure (b): uplift tied to net saving

Own arrays (142 runs per year plus the baseline, same settings), made under the dynamics above,
so lambda is 0.42 (C's default inactive share), not the pre-registered 0.54 at share 0. Fable 5.2 ruled that
lambda is the one computed at the dynamics in use, and that these arrays are for the pilot only.
At 0.42, (b) does not equal round 4 in year 1: its uplift is 0.910 of round 4's.

| Closure | Year | Net cost £bn | Corporation tax £bn | Cost before CT £bn | Survivor uplift £bn | Profit £bn | Dividend factor | BHC pt | AHC pt | Gini pt |
|---|---|---|---|---|---|---|---|---|---|---|
| b | 2027 | 0.32 | 1.00 | 1.31 | 2.90 | 3.99 | 1.008 | +0.10 | +0.09 | +0.04 |
| b | 2028 | 0.41 | 1.55 | 1.96 | 4.52 | 6.22 | 1.012 | +0.14 | +0.08 | +0.06 |

Under (b) the uplift grows more slowly (0.24% to 0.36% of the survivor wage bill, against
0.26% to 0.52% in round 4), so the second cohort now shows up as cost: the cost before
corporation tax rises from 1.31 to 1.96 and the net cost from 0.32 to 0.41, and profit stays
positive and rising. The AHC dip (+0.09 to +0.08) is the same single household: without it the change rises
from +0.09 to +0.16. BHC poverty rises as in the other closures.

## Take-up from item F (`--takeup f`)

Rescored from the saved arrays above with no new simulations: `run_path.py --path linear --years 2027 2028
--summarise --closure <c> --takeup f [--takeup-setting <s>] [--takeup-elasticity <e>]`, about 4 seconds each.
Files: `summary_2027_2028_<closure>_takeupf-<setting>[-e<elasticity>].json`. The constant-q' files above are
unchanged; `--takeup constant` reproduces them byte for byte. Not Fable-reviewed.

How F is scored: the claim-mode runs set `would_claim_uc` for the displaced benefit units only. So, for each
(mask, year state), claim-mode UC minus flag-mode UC is the UC the displaced unit gets by claiming. It is never
negative in any of the 280 pairs of saved files. Where it is positive the unit is unflagged and entitled, and F
gives q'. Where it is zero, F gives 1 (already claims under its survey flag; both runs are identical) or 0 (not
entitled). Take-up changes only the split between the two modes, so profit, the dividend factor, corporation
tax and the interpolation weight are identical across every setting (checked).

**F at its default (q' = 0.75, no gradient) against constant q'.** Identical to rounding in every closure and
year: cost +£0.0000007bn in 2027 and +£0.000001bn in 2028, poverty 0.000pt, Gini −0.0000001pt. This null result
is expected: F's default is q' for unflagged entitled units, and the claim and flag runs coincide for everyone
else. The tiny cost gap comes from two households (in masks 1 and 3) with no UC in either mode whose claim run
still loses about £900 of another benefit. F treats them as not entitled (flag mode), whereas the stub puts
them 75% in claim mode.

**F's settings and the gradient sensitivity, closure round4** (closures a and b move by the same amounts to
within 0.0002 in every column):

| Year | Take-up | q' (realised mean) | Net cost £bn | Δ cost | BHC pt | Δ BHC | AHC pt | Δ AHC | Gini pt | Δ Gini | Caseload / expenditure take-up (proxy) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2027 | constant (recorded) | 0.75 | 0.270 | | +0.1019 | | +0.0919 | | +0.0367 | | |
| 2027 | F round4 (default) | 0.75 | 0.270 | +0.000 | +0.1019 | +0.0000 | +0.0919 | +0.0000 | +0.0367 | −0.0000 | 0.893 / 0.925 |
| 2027 | F dwp_caseload_fye2025 | 0.404 | 0.225 | −0.045 | +0.1071 | +0.0052 | +0.0966 | +0.0047 | +0.0395 | +0.0028 | 0.745 / 0.821 |
| 2027 | F flags_only | 0 | 0.172 | −0.098 | +0.1132 | +0.0114 | +0.1022 | +0.0103 | +0.0427 | +0.0060 | 0.572 / 0.700 |
| 2027 | F full | 1 | 0.303 | +0.033 | +0.0981 | −0.0038 | +0.0885 | −0.0034 | +0.0347 | −0.0020 | 1 / 1 |
| 2027 | F gradient ε = 0.46 | 0.75 | 0.300 | +0.030 | +0.0983 | −0.0036 | +0.0888 | −0.0031 | +0.0348 | −0.0019 | 0.893 / 0.994 |
| 2027 | F gradient ε = 0.78 | 0.75 | 0.301 | +0.031 | +0.0982 | −0.0036 | +0.0887 | −0.0032 | +0.0347 | −0.0019 | 0.893 / 0.996 |
| 2028 | constant (recorded) | 0.75 | 0.092 | | +0.1329 | | +0.0571 | | +0.0588 | | |
| 2028 | F round4 (default) | 0.75 | 0.092 | +0.000 | +0.1329 | +0.0000 | +0.0571 | +0.0000 | +0.0588 | −0.0000 | 0.901 / 0.931 |
| 2028 | F dwp_caseload_fye2025 | 0.404 | 0.011 | −0.082 | +0.1418 | +0.0090 | +0.0660 | +0.0089 | +0.0637 | +0.0049 | 0.765 / 0.837 |
| 2028 | F flags_only | 0 | −0.085 | −0.177 | +0.1523 | +0.0195 | +0.0765 | +0.0194 | +0.0694 | +0.0107 | 0.606 / 0.726 |
| 2028 | F full | 1 | 0.151 | +0.059 | +0.1264 | −0.0065 | +0.0506 | −0.0065 | +0.0552 | −0.0036 | 1 / 1 |
| 2028 | F gradient ε = 0.46 | 0.75 | 0.142 | +0.050 | +0.1272 | −0.0057 | +0.0517 | −0.0053 | +0.0556 | −0.0032 | 0.901 / 0.989 |
| 2028 | F gradient ε = 0.78 | 0.75 | 0.145 | +0.052 | +0.1270 | −0.0059 | +0.0514 | −0.0057 | +0.0555 | −0.0033 | 0.901 / 0.992 |

Sanity checks:

- **Direction.** Higher q' raises cost and lowers poverty and Gini in every closure and year, as F predicts:
  more displaced units claim UC.
- **Linear in q'.** Outcomes are linear in q': the 0.75 and 0.404 rows lie on the line through flags_only and
  full to 1e-6 (cost 0.1723 + 0.75 × 0.1302 = 0.2700 in 2027).
- **Size.** The cost gap between full and flags_only (£0.130bn in 2027, £0.237bn in 2028) equals the UC that
  unflagged entitled displaced households would get by claiming (£0.129bn and £0.234bn in
  `takeup_diagnostics`). The small remainder has not been decomposed; it is presumably legacy benefits and tax.
  The 2028 gap is 1.8 times the 2027 gap. The unflagged entitled mass rises from 30k to 46k state-weighted
  households (`takeup_diagnostics.by_state`). The whole-year-without-pay states with no JSA, which carry the
  largest entitlements (mean £7.9k to £8.2k), grow from about 1.3k to about 8.3k unflagged entitled
  households as the 2027 cohort reaches lag 1.
- **Rates.** The household-level take-up proxies sit close to F's rates but slightly above them. At default
  the caseload proxy is 0.893 against F's r = 0.881; at flags_only 0.572 against r0 = 0.53; at the DWP setting
  0.745 against 0.72. The gap is expected, because a household counts as entitled and claiming if another
  benefit unit in it receives UC. Expenditure is at least caseload in every row, but these are proxies, so
  this does not pass or fail gate F1 (F1 needs benefit-unit flags; see GATES.md).
- **Gradient.** Corrected on 11 December 2026 (Fable 5.2 ruling (h)). E_ref is now solved each year so that the
  realised mean q' stays at 0.75 (£1.2k to £2.3k, against a mean entitlement of about £4.2k in 2027). The rows
  show what happens if the larger awards are the ones claimed, at the same number of claims. They do not test the
  size of the elasticity: 96% to 99% of unflagged entitlement pounds are claimed at any ε from 0.46 up.
  - Caseload take-up is unchanged and expenditure take-up rises to about 0.99, because larger awards are claimed
    more often. Cost rises by £0.030bn to £0.031bn in 2027 and £0.050bn to £0.052bn in 2028. That is
    85% to 94% of the effect of full take-up.
  - Between 43% and 61% of unflagged entitled households reach the cap of 1, so the sensitivity is close to "every
    large award is claimed".
  - The earlier rows set E_ref at the mean entitlement. The skewed awards then pulled mean q' down to 0.52–0.61,
    which mixed a lower level with the slope and gave a cost rise of only £0.016bn to £0.028bn.
  - Each year is a fresh decision: F's carry-forward is not applied, because the engine does not keep the joint
    state history it needs. Fable 5.2 accepts this as a labelled simplification.
- **Not scoreable from the saved arrays:** F's JSA age cap of 67 (`jsa_upper_age`). It changes JSA eligibility
  inside the runs, so it needs new runs, which were not made.

## Immediate re-employment share j (`--immediate-share`)

Rescored from the same arrays with no new simulations: `run_path.py --path linear --years 2027 2028 --summarise
--closure <round4|a> --immediate-share <j>`. Outputs go to `../linear_exposure_hazard-idefault-all-jsaunemployed-j<j>_pairK4_risk_u4_<closure>_summary.json`
for j = 0.253 (estimated from the LFS re-employment rate at the default inactive share) and j = 0.421 (calibrated
to Upward and Wright's year-1 loss). Results and caveats are in GATES.md, "Immediate re-employment and gate UW".
At j = 0.253, round-4 cost falls from 0.270 to 0.123 (2027) and from 0.092 to −0.096 (2028), and BHC poverty from
+0.102 to +0.077 and from +0.133 to +0.094. Closure (b) needs new arrays at j > 0. Not Fable-reviewed.
