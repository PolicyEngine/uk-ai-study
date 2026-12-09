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
