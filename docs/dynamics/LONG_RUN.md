# Long runs: settings fixed before they start

Written on 11 December 2026, before any year after 2028 was simulated. The 2027 and 2028 pilots had been seen, and
closure (c) was chosen after seeing the first of them, so this is a fixed plan and not a pre-registration of the method.

## What is run

| | |
|---|---|
| Path | Linear, 0.7% of all baseline employees a year (about 204,000 people), drawn from private employees only, so about 0.87% of private employees a year; risk ranks, K = 4, pair masks. The size follows Briggs and Kodnani (Goldman Sachs, 2023), a US illustration, applied from 2027; it is a scenario, not a forecast |
| Years | **2027-28 to 2029-30.** The author cut the list on 11 December 2026, before the start; 2030-31, 2031-32 and 2036-37 (projection at constant 2032 policy and prices) are planned but not approved |
| Array sets | `uc-rk0.045` (κ 0.3, ρ 0.15; also scores κ 1, ρ 0.045) and `uc-rk0.15` (κ 1, ρ 0.15) |
| Dividend factors | 0.95 and 1.20, interpolated; a year outside this range is an error (G6) |
| New simulations | 143 per set for 2029: 142 state runs and one baseline. Each later year would add the same. 2027 and 2028 exist and do not depend on the scoring settings below |

```
bash analysis/dynamics/long_run.sh HEAVY_WRAPPER PYTHON BRANCH 2029
```

## Main case

Closure (c), always shown as two ends: **κ 0.3** (AI costs 70% of the wages saved) and **κ 1** (AI costs nothing, an upper bound on the gain to firms), both at
ρ 0.15, payout 0.5, UK-household share 0.25, price pass-through rising to 0.3 by 2031.

| Setting | Main | Shown beside it, one at a time, at both ends of κ unless stated |
|---|---|---|
| Re-employed at once (j) | 0.244 | 0.306 and 0.145 |
| Share of exits that leave the labour force | 0.253 | 0 (j 0.180) and raw X02, 0.412 (j 0.279) |
| Take-up of Universal Credit | q' 0.75, about 88% of those entitled | DWP caseload take-up of UC (or equivalent), 72% (`--takeup f --takeup-setting dwp_caseload_fye2025`) |
| UK-household share of dividends | 0.25 | 0.5 |
| Worker share with free AI (κ 1 only) | ρ 0.15 | ρ 0.045, which holds survivor pay at the κ 0.3 level |

j is solved again for each inactive share, so that the model's re-employment rate stays at the observed 38.8% (our mean of the 16 quarterly rates): the share of
people made redundant in the last three months who are in work at interview (ONS RED02, Q2 2014-Q1 2018, discontinued in
2018; 30.9% in 2008-13, which j 0.145 matches). It is not a one-year rate, and j itself is backed out, not observed. Every row in
this table is scored from the same two array sets. Round 4 and closure (a) are shown for 2027 and 2028 only: their arrays
are not extended.

## How results are reported

1. **Cost** leads: net cost in 2027-28 prices (model CPI, `--real-terms 2027`), both ends of κ together, with the
   household-bootstrap standard error and the split into job loss, survivor pay, dividends and corporation tax
   (`year_diagnostics.py`). The first line of the split compares with everyone keeping their job, so no separate run is needed.
2. **2036-37**, if it is run, is a projection: a separate row, never joined to the first five years in a trend or a total.
3. **Poverty** is absolute (fixed line: the baseline line, frozen). It always carries its standard error and the result without the single most influential household, with this
   wording: levels are not validated; against 2007-08 to 2010-11 the model overstates the rise; read differences between scenarios. The standard errors cover sampling only; the rows beside the main case are the model uncertainty, and the larger of the two.
4. **The unemployed and inactive stocks** are printed for every year.
5. **The size of the shock** is stated next to the headline: about +0.2 points on unemployment
   (59,000 people in 2027-28, 82,000 in 2031-32 and 85,000 in 2036-37), against a 1.4-point rise in the equilibrium rate (4.1% to 5.5%) in the OBR scenario.

## Checks before anything is reported

