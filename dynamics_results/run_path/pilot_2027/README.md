# Two-year pilot, linear path (2027 and 2028)

Runs: 142 per year plus the baseline, dividend factors 0.95 and 1.20, pair masks at K=4.
Scored with hazard dynamics, default inactive share (0.253), all-ages band, JSA only in
unemployed months, constant take-up q'. Not Fable-reviewed.

| Closure | Year | Net cost £bn | Corporation tax £bn | Cost before CT £bn | Survivor uplift £bn | Profit £bn | BHC pt | AHC pt | Gini pt |
|---|---|---|---|---|---|---|---|---|---|
| round4 | 2027 | 0.27 | 0.93 | 1.20 | 3.18 | 3.70 | +0.10 | +0.09 | +0.04 |
| round4 | 2028 | 0.09 | 1.07 | 1.16 | 6.45 | 4.29 | +0.13 | +0.06 | +0.06 |
| a | 2027 | -1.44 | 2.27 | 0.83 | 3.18 | 9.07 | +0.10 | +0.09 | +0.05 |
| a | 2028 | -4.48 | 4.66 | 0.18 | 6.45 | 18.64 | +0.13 | +0.05 | +0.10 |

## Why the 2028 cost and AHC poverty fall

Not a bug. The survivor pay uplift in the saved arrays (the round-4 "u4" family, shared by
closures round4 and a) is set from cumulative displaced pay: its rate doubles from 0.26% to
0.52% of the survivor wage bill as cumulative displaced pay goes from £12.3bn to £25.1bn.
The extra £3.3bn of survivor pay is taxed and lifts low-paid workers, so the cost before
corporation tax stays flat (1.20 to 1.16) although a second cohort is displaced, and AHC
poverty falls while BHC poverty rises. In round 4 the uplift also absorbs most of the
labour cost saved, which is the same mechanism that turns round-4 profit negative from
2029 (gate G7). Closure (b), which ties the uplift to net saving, is the pre-registered
alternative and needs its own arrays.

Open for Fable: whether the uplift should keep growing with cumulative displaced pay
(it reaches about 2.6% of the wage bill by 2036 at this rate).

## Closure (b): uplift tied to net saving

Own arrays (142 runs per year plus the baseline, same settings), made under the dynamics above,
so lambda is 0.42 (C's default inactive share), not the pre-registered 0.54 at share 0; which
one counts is open for Fable.

| Closure | Year | Net cost £bn | Corporation tax £bn | Cost before CT £bn | Survivor uplift £bn | Profit £bn | Dividend factor | BHC pt | AHC pt | Gini pt |
|---|---|---|---|---|---|---|---|---|---|---|
| b | 2027 | 0.32 | 1.00 | 1.31 | 2.90 | 3.99 | 1.008 | +0.10 | +0.09 | +0.04 |
| b | 2028 | 0.41 | 1.55 | 1.96 | 4.52 | 6.22 | 1.012 | +0.14 | +0.08 | +0.06 |

Under (b) the uplift grows more slowly (0.24% to 0.36% of the survivor wage bill, against
0.26% to 0.52% in round 4), so the second cohort now shows up as cost: the cost before
corporation tax rises from 1.31 to 1.96 and the net cost from 0.32 to 0.41, and profit stays
positive and rising. AHC poverty still dips slightly (+0.09 to +0.08) because the uplift
still grows; BHC poverty rises as in the other closures.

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
| 2027 | F gradient ε = 0.46 | 0.574 | 0.287 | +0.017 | +0.0996 | −0.0022 | +0.0904 | −0.0015 | +0.0353 | −0.0013 | 0.818 / 0.964 |
| 2027 | F gradient ε = 0.78 | 0.523 | 0.286 | +0.016 | +0.0997 | −0.0022 | +0.0905 | −0.0013 | +0.0354 | −0.0013 | 0.796 / 0.961 |
| 2028 | constant (recorded) | 0.75 | 0.092 | | +0.1329 | | +0.0571 | | +0.0588 | | |
| 2028 | F round4 (default) | 0.75 | 0.092 | +0.000 | +0.1329 | +0.0000 | +0.0571 | +0.0000 | +0.0588 | −0.0000 | 0.901 / 0.931 |
| 2028 | F dwp_caseload_fye2025 | 0.404 | 0.011 | −0.082 | +0.1418 | +0.0090 | +0.0660 | +0.0089 | +0.0637 | +0.0049 | 0.765 / 0.837 |
| 2028 | F flags_only | 0 | −0.085 | −0.177 | +0.1523 | +0.0195 | +0.0765 | +0.0194 | +0.0694 | +0.0107 | 0.606 / 0.726 |
| 2028 | F full | 1 | 0.151 | +0.059 | +0.1264 | −0.0065 | +0.0506 | −0.0065 | +0.0552 | −0.0036 | 1 / 1 |
| 2028 | F gradient ε = 0.46 | 0.605 | 0.120 | +0.028 | +0.1292 | −0.0036 | +0.0546 | −0.0025 | +0.0565 | −0.0022 | 0.844 / 0.964 |
| 2028 | F gradient ε = 0.78 | 0.555 | 0.119 | +0.026 | +0.1293 | −0.0035 | +0.0546 | −0.0024 | +0.0566 | −0.0022 | 0.824 / 0.962 |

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
- **Gradient.** Cost rises, as F expects (larger awards are claimed more often): expenditure take-up rises to
  about 0.96. But the realised mean q' falls to 0.52 to 0.61, not "slightly below 0.75" as
  docs/dynamics/takeup.md predicts. The cause is the skew of entitlements among unflagged entitled
  households. In 2027 the weighted quantiles of E/E_ref are 0.02, 0.17, 0.60, 1.42 and 2.67 at the 10th, 25th,
  50th, 75th and 90th percentiles (`takeup_diagnostics.entitlement_over_e_ref_quantiles`). The small awards
  include in-work UC after a job found within three months: mean £1.9k against E_ref £4.2k. At the median,
  q' = 0.75 × 0.60^0.46 = 0.59, and the 19% (ε = 0.46) or 25% (ε = 0.78) capped at 1 cannot lift the mean
  back. So the gradient lowers caseload take-up (0.89 to 0.80–0.82) while raising expenditure take-up. Cost at
  ε = 0.78 is slightly below cost at ε = 0.46 (by £0.001bn to £0.002bn), because the larger elasticity
  removes more small claims than it adds pounds. With the gradient on, each year is a fresh decision: F's
  carry-forward is not applied, because the engine does not keep the joint state history it needs. Open for
  Fable.
- **Not scoreable from the saved arrays:** F's JSA age cap of 67 (`jsa_upper_age`). It changes JSA eligibility
  inside the runs, so it needs new runs, which were not made.

## Immediate re-employment share j (`--immediate-share`)

Rescored from the same arrays with no new simulations: `run_path.py --path linear --years 2027 2028 --summarise
--closure <round4|a> --immediate-share <j>`. Outputs go to `../linear_exposure_hazard-idefault-all-jsaunemployed-j<j>_pairK4_risk_u4_<closure>_summary.json`
for j = 0.253 (estimated from the LFS re-employment rate at the default inactive share) and j = 0.421 (calibrated
to Upward and Wright's year-1 loss). Results and caveats are in GATES.md, "Immediate re-employment and gate UW".
At j = 0.253, round-4 cost falls from 0.270 to 0.123 (2027) and from 0.092 to −0.096 (2028), and BHC poverty from
+0.102 to +0.077 and from +0.133 to +0.094. Closure (b) needs new arrays at j > 0. Not Fable-reviewed.
