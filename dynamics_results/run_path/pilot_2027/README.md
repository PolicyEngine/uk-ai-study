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
