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

## Sensitivities from the saved arrays (closed account, take-up, spell length)

No new simulations. `python analysis/dynamics/pilot_sensitivities.py` rescores the saved round4/(a) and (b)
arrays in-process (seconds, no Microcosm) and writes `sensitivities/`:

- one summary per case (`summary_2027_2028_<closure>_<case>.json`, the `--summarise` format, with the
  parameters and account lines off the defaults);
- `sensitivities.json` (every row with its deltas);
- `table.md` (below).

Each case changes one choice against the recorded central of the same closure. The script first checks that
the recomputed centrals equal the recorded files. The same cases run from the command line, for example
`run_path.py --path linear --years 2027 2028 --summarise --closure a --uk-share 0.25`. Not Fable-reviewed.

| Case | Closure | Year | Net cost £bn | Δ cost | BHC pt | Δ BHC | AHC pt | Δ AHC | Gini pt | Δ Gini | Profit £bn | CT £bn | Dividend factor |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| central (recorded) | round4 | 2027 | 0.270 |  | +0.1019 |  | +0.0919 |  | +0.0367 |  | 3.70 | 0.92 | 1.0072 |
| central (recorded) | round4 | 2028 | 0.092 |  | +0.1329 |  | +0.0571 |  | +0.0588 |  | 4.29 | 1.07 | 1.0081 |
| take-up at DWP caseload (item F) | round4 | 2027 | 0.225 | -0.045 | +0.1071 | +0.0052 | +0.0966 | +0.0047 | +0.0395 | +0.0028 | 3.70 | 0.92 | 1.0072 |
| take-up at DWP caseload (item F) | round4 | 2028 | 0.011 | -0.082 | +0.1418 | +0.0090 | +0.0660 | +0.0089 | +0.0637 | +0.0049 | 4.29 | 1.07 | 1.0081 |
| UK-household share s = 0.25 | round4 | 2027 | 0.396 | +0.126 | +0.1019 | +0.0000 | +0.0919 | +0.0000 | +0.0313 | -0.0054 | 3.70 | 0.92 | 1.0036 |
| UK-household share s = 0.25 | round4 | 2028 | 0.239 | +0.147 | +0.1329 | +0.0001 | +0.0574 | +0.0003 | +0.0527 | -0.0061 | 4.29 | 1.07 | 1.0040 |
| UK-household share s = 0.1 | round4 | 2027 | 0.471 | +0.201 | +0.1019 | +0.0000 | +0.0919 | +0.0000 | +0.0281 | -0.0086 | 3.70 | 0.92 | 1.0014 |
| UK-household share s = 0.1 | round4 | 2028 | 0.328 | +0.235 | +0.1330 | +0.0001 | +0.0575 | +0.0004 | +0.0490 | -0.0097 | 4.29 | 1.07 | 1.0016 |
| payout 0.36 | round4 | 2027 | 0.340 | +0.070 | +0.1019 | +0.0000 | +0.0919 | +0.0000 | +0.0337 | -0.0030 | 3.70 | 0.92 | 1.0052 |
| payout 0.36 | round4 | 2028 | 0.175 | +0.082 | +0.1329 | +0.0001 | +0.0571 | +0.0000 | +0.0554 | -0.0034 | 4.29 | 1.07 | 1.0058 |
| payout 0.63 | round4 | 2027 | 0.205 | -0.065 | +0.1019 | -0.0000 | +0.0919 | -0.0000 | +0.0395 | +0.0028 | 3.70 | 0.92 | 1.0091 |
| payout 0.63 | round4 | 2028 | 0.016 | -0.076 | +0.1329 | -0.0000 | +0.0570 | -0.0001 | +0.0619 | +0.0032 | 4.29 | 1.07 | 1.0102 |
| kappa = 0.3 (AI/capital input cost 70% of gross) | round4 | 2027 | 1.801 | +1.531 | +0.1020 | +0.0001 | +0.0920 | +0.0001 | +0.0227 | -0.0140 | -1.12 | -0.28 | 0.9978 |
| kappa = 0.3 (AI/capital input cost 70% of gross) | round4 | 2028 | 2.486 | +2.394 | +0.1331 | +0.0002 | +0.0588 | +0.0017 | +0.0375 | -0.0213 | -3.23 | -0.81 | 0.9939 |
| price pass-through 0.3 phased over 4 years, deflator | round4 | 2027 | 0.270 | +0.000 | +0.1019 | +0.0000 | +0.0919 | +0.0000 | +0.0367 | +0.0000 | 3.70 | 0.92 | 1.0072 |
| price pass-through 0.3 phased over 4 years, deflator | round4 | 2028 | 0.195 | +0.102 | +0.1311 | -0.0018 | +0.0475 | -0.0096 | +0.0579 | -0.0009 | 3.97 | 0.99 | 1.0075 |
| hazard_scale 0.5 (recession, duration half only) | round4 | 2027 | 0.377 | +0.107 | +0.1436 | +0.0417 | +0.1425 | +0.0506 | +0.0550 | +0.0183 | 5.48 | 1.37 | 1.0107 |
| hazard_scale 0.5 (recession, duration half only) | round4 | 2028 | 0.298 | +0.206 | +0.2182 | +0.0853 | +0.1593 | +0.1022 | +0.0957 | +0.0369 | 8.00 | 2.00 | 1.0151 |
| central (recorded) | a | 2027 | -1.438 |  | +0.1018 |  | +0.0918 |  | +0.0523 |  | 9.07 | 2.27 | 1.0177 |
| central (recorded) | a | 2028 | -4.482 |  | +0.1326 |  | +0.0527 |  | +0.0998 |  | 18.64 | 4.66 | 1.0352 |
| take-up at DWP caseload (item F) | a | 2027 | -1.483 | -0.045 | +0.1071 | +0.0052 | +0.0965 | +0.0047 | +0.0551 | +0.0028 | 9.07 | 2.27 | 1.0177 |
| take-up at DWP caseload (item F) | a | 2028 | -4.563 | -0.082 | +0.1416 | +0.0090 | +0.0616 | +0.0089 | +0.1047 | +0.0049 | 18.64 | 4.66 | 1.0352 |
| UK-household share s = 0.25 | a | 2027 | -1.130 | +0.308 | +0.1019 | +0.0000 | +0.0919 | +0.0001 | +0.0391 | -0.0132 | 9.07 | 2.27 | 1.0089 |
| UK-household share s = 0.25 | a | 2028 | -3.842 | +0.639 | +0.1328 | +0.0002 | +0.0552 | +0.0024 | +0.0731 | -0.0267 | 18.64 | 4.66 | 1.0176 |
| UK-household share s = 0.1 | a | 2027 | -0.945 | +0.493 | +0.1019 | +0.0000 | +0.0919 | +0.0001 | +0.0312 | -0.0211 | 9.07 | 2.27 | 1.0035 |
| UK-household share s = 0.1 | a | 2028 | -3.459 | +1.023 | +0.1329 | +0.0002 | +0.0571 | +0.0044 | +0.0572 | -0.0426 | 18.64 | 4.66 | 1.0070 |
| payout 0.36 | a | 2027 | -1.266 | +0.172 | +0.1019 | +0.0000 | +0.0918 | +0.0000 | +0.0449 | -0.0074 | 9.07 | 2.27 | 1.0128 |
| payout 0.36 | a | 2028 | -4.124 | +0.358 | +0.1328 | +0.0001 | +0.0538 | +0.0011 | +0.0848 | -0.0150 | 18.64 | 4.66 | 1.0253 |
| payout 0.63 | a | 2027 | -1.599 | -0.160 | +0.1018 | -0.0000 | +0.0918 | -0.0000 | +0.0592 | +0.0069 | 9.07 | 2.27 | 1.0224 |
| payout 0.63 | a | 2028 | -4.814 | -0.332 | +0.1326 | -0.0000 | +0.0527 | -0.0000 | +0.1138 | +0.0140 | 18.64 | 4.66 | 1.0443 |
| kappa = 0.3 (AI/capital input cost 70% of gross) | a | 2027 | 1.289 | +2.727 | +0.1019 | +0.0000 | +0.0919 | +0.0001 | +0.0274 | -0.0250 | 0.49 | 0.12 | 1.0010 |
| kappa = 0.3 (AI/capital input cost 70% of gross) | a | 2028 | 1.114 | +5.596 | +0.1330 | +0.0003 | +0.0575 | +0.0048 | +0.0497 | -0.0502 | 1.08 | 0.27 | 1.0020 |
| price pass-through 0.3 phased over 4 years, deflator | a | 2027 | -1.438 | +0.000 | +0.1018 | +0.0000 | +0.0918 | +0.0000 | +0.0523 | +0.0000 | 9.07 | 2.27 | 1.0177 |
| price pass-through 0.3 phased over 4 years, deflator | a | 2028 | -4.036 | +0.445 | +0.0954 | -0.0373 | +0.0294 | -0.0233 | +0.0958 | -0.0040 | 17.25 | 4.31 | 1.0325 |
| hazard_scale 0.5 (recession, duration half only) | a | 2027 | -0.767 | +0.671 | +0.1435 | +0.0417 | +0.1423 | +0.0505 | +0.0655 | +0.0131 | 9.07 | 2.27 | 1.0177 |
| hazard_scale 0.5 (recession, duration half only) | a | 2028 | -3.093 | +1.389 | +0.2180 | +0.0853 | +0.1567 | +0.1040 | +0.1262 | +0.0264 | 18.64 | 4.66 | 1.0352 |
| central (recorded) | b | 2027 | 0.315 |  | +0.1027 |  | +0.0940 |  | +0.0362 |  | 3.99 | 1.00 | 1.0078 |
| central (recorded) | b | 2028 | 0.405 |  | +0.1382 |  | +0.0829 |  | +0.0560 |  | 6.22 | 1.55 | 1.0117 |
| take-up at DWP caseload (item F) | b | 2027 | 0.270 | -0.045 | +0.1079 | +0.0052 | +0.0988 | +0.0047 | +0.0390 | +0.0028 | 3.99 | 1.00 | 1.0078 |
| take-up at DWP caseload (item F) | b | 2028 | 0.324 | -0.082 | +0.1472 | +0.0090 | +0.0918 | +0.0090 | +0.0609 | +0.0049 | 6.22 | 1.55 | 1.0117 |
| UK-household share s = 0.25 | b | 2027 | 0.450 | +0.135 | +0.1027 | +0.0000 | +0.0940 | +0.0000 | +0.0304 | -0.0058 | 3.99 | 1.00 | 1.0039 |
| UK-household share s = 0.25 | b | 2028 | 0.619 | +0.213 | +0.1383 | +0.0001 | +0.0830 | +0.0001 | +0.0472 | -0.0089 | 6.22 | 1.55 | 1.0059 |
| UK-household share s = 0.1 | b | 2027 | 0.532 | +0.217 | +0.1027 | +0.0000 | +0.0940 | +0.0000 | +0.0269 | -0.0093 | 3.99 | 1.00 | 1.0016 |
| UK-household share s = 0.1 | b | 2028 | 0.747 | +0.341 | +0.1383 | +0.0001 | +0.0834 | +0.0005 | +0.0418 | -0.0142 | 6.22 | 1.55 | 1.0023 |
| payout 0.36 | b | 2027 | 0.391 | +0.076 | +0.1027 | +0.0000 | +0.0940 | +0.0000 | +0.0329 | -0.0032 | 3.99 | 1.00 | 1.0056 |
| payout 0.36 | b | 2028 | 0.525 | +0.119 | +0.1383 | +0.0001 | +0.0830 | +0.0001 | +0.0510 | -0.0050 | 6.22 | 1.55 | 1.0084 |
| payout 0.63 | b | 2027 | 0.245 | -0.070 | +0.1027 | -0.0000 | +0.0940 | -0.0000 | +0.0392 | +0.0030 | 3.99 | 1.00 | 1.0098 |
| payout 0.63 | b | 2028 | 0.295 | -0.111 | +0.1382 | -0.0000 | +0.0828 | -0.0000 | +0.0606 | +0.0046 | 6.22 | 1.55 | 1.0148 |