Every file opens and is finite; coverage gap under 1% (G2); dividend factors in range (G6); one pay factor (G8); household
weights sum to one (U1); the 2027 and 2028 rows reproduce `dynamics_results/run_path/long_run/2027_2028_*.json`.

**On failure or a surprising result:** record it here and diagnose it. Do not change a setting in the main column. A change needs
the author's decision, and the original row stays in the table.

## Not in these runs

The 10% pay penalty on re-employment, which also applies to people re-employed at once, is built into the arrays and would
need new runs to change. **The saving base was confirmed by the author before the start:** firms save the full yearly cost of
every job displaced to date, also after the worker finds another job. It is why κ 1 is a net gain to the government. The
literature review of 12 December 2026 showed this assumes every re-filled job is new output; the output-neutral row below
removes that, with no new runs. People re-employed at once get the
same take-up mix as everyone else displaced, worth £0.005-0.01bn in 2027. Round 4 and (a) cannot be recovered from these
arrays after 2028; a third set would be 572 runs.

Also left out: ageing and new entrants, partners' labour supply (UK evidence shows almost no response), running down savings,
demand effects, new jobs and tasks, displacement chains (re-employed workers taking other people's jobs), re-displacement,
the self-employed, and profit shifting except as the memo below. "No macro feedback" is not quite right: the main saving
base implies that the economy absorbs everyone it displaces. Item I (youth hiring) is scored separately (`youth_hiring.md`).
The interpolation between dividend factors understates the cost by about £0.02bn a year.


## Robustness rows from the literature review (12 December 2026, no new simulations)

`analysis/dynamics/robustness_score.py`; full rows in `dynamics_results/run_path/robustness/results.json` (aggregates
only). 2027-28 prices; a minus sign is a gain to the government. Review: `docs/dynamics/literature/review_2026-12-12.md`;
checked by Fable 5.2 the same day.

**Output-neutral saving base.** Firms are credited only with the labour cost lost in the year (`saving_base="net"`): months
out of work plus the pay penalty, not jobs re-filled elsewhere. It uses the same assumption as the OBR's displacement
scenario, that GDP is unchanged (EFO March 2026, Box 2.2 for the scenario; para 6.18 for the fiscal effect: borrowing up by an average of £9bn a year); the OBR's scenario is otherwise
different (larger shock, no re-employment or survivor pay).

| Net cost, £bn | 2027-28 | 2028-29 | 2029-30 |
|---|---|---|---|
| κ 0.3, main | 1.23 | 1.49 | 1.70 |
| κ 0.3, output-neutral, survivor pay held | 1.80 | 2.75 | 3.59 |
| κ 1, main | −1.45 | −3.60 | −5.50 |
| κ 1, output-neutral, survivor pay held (ρ 0.33, 0.43, 0.51) | 0.46 | 0.62 | 0.81 |
| κ 1, output-neutral, ρ 0.10, 0.13, 0.15 (from the `uc-rk0.045` arrays) | 0.71 | 1.18 | 1.74 |
| κ 0.3, corporation tax less 15.3% for profit shifting (memo) | 1.35 | 1.71 | 2.00 |
| κ 1, corporation tax less 15.3% for profit shifting (memo) | −1.06 | −2.86 | −4.48 |

- In 2029-30 the main case credits firms with £37.0bn of labour cost; the output-neutral base credits £11.0bn.
- **With an output-neutral base, AI is a cost to the government even when it is free to run:** £0.8bn to £1.7bn in
  2029-30. Holding survivor pay gives the lower figure; at ρ near 0.15 survivors get less, firms more, and wages are taxed
  more heavily than profit, so the cost is higher.
- Only the κ 1 rows have a clean reading. At κ 0.3 the output-neutral row also shrinks the AI bill, to 70% of the labour cost
  lost (£7.7bn in 2029-30, against £25.9bn in the main case), so it is not a bound.
- Absolute BHC poverty is the same under both bases (survivor pay is held); AHC moves by under 0.01 points. The income
  outputs do change: at κ 1 the net fall in household income in 2029-30 is £0.91bn on the main base and £2.22bn
  output-neutral.
- Profit shifting cost the UK 18% of the corporation tax it collected in 2015 (Tørsløv, Wier and Zucman, April 2022
  working-paper version, Table 3); as a haircut on the model's tax before shifting that is 0.18/1.18 = 15.3%. Dividends are
  left unchanged.

**Poverty by household type, 2029-30, absolute BHC, points** (`distribution.py`; children are under 16, so not the HBAI
definition, which also counts dependent 16-19s; pensioners 66 or over, approximate):

| | Children | Working age, with children | Working age, no children | Pensioners | Relative line, BHC (memo) |
|---|---|---|---|---|---|
| κ 0.3 | +0.21 | +0.21 | +0.15 | +0.02 | +0.02 |
| κ 1 | +0.17 | +0.20 | +0.13 | −0.01 | +0.04 |

- On a relative line poverty barely moves, because the line falls with the median (−0.3% at κ 0.3). AHC relative poverty
  falls slightly: −0.02 points at κ 0.3.
- Mean equivalised income by baseline decile changes from +0.05% in the bottom decile to −0.36% in the top at κ 0.3,
  because displaced workers are better paid than average.
- The net fall in household net income over all households (losses of the displaced less gains to survivors and
  shareholders) is about £6,600 a year per person displaced to date at κ 0.3, and £1,500 at κ 1. It is not the loss borne
  by displaced households.

**Who is displaced to date, 2029-30:** 9% aged 16-24, 61% 25-49 and 30% 50 or over; with item I at s = 0.25, 32%, 46%
and 23%.

**Item I with ages 22-24 only**, at s = 0.25, costs £1.34bn (κ 0.3) and −£5.16bn (κ 1) in 2029-30, against £1.30bn and
−£5.10bn for 16-24. Sex and region need the person table and are not in the saved arrays.

## Main case aligned with the static model, 20 Dec 2026

The author's decisions of 20 December 2026. This replaces "Main case" above for every new run; the sections above record
the earlier runs, on the earlier data build. `run_path.py --preset main2026` sets everything in this table, and
`statesim/evidence.py` is called for the static rules, not copied (`uk_ai_study/dynamics/maincase.py`).

| Setting | Main case | Shown beside it | New runs? |
|---|---|---|---|
| Path | Linear, 0.7% of baseline employees a year, 2027-28 to 2031-32 (3.5% displaced by the end) | Front-loaded (logistic; 5.6% by 2031-32) | Yes |
| Who can lose a job | All employees; public at the private rate in the same occupation | Private only | Yes |
| Survivors' pay | Net zero by occupation among private survivors; largest major-group change 2% in every year | Survivors get ρ = 0.15 of the saving (one set for each κ); cap growing with displacement | Yes |
| Pay on re-employment | 10% lower | 0 and 20% lower | Yes |
| AI cost | Both ends: free (κ 1) and 70% of the labour cost saved (κ 0.3) | | No |
| What firms save | Both: the pay lost in the year (`net`), and the full cost of every job displaced to date (`displaced`) | | No |
| Corporation tax, payout, UK-household share | 25%, 0.5, 0.25 | Share 0.1 and 0.5 | No |
| Price pass-through | 0 | 30%, phased in over four years | No |
| Re-employed at once (j) | 0.244 | 0.145 and 0.306 | No |
| Exits that leave the labour force | 0.253 | 0 (j 0.180) and 0.412 (j 0.279) | No |
| Universal Credit take-up | q' 0.51, about 77% of those entitled; a claim carries on while entitled | Survey flags, 72% and 100% | No |
| New-style JSA | 2027-28 rates (£98.90 and £78.30 a week) less occupational pension; 60% claim; 26 weeks a spell | 0, 40%, 90% and 100% claim | No |
| Job losses that are young people not hired | 0.25 (no JSA) | 0 and 0.5 | No |
| Spells | ONS UNEM01 hazards | The static model's spells | No |
| Data | `uk-frs-calibration-attempt-20261211T015746Z-e735f9c8` | | |

Net cost is taxes and benefits, less corporation tax on the extra profit, less employer NI on public pay (which government
pays to itself). Public pay saved is a separate line, as in the static model.

**Checks against the static model.** With one 7% cohort, the static spells, j = 0, nobody inactive and no youth share, the
driver makes the same runs and gives the same cost, poverty, Gini and account as `statesim.evidence`
(`tests/dynamics/test_dyn_main_driver.py`, on a made-up population). On the static model's own saved runs (`ev_occ_f100`
and `ev_occ_f115`), the scoring code gives the published static results (£9.82bn and £18.01bn, with poverty and the Gini) to
rounding error, and survivor pay is identical person by person. No new simulation has been run yet.

