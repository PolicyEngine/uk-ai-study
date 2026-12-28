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

The author's decisions of 20 December 2026, including the evidence decisions made later that day. This replaces "Main
case" above for every new run; the sections above record the earlier runs, on the earlier data build. `run_path.py --preset
main2026` sets everything in this table. Numbers shared with the static model are read from `statesim/evidence.py`
(`uk_ai_study/dynamics/maincase.py`), so a change there reaches both models.

| Setting | Main case | Source | Shown beside it | New runs? |
|---|---|---|---|---|
| Path | 0.7% of baseline employees a year, 2027-28 to 2031-32 (3.5% by the end) | 7% in total: Briggs and Kodnani (Goldman Sachs, 2023), a US illustration. Spreading it evenly over ten years is our choice | Survey path: 1.36% after three years, then the same pace (2.3% by 2031-32; years 4-5 are our extrapolation). Yotzov et al. (2026), table 4, firms in the Bank of England's Decision Maker Panel. **Being confirmed** | No |
| Public employees' odds of job loss | Half those of private employees in the same occupation | Fontaine et al. (2019), IZA DP 12579, section 5.1 and figure 5 (LFS 2003-2018). Ordinary job loss, not AI | 0 and 1 | No |
| Survivors' pay | No change | No source supports a size | Moves by up to 2% between occupations, netting to zero. The size is the bound in Humlum and Vestergaard (2025); the spread across occupations is our illustration | Yes |
| Pay on re-employment | 10.6% lower | Upward and Wright (2019), table 7, year 1 (UK, 1991-2007). Applied in every year. **Being confirmed** | 14.5% (same table, years 1-3); 0 as a limit | Yes, 154 of 212 a year |
| AI cost | Both ends: free (κ 1) and 70% of the labour cost saved (κ 0.3) | κ 0.3 is an analogy with robots (Acemoglu 2025, citing Acemoglu and Restrepo 2020); κ 1 is a bound | | No |
| What firms save | Both: the pay lost in the year (`net`), and the full cost of every job displaced to date (`displaced`) | Two assumptions, not estimates | | No |
| Corporation tax | 25% | UK main rate since April 2023 | | No |
| Payout of profit after tax | 0.5 | Our choice, within the 0.36-0.82 we build from ONS sector accounts (`closure.md`) | | No |
| Dividends reaching UK households | 0.25 | ONS, Ownership of UK quoted shares 2024, table 8 | 0.12 (held directly by individuals) and 0.35 (household share of household plus overseas receipts, 2023-25) | No |
| Price pass-through | 0 | Assumption | 15% in every year: an analogy with the OBR's split of the rise in employer NICs, as reported by the IFS (Delestre, 31 October 2024, slide 11: 61% wages, 15% prices, 24% profits). Nobody is credited with the lower prices | No |
| Re-employed at once (j) | 0.244 | Solved so that 38.8% are back in work within three months: ONS RED02, Q2 2014 to Q1 2018 (`spells.md`) | 0.145 and 0.306 | No |
| Exits that leave the labour force | 0.253 | ONS X02 and UNEM01, 2025 (`spells.md`) | 0 (j 0.180) and 0.412 (j 0.279) | No |
| Unemployment spells | Exit rates fitted to ONS UNEM01, 2025 | | The static model's spells | No |
| Universal Credit take-up | 72% of those entitled (q' 0.420); a claim carries on while entitled | DWP, income-related benefits take-up, FYE 2025 | Survey flags only, 77% in our data (q' 0.51), 100% | No |
| New-style JSA take-up | 21% | IFS Green Budget 2025, chapter 8, table 8.4; the IFS expects the true rate to be higher. No official estimate exists | 56%: income-based JSA, an analogue (DWP, income-related benefits take-up 2015/16, PDF p. 9); 0 and 100% as limits | No |
| New-style JSA amount | £98.90 and £78.30 a week in 2027-28, 26 weeks a spell | DWP proposed rates, 11 November 2026 | | Yes |
| JSA in later years | CPI, rounded to 5p: £107.25 and £84.95 in 2031-32 | The model's OBR CPI index, as used for real terms; the law uses September CPI | | Yes |
| JSA pension disregard | £50 a week, not raised | JSA Regulations 2013 (SI 2013/378), reg. 51(1), the new-style scheme, as in the static model; checked on legislation.gov.uk, 21 Dec 2026 | | Yes |
| Job losses that are people not hired | 0 | Assumption | Two-thirds: UK firms that expect AI job cuts expect about two-thirds to come from hiring fewer people (Yotzov et al. 2026, PDF p. 17; all ages, the firm's own cuts, half of the sample) | No |
| National Insurance | On each month's pay, for people out of work part of a year (`ni_basis` "period", `statesim/ni.py`) | Social Security (Contributions) Regulations 2001, regs 2 and 3; rates and thresholds of each year from the model | `ni_basis` "annual", the model's own charge and the results before 27 December 2026 (`dynamics_results/checks/ni_basis.json`) | No |
| Data | `uk-frs-calibration-attempt-20261211T015746Z-e735f9c8` | | | |

**National Insurance by pay period.** The runs charge Class 1 on annual pay. For each displaced member of a household who is
out of work 3, 6 or 9 months of a year, at any lag, scoring adds the difference to the government's balance and takes the
employee part from household income. People back at work all year at lower pay have no difference, nor do people out all year.
On the `net` base the employer NI firms save is the NI the Exchequer loses, state by state; from 2029-30 it includes the NI the
model charges on salary-sacrificed pension contributions above £2,000 a year. The `displaced` base credits the whole employer NI
of the job on either basis. `analysis/dynamics/ni_check.py` compares the two sides (gate: 1%; the two sides differ by 0.1% in 2027-28 and 2028-29 and by under 0.5% from 2029-30, where crediting NI on salary-sacrificed contributions pro rata to months out of work is an approximation). The earlier closures (round4, a, b,
c), the pilot, the gates and the backcast keep the annual charge.

Net cost is taxes and benefits, less corporation tax on the extra profit, less employer NI on public pay (which government
pays to itself). Public pay saved is a separate line, as in the static model.

**Why one set of runs covers both paths and every public ratio.** A run fixes who in a household has no job. How likely
that is enters only when scoring. With no change in survivors' pay, path and public ratio therefore touch no input of a run.
They could only have changed the order of household members that the masks refer to, so the order is fixed once: by the
odds at the main public ratio. Any fixed order gives correct weights; at another ratio it can only
widen the coverage gap, which every row reports. Tests compare the arrays of the two paths file by file, and the results at ratios 0
and 1 with results from runs made for those ratios. The pay-rule scenarios do depend on both, so the driver
refuses to score them on another path or ratio.

**People not hired.** The source does not say who they are. We split everyone's probability of job loss in the same
proportion, two-thirds not hired and one-third laid off, in every occupation and at every age. Nobody enters the
cross-section, so an employee in the same position stands in for the person not hired. The only difference from a layoff is that the
person not hired gets no new-style JSA, so the row equals the main case with JSA take-up cut to a third. These parts have no
source of their own:

- no JSA: someone who worked recently could have the contributions for it;
- the pay lost is the stand-in's whole pay, although someone not hired may have had another job, or none, before;
- the same time out of work, share re-employed at once, share leaving the labour force, pay cut on re-employment and Universal
  Credit take-up as people laid off; these are measured for the unemployed or the displaced, not for people not hired.

`youth_hiring.md` records the earlier version for 16-24s, which the main case no longer uses.

**Other pay cuts on re-employment** change nothing in runs where displaced people have no pay all year. A penalty set copies
those 58 runs a year from a finished set if the settings, data build, model version and person arrays all agree, and lists them in
`reused.json`.

**Checks against the static model.** With one 7% cohort and the static spells, the driver makes the same runs and gives
the same cost, poverty, Gini and account as `statesim.evidence` (`src_f100` and `src_f115`, on a made-up population). On real person
arrays the account equals the static one to a fraction of a penny at public ratios 0, 0.5 and 1. The 21 real runs made
under the earlier settings matched the static arrays exactly; so did the 21 runs under these settings
(22 Dec 2026, `dynamics_results/checks/one_cohort_against_static.json`). Scored as one 7% cohort with the static spells, the
main-case runs of 2027-28 give £8.227bn against £8.216bn with AI free (`one_cohort_scored.json`).

**Coverage (gate G2, limit 1%),** 2031-32, from `--plan` on the real data
(saved in commit ad71ad3):

| Job losses left out | Even path, one pair | Even path, all three pairs | Survey path, one pair | Survey path, all three pairs |
|---|---|---|---|---|
| Main | 0.54% | 0.17% | 0.38% | 0.13% |
| Public ratio 0 | 0.52% | 0.16% | 0.36% | 0.12% |
| Public ratio 1 | 0.56% | 0.18% | 0.39% | 0.14% |

The not-hired row displaces the same people as the main case, so its gap is the main one. One pair would now pass in every row;
all three pairs (`pairs3`) is the author's choice and leaves out a third as much.

**Dividend factors** are 1.00 and 1.15, as in the static model. Profit is never negative when survivors' pay does not
change, so no factor is below 1.00; the largest was 1.10 at UK share 0.5, and the rows now stop at 0.35. Interpolating between
them leaves a small error that grows with the distance from 1.00. `interpolation_error_no_eligible_bn` is zero by construction
and does not measure it.

**Runs,** at 42 seconds each (the logged time with two processes; 26 seconds was logged alone):

| Array set | Runs a year | Five years | Hours |
|---|---|---|---|
| Main case, both paths | 212 | 1,060 | 12.4 |
| Each other pay cut on re-employment (14.5%, 0), both paths | 154 | 770 | 9.0 |
| Pay moves between occupations, for each path | 212 | 1,060 | 12.4 |

Scoring adds several minutes a year. Arrays take about 3 GB a set.

```
python analysis/dynamics/run_path.py --preset main2026 --families            # array sets, run counts, rows; loads no data
python analysis/dynamics/run_path.py --preset main2026 --years 2031 --plan   # coverage, account, dividend factors
# quick check on real data once the static src_f100 arrays exist: 21 runs, compared one by one
python analysis/dynamics/run_path.py --preset main2026 --rank person --years 2027 --max-runs 21
python analysis/dynamics/run_path.py --preset main2026 --rank person --years 2027 --compare-static ~/uk-ai-study-rescue/state-arrays-new/src_f100
# all five years, both paths; commits and pushes the results after each year (--dry-run first shows the commands)
bash analysis/dynamics/main_runs.sh HEAVY_WRAPPER PYTHON BRANCH
bash analysis/dynamics/main_runs.sh HEAVY_WRAPPER PYTHON BRANCH --penalty 0.145   # scenario set; run after the main one
```

**Safe to stop at any moment.** Every file is written in one step, and a restart makes only what is missing or damaged.
The directory name carries the data build, the pay rule and the penalty. `plan.json` records the build, the model version and every
setting the arrays depend on, and the driver stops if any of them, or the person arrays, differ. If a sourced number changes
before the runs end, a new penalty goes to a new directory, and a new JSA rate, disregard or public ratio is refused in the old one.
A new survey number only needs scoring again. Each finished year is scored at once into
`dynamics_results/run_path/main2026/`, one file a path (aggregates only), and `main_runs.sh` commits and pushes that folder alone. It does not push if unpushed commits change
any other file, and a failed push or a scoring error does not stop the runs; files scored under other settings
are replaced. The earlier modes of `run_path.py` refuse to continue arrays without a matching build record.