Sanity checks:

- **Take-up at DWP caseload** reproduces the item F rows above exactly: the three summaries are identical to
  `summary_2027_2028_<closure>_takeupf-dwp_caseload_fye2025.json`. Cost falls by £0.045bn (2027) and
  £0.082bn (2028), and poverty rises by about 0.005pt and 0.009pt, in every closure. Profit and the dividend
  factor do not move.
- **s and payout** move only UK-household dividends.
  - Profit and corporation tax are unchanged.
  - The cost change is the lost or gained dividend tax: −Δcost / ΔUK dividends = 0.362 in 2027 and 0.366
    in 2028, in every closure and case (baseline dividends £95.9bn and £99.3bn). The ratio is constant because outcomes are interpolated linearly
    between the two run factors. Its size fits recipients who pay dividend tax mostly at the higher and
    additional rates.
  - The response is linear: s = 0.1 moves cost 1.6 times as much as s = 0.25, as (0.5 − 0.1)/(0.5 − 0.25)
    predicts.
  - The Gini falls with smaller dividends, and poverty moves by at most 0.004pt.
  - Every dividend factor stays inside 0.95–1.20.
- **kappa = 0.3** (round4 and (a); survivor pay unchanged).
  - Round-4 profit turns negative: −£1.12bn (2027) and −£3.23bn (2028), because 0.3 × the lost-pay saving
    is below the survivor uplift. Corporation tax is negative and the dividend factor drops to 0.998 and
    0.994, still inside G6. This is the account's negative-net case: an accounting artefact of keeping the
    round-4 uplift while netting the AI input cost, not a finding.
  - (a)'s profit falls to £0.49bn and £1.08bn.
  - Net cost rises by £1.5–2.4bn (round4) and £2.7–5.6bn ((a)). That is the lost corporation tax plus 0.362
    (2027) or 0.366 (2028) of the lost UK dividends, to within £0.006bn.
  - Poverty barely moves, and the Gini falls with dividends.
  - Closure (c) replaces this pairing (round-4 uplift with kappa below 1) with an uplift proportional to the
    net rent.