**Runs.** 212 a year: 141 at dividend factor 1.00 and 71 at 1.20. A path is 1,060 runs; both paths are 2,120. The logs show 26 seconds
a run on the current build with one process, and 42 seconds with two at a time: about 1.5 to 2.5 hours a year, 8 to 12
hours a path, and 15 to 25 hours for both. Scoring adds about four minutes a year. Arrays take about 3 GB a path.

```
python analysis/dynamics/run_path.py --preset main2026 --families       # array sets, run counts, scoring rows; loads no data
# quick check on real data, 21 runs, about 10 minutes: the same runs as the static model, compared one by one
python analysis/dynamics/run_path.py --preset main2026 --path single_cohort --rank person --max-runs 21
python analysis/dynamics/run_path.py --preset main2026 --path single_cohort --rank person --compare-static ~/uk-ai-study-rescue/state-arrays-new/ev_occ_f100
python analysis/dynamics/run_path.py --preset main2026 --years 2027     # first year of the main case
python analysis/dynamics/run_path.py --preset main2026                  # all five years, even path
python analysis/dynamics/run_path.py --preset main2026 --path logistic  # all five years, front-loaded path
```

**Choices made here, for the author to check**

- **Dividend factors 1.00 and 1.20, with no extra run.** The error noted in PR #47 comes from bracketing at 0.95. With
  survivor pay netting to zero, profit is never negative, so 1.00 can be the lower end: it is one of the two
  factors, not a third. This makes the error smaller but does not remove it: it grows with the distance from 1.00, and the
  main rows lie between 1.00 and 1.07. The diagnostic `interpolation_error_no_eligible_bn` is now zero by construction, so it
  does not measure what is left. The static model uses 1.15 as the upper end; the largest row here (UK share 0.5,
  front-loaded, 2031-32) reaches 1.13.
