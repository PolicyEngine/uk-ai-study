# Long runs: settings fixed before they start

Written on 11 December 2026, before any year after 2028 was simulated. The 2027 and 2028 pilots had been seen, and
closure (c) was chosen after seeing the first of them, so this is a fixed plan and not a pre-registration of the method.

## What is run

| | |
|---|---|
| Path | Linear, 0.7% of baseline employees a year, risk ranks, K = 4, pair masks |
| Years | **2027-28 to 2029-30.** The author cut the list on 11 December 2026, before the start; 2030-31, 2031-32 and 2036-37 (projection at constant 2032 policy and prices) are planned but not approved |
| Array sets | `uc-rk0.045` (κ 0.3, ρ 0.15; also scores κ 1, ρ 0.045) and `uc-rk0.15` (κ 1, ρ 0.15) |
| Dividend factors | 0.95 and 1.20, interpolated; a year outside this range is an error (G6) |
| New simulations | 143 per set for 2029: 142 state runs and one baseline. Each later year would add the same. 2027 and 2028 exist and do not depend on the scoring settings below |

```
bash analysis/dynamics/long_run.sh HEAVY_WRAPPER PYTHON BRANCH 2029
```

## Main case

Closure (c), always shown as two ends: **κ 0.3** (AI costs 70% of the wages saved) and **κ 1** (AI costs nothing), both at
ρ 0.15, payout 0.5, UK-household share 0.25, price pass-through rising to 0.3 by 2031.

| Setting | Main | Shown beside it, one at a time, at both ends of κ unless stated |
|---|---|---|
| Re-employed at once (j) | 0.244 | 0.306 and 0.145 |
| Share of exits that leave the labour force | 0.253 | 0 (j 0.180) and raw X02, 0.412 (j 0.279) |
| Take-up of Universal Credit | q' 0.75, about 88% of those entitled | DWP caseload, 72% (`--takeup f --takeup-setting dwp_caseload_fye2025`) |
| UK-household share of dividends | 0.25 | 0.5 |
| Worker share with free AI (κ 1 only) | ρ 0.15 | ρ 0.045, which holds survivor pay at the κ 0.3 level |

j is solved again for each inactive share, so that the model's re-employment rate stays at the observed 38.8%. Every row in
this table is scored from the same two array sets. Round 4 and closure (a) are shown for 2027 and 2028 only: their arrays
are not extended.

## How results are reported

1. **Cost** leads: net cost in 2027-28 prices (model CPI, `--real-terms 2027`), both ends of κ together, with the
   household-bootstrap standard error and the split into job loss, survivor pay, dividends and corporation tax
   (`year_diagnostics.py`). The first line of the split compares with everyone keeping their job, so no separate run is needed.
2. **2036-37**, if it is run, is a projection: a separate row, never joined to the first five years in a trend or a total.
3. **Poverty** always carries its standard error and the result without the single most influential household, with this
   wording: levels are not validated; against 2008-10 the model overstates the rise; read differences between scenarios.
4. **The unemployed and inactive stocks** are printed for every year.
5. **The size of the shock** is stated next to the headline: about +0.2 points on unemployment
   (59,000 people in 2027-28, 82,000 in 2031-32 and 85,000 in 2036-37), against +1.4 points in the OBR scenario.

## Checks before anything is reported

Every file opens and is finite; coverage gap under 1% (G2); dividend factors in range (G6); one pay factor (G8); household
weights sum to one (U1); the 2027 and 2028 rows reproduce `dynamics_results/run_path/long_run/2027_2028_*.json`.

**On failure or a surprising result:** record it here and diagnose it. Do not change a setting in the main column. A change needs
the author's decision, and the original row stays in the table.

## Not in these runs

Two choices are built into the arrays and would need new runs to change: the 10% pay penalty on re-employment, which also
applies to people re-employed at once, and the saving base. **The saving base was confirmed by the author before the start:**
firms save the full yearly cost of every job displaced to date, also after the worker finds another job (about £140bn in
2036-37, against about £22bn of lost pay). It is why κ 1 is a net gain to the government. People re-employed at once get the
same take-up mix as everyone else displaced, worth £0.005-0.01bn in 2027. Round 4 and (a) cannot be recovered from these
arrays after 2028; a third set would be 572 runs.

Also left out: ageing and new entrants, hiring, partners' labour supply, running down savings, demand effects, new jobs, and re-displacement.
The interpolation between dividend factors understates the cost by about £0.02bn a year.