- **Price pass-through at (c)'s setting** (round4 and (a); an extra row, memo only). Scored with
  `--price-household-share 1`, an upper bound; the default is now 0, which leaves out the poverty effect.
  - 2027 is unchanged, because the phase-in starts at 0.
  - In 2028, pi = 0.075 cuts profit by 7.5% and adds the price-level deflator (d = 0.0002 under round4,
    0.0009 under (a)).
  - The cost rises by exactly the lost corporation tax plus 0.366 of the lost UK dividends: the deflator
    does not touch the nominal cost.
  - Poverty falls against the fixed lines: BHC by 0.002pt (round4) and 0.037pt ((a)), AHC by 0.010pt and
    0.023pt.
  - The Gini moves only through dividends. The deflator leaves it unchanged by construction (tested).
  - These poverty changes are lumpy. Each household carries a weight in the thousands, and a 0.0009 deflator
    (about £20 on the BHC line) moves only a few households across a line.
- **hazard_scale 0.5** (round4 and (a)): every exit hazard halved. In the first year expected unemployed
  months rise from 4.6 to 7.0 and the lost-pay share from 0.56 to 0.71; the share still unemployed at lag 1
  rises from 0.08 to 0.27 (C's all-ages band, default inactive share).
  - Poverty rises by 0.042pt BHC and 0.051pt AHC in 2027, and by 0.085pt and 0.10pt in 2028. The Gini also
    rises, as expected.
  - Under (a) the cost rises by £0.67bn and £1.39bn: more months on benefits and out of tax.
  - Under round 4 the cost rises by only £0.11bn and £0.21bn. Round 4's saving is the displaced workers' lost
    pay, so longer spells raise profit (£3.70bn to £5.48bn in 2027, £4.29bn to £8.00bn in 2028) and
    corporation tax, which offsets most of the extra benefit cost. This is the round-4 worker-side base again
    (GATES G7).

**What needs new simulations (not run):**

- **The recession case.** Only its duration half (`--hazard-scale 0.5`) can be scored, and only for
  round4/(a), whose arrays do not depend on the dynamics.
  - The 15–20% re-employment penalty is built into the runs: re-employed pay is (1 − penalty) × pay in every
    `re` and `tax*` run. Each penalty needs its own array set.
  - (b)'s arrays are tied to the dynamics they were made with (lambda and S_t), so (b) at hazard_scale 0.5
    also needs its own runs.
  - Each array set is 142 runs a year plus the baseline.
- **kappa for (b).** Not scored. (b)'s uplift rule is min(U, lambda S_t) on the gross saving, and netting
  kappa without redefining lambda is not a defined variant.
- **Closure (c).** Its survivor pay is rho × kappa × S^a: 0.045% of the survivor wage bill in 2027, against
  0.26% in the saved arrays. That differs from every saved set, so (c) needs its own arrays: one set per
  distinct rho × kappa (`linear_exposure_pairK4_risk_uc-rk0.045` at the defaults, 142 runs a year), so the
  one-at-a-time kappa and rho ranges need four more sets (rho kappa 0.0225, 0.15, 0.015 and 0.09). Price
  pass-through, payout and s are scored from each set. Its plan (the account only) is in
  `docs/dynamics/closure.md`.

## Closure (c): rent-sharing, AI input costs and price cuts

**Lead case for the path results, always shown as a range.** The author chose this on 11 December 2026, after
Fable 5.2 recommended it. **Closure (c) was not pre-registered**: it was added after the round4/(a)/(b) pilot had
been seen. The range runs from AI costing 70% of the wages saved (κ 0.3) to AI costing nothing (κ 1). Never quote
one end without the other, because κ decides the sign of the cost.

Own arrays (142 runs a year plus the baseline), made on 9 and 11 December 2026: the job was stopped after
217 runs and resumed with the same command. All 288 saved files open and hold finite values. Values: κ 0.3,
ρ 0.15, payout 0.5, UK-household share 0.25, price pass-through 0 in 2027 and 0.075 in 2028 (rising to 0.3 in
2031).

| Closure | Year | Net cost £bn (s.e.) | Corporation tax £bn | Cost before CT £bn | Survivor uplift £bn | Profit £bn | Dividend factor | BHC pt (s.e.) | AHC pt (s.e.) | Gini pt |
|---|---|---|---|---|---|---|---|---|---|---|
| **c, κ = 0.3** | 2027 | 1.81 (0.06) | 0.78 | 2.59 | 0.55 | 3.13 | 1.003 | +0.10 (0.00) | +0.11 (0.02) | +0.02 |
| **c, κ = 0.3** | 2028 | 2.34 (0.09) | 1.48 | 3.82 | 1.13 | 5.92 | 1.006 | +0.16 (0.01) | +0.18 (0.01) | +0.03 |
| **c, κ = 1 and ρ = 0.045** | 2027 | −0.63 (0.07) | 2.93 | 2.30 | 0.55 | 11.70 | 1.011 | +0.10 (0.00) | +0.11 (0.02) | +0.03 |
| **c, κ = 1 and ρ = 0.045** | 2028 | −2.28 (0.10) | 5.54 | 3.26 | 1.13 | 22.17 | 1.021 | +0.16 (0.01) | +0.18 (0.01) | +0.06 |
| **c, κ = 1 and ρ = 0.15** | 2027 | −0.87 (0.05) | 2.60 | 1.73 | 1.84 | 10.42 | 1.010 | +0.10 (0.00) | +0.11 (0.02) | +0.03 |
| **c, κ = 1 and ρ = 0.15** | 2028 | −2.85 (0.08) | 4.93 | 2.08 | 3.76 | 19.73 | 1.019 | +0.14 (0.02) | +0.09 (0.08) | +0.06 |
| c, κ = 0.3, UK share 0.5 | 2027 | 1.70 | 0.78 | 2.48 | 0.55 | 3.13 | 1.006 | +0.10 | +0.11 | +0.02 |
| c, κ = 0.3, UK share 0.5 | 2028 | 2.14 | 1.48 | 3.62 | 1.13 | 5.92 | 1.011 | +0.16 | +0.18 | +0.04 |

The standard errors and the cost split below are from `year_diagnostics.py` (500 household draws). They
cover household sampling only. The gap between the κ rows is far larger.

Where the net cost comes from (£bn; a minus sign is a gain to the government):

| κ, ρ | Year | Displacement | Survivor uplift | Dividends | Corporation tax | Net cost |
|---|---|---|---|---|---|---|
| 0.3, 0.15 | 2027 | 2.98 | −0.28 | −0.11 | −0.78 | 1.81 |
| 0.3, 0.15 | 2028 | 4.60 | −0.58 | −0.20 | −1.48 | 2.34 |
| 1, 0.045 | 2027 | 2.98 | −0.28 | −0.40 | −2.93 | −0.63 |
| 1, 0.045 | 2028 | 4.60 | −0.58 | −0.76 | −5.54 | −2.28 |
| 1, 0.15 | 2027 | 2.98 | −0.90 | −0.35 | −2.60 | −0.87 |
| 1, 0.15 | 2028 | 4.63 | −1.87 | −0.68 | −4.93 | −2.85 |

- **κ decides the sign.** κ = 0.3 says AI inputs cost 70% of the labour cost saved, and that this spending
  leaves the UK tax base. With free AI inputs (κ = 1, same survivor pay) the net cost turns into a gain.
- **Two κ = 1 rows.** κ 1 with ρ 0.15 is (c) with free AI and nothing else changed: it is the gain end of the
  range. Survivors get 3.3 times the uplift of the κ 0.3 row. κ 1 with ρ 0.045 holds survivor pay at the κ 0.3 level,
  so it isolates the cost of AI. It shares the κ 0.3 arrays; ρ 0.15 has its own (family `uc-rk0.15`, run on
  11 December 2026, 288 files, all finite).
  - Before the run, scaling the cost split gave about −£0.9bn and −£2.9bn. The run gives −£0.87bn and −£2.85bn.
- **Why the cost is higher than under round 4.** The survivor uplift is about a sixth of round 4's (£0.55bn
  against £3.18bn in 2027), so much less income tax and National Insurance comes back. How far round 4
  overstates the uplift depends on κ: at ρ 0.15 it is 5.2 to 5.8 times (c)'s at κ 0.3, and 1.6 to 1.7 times at
  κ 1 (2027 to 2036, from the plan).