- **All pairs of a household's three highest-risk members** (`pairs3`), not one pair. With public employees at risk and the
  youth share, one pair leaves 1.1% (even path) and 1.7% (front-loaded) of job losses out by 2031-32, above the 1% limit of gate
  G2. `pairs3` leaves 0.4% and 0.6%, and 0.97% in the widest row (youth 0.5, front-loaded). It adds 60 runs a year.
- **The 2% cap applies in full from the first year**, as the static rule is written, although only 0.7% of employees have
  been displaced by then. `--pay-cap-path cumulative` grows it to 2% at 7% displaced; it needs its own runs.
- **JSA stays at the 2027-28 rates in every year**, as the model itself holds the 2026-27 rates flat, while other benefits
  rise. This understates JSA slightly from 2028-29.
- **Survivor pay is set before the youth share**, so every youth row can use the same runs. With the youth share at 0.25
  it nets to £0.01bn to £0.05bn a year, not exactly zero; the account includes it.
- **The 72% row uses the static model's q' (0.404)**, which was worked out with the earlier build's flag rate (0.530). With the current rate
  (0.517) it would be 0.420.
- **Young public employees can be the people not hired**, because public employers are in the main case.

**Safe to stop at any moment.** Every file is written in one step, and a restart makes only what is missing or damaged.
The directory name carries the data build. `plan.json` records the build, the model version and every setting the arrays depend on,
and the driver stops if any of them, or the person arrays, differ. Each finished year is scored at once into
`dynamics_results/run_path/main2026/` (aggregates only), ready to commit. The earlier modes of `run_path.py` now also refuse to
continue arrays without a matching build record, which includes everything made before today.