- **UK-household share.** 0.25 assumes the firms that adopt AI are mostly large, quoted or foreign-owned, so
  that only a quarter of their dividends reach UK households. 0.5, the round-4 value, is the upper row. It
  lowers the cost by £0.11bn and £0.20bn.
- **Poverty is almost the same in the two rows with the same survivor pay** (κ 0.3, ρ 0.15 and κ 1, ρ 0.045), by
  construction. The change rises from 2027 to 2028.
  - In these rows the 2028 AHC figure does not rest on the single sample household behind the 2028 dip under round 4
    (+0.182pt with it, +0.183pt without).
  - At κ 1 and ρ 0.15 the larger uplift does lift that household over the line. The 2028 AHC change is +0.089pt with it
    and +0.163pt without, and its standard error (0.08pt) is about as large as the estimate. **Do not read the lower
    2028 AHC figure as free AI reducing poverty.** The rows are a range for cost, not for poverty.
- **Price cuts.** Poverty does not count the price fall as a gain to households (`--price-household-share`, now
  0 by default). At 1, an upper bound, the 2028 change is +0.157pt BHC and +0.173pt AHC
  (`summary_2027_2028_c_pihh1.json`, memo only).
- **Known bias.** Interpolating between dividend factors 0.95 and 1.20 understates the cost in every closure. For
  households with no eligible worker the error is £0.017bn in 2027 and £0.020bn in 2028; it has not been
  corrected here.
- **Not included:** immediate re-employment (j = 0 here; PR #50 estimates 0.244). Amounts are in each year's own
  prices, and poverty is against each year's baseline poverty line.

Files: `summary_2027_2028_c.json`, `summary_2027_2028_c_k1.json`, `summary_2027_2028_c_s0.5.json`,
`summary_2027_2028_c_pihh1.json`, `summary_2027_2028_c_k1_rho0.15.json`, `run_log_c.txt`, `run_log_c_k1.txt`. Gate G6 holds: every dividend factor is inside 0.95–1.20.

## Immediate re-employment share j (`--immediate-share`)

Rescored from the same arrays with no new simulations: `run_path.py --path linear --years 2027 2028 --summarise
--closure <round4|a> --immediate-share <j>`. Outputs go to `../linear_exposure_hazard-idefault-all-jsaunemployed-j<j>_pairK4_risk_u4_<closure>_summary.json`
for j = 0.253 (estimated from the LFS re-employment rate at the default inactive share) and j = 0.421 (calibrated
to Upward and Wright's year-1 loss). Results and caveats are in GATES.md, "Immediate re-employment and gate UW".
At j = 0.253, round-4 cost falls from 0.270 to 0.123 (2027) and from 0.092 to −0.096 (2028), and BHC poverty from
+0.102 to +0.077 and from +0.133 to +0.094. Closure (b) needs new arrays at j > 0. Not Fable-reviewed.
