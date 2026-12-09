# Item C: spells, re-employment and exits to inactivity

Status: draft for review (issue #32). Code: `uk_ai_study/dynamics/spells.py`, optional
`uk_ai_study/dynamics/lfs_panels.py`, calibration report `analysis/dynamics/calibrate_spells.py`, tests
`tests/dynamics/test_dyn_spells.py`. Judgement calls were made by the delegated Fable 5.2 reviewer
(recorded below).

> **Flag for Paper A (round 4).** Round 4's `lost_pay_share` (0.436) treats every exit from unemployment in
> ONS UNEM01 as a new job. UNEM01 exits also include exits to economic inactivity. With the destination
> split below, year-1 lost pay share for a displaced worker rises to **0.561** at the default and
> **0.641** at the raw X02 share, 29 to 47 per cent above round 4. Within the range considered here
> (inactive share 0 to 0.412), round 4 is the lowest case. The fiscal and income effects do not scale
> one-for-one, because people who leave for inactivity have different benefit entitlements (no JSA; UC
> depends on the household). Do not quote a revised Paper A figure from this alone. Whether to change
> Paper A is the author's decision; this track changes no Paper A text.

## Interface

| Function | Returns |
|---|---|
| `state_probabilities(age_band, lag_months, *, hazard_scale=1, inactive_share=None, inactive_returns=True, never_return=0, immediate_share=0, window="2025")` | `{"out", "reemployed", "inactive"}`, summing to one; floats for a scalar lag, arrays otherwise (lags 0-240 months) |
| `immediate_share_from_reemployment_rate(rate, **kw)`, `immediate_share_for_loss(target, **kw)` | j estimated from the LFS re-employment rate of redundant workers, or calibrated to a year-1 lost-pay share (see "Immediate re-employment") |
| `pay_factor(lag_years, penalty=0.10, profile="flat")` | re-employment pay as a share of prior pay; `profile="upward_wright_2019"` is the optional profile |
| `expected_months(age_band, start, end, **kw)`, `months_unemployed(...)` | expected months in each state between two lags |
| `lost_pay_share(age_band, start, end, penalty=..., **kw)` | expected share of prior pay lost between two lags (unemployed and inactive months lose all pay) |
| `hazards(age_band, window)`, `stock_shares(...)`, `x02_split(window)`, `derived_inactive_share(window)` | calibration pieces |

`age_band` is `"all"`, `"16-24"`, `"25-49"`, `"50+"`, `"16-17"` or `"18-24"` (both pooled into 16-24), or an age.

## Model

- **Unemployment.** Monthly exit hazards are piecewise constant over 0-6, 6-12 and 12+ months of elapsed
  duration. The model reads the UNEM01 stock as a steady state: with constant inflow, the stock's
  elapsed-duration density is proportional to the inflow survival function S(t). The three hazards are then
  fitted exactly to the four stock shares (<6, 6-12, 12-24, 24+ months), the same method as round 4
  (`docs/referee/phase2-calibration.md`).
- **Destination.** A share `inactive_share` of every unemployment exit goes to inactivity and the rest to
  employment.
- **Returns from inactivity.** People flow back to employment, and to unemployment at duration zero, at the
  ONS X02 quarterly hazards for the whole inactive stock (I->E 6.6%, I->U 5.8% a quarter in 2025).
- **Re-employment** is absorbing. Repeat job loss is out of scope.
- **Solver.** Numerical integration on a 0.1-month grid with exact within-step exit probabilities. No random
  draws.

## Data (committed extracts)

- `uk_ai_study/dynamics/data/unem01_duration_stocks.csv` comes from ONS *UNEM01 SA: Unemployment by age and
  duration (seasonally adjusted)*, People sheet, file `unem01sanov2026.xls`, published 17 November 2026.
  - Source: <https://www.ons.gov.uk/employmentandlabourmarket/peoplenotinwork/unemployment/datasets/unemploymentbyageanddurationseasonallyadjustedunem01sa>.
  - Retrieved 8 December 2026; sha256 `861c40b8…424c495e` (full hash in the CSV header).
  - Contents: levels for up to 6 months, 6-12, over 12 and over 24 months, for 16+, 16-17, 18-24, 25-49
    and 50+, rolling periods from 2019.
  - Series codes are in the header. The workbook's code row is shifted by two columns for 18-24 and
    25-49, so the columns are mapped by header label.
  - Values are persons. The sheet header says thousands.
- `uk_ai_study/dynamics/data/x02_unemployment_flows.csv` comes from ONS *X02: Labour Force Survey flows
  estimates*, file `x02nov2026.xls`, published 17 November 2026.
  - Source: <https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/datasets/labourforcesurveyflowsestimatesx02>.
  - Retrieved 8 December 2026; sha256 `e3dcd3ff…2333f8`.
  - Contents: longitudinal hazard rates and levels, seasonally adjusted, ages 16-64.
  - ONS notes that this release's flows use a smaller dataset than usual.
- **How the extracts were made.** The project environment has no `.xls` reader, and item C adds no
  dependency. The workbooks were downloaded into a fresh directory outside the repository and exported
  sheet by sheet to CSV with an existing local `python-calamine` install, run with `python -I`. The
  `extract` mode of `analysis/dynamics/calibrate_spells.py` then wrote the committed files.

## Fitted values

**Central window.** It uses the 12 rolling UNEM01 periods labelled 2025 (Nov-Jan 2025 to Oct-Dec 2025) and
the four X02 quarters of 2025. On the November 2026 release this reproduces round 4 exactly. Shares are for
<6 / 6-12 / 12-24 / 24+ months; hazards for 0-6 / 6-12 / 12+.

| Band | UNEM01 stock shares (%) | Monthly exit hazards | Mean months unemployed in year 1 (s = 0) | Year-1 lost pay share, s = 0 / 0.253 / 0.412 |
|---|---|---|---|---|
| all (16+) | 59.1 / 17.8 / 12.9 / 10.2 | 0.206 / 0.192 / 0.068 | 4.48 | 0.436 / 0.561 / 0.641 |
| 16-24 | 64.4 / 16.5 / 13.3 / 5.8 | 0.301 / 0.116 / 0.100 | 3.49 | 0.362 / 0.501 / 0.590 |
| 25-49 | 57.6 / 18.4 / 12.6 / 11.4 | 0.171 / 0.218 / 0.062 | 4.96 | 0.472 / 0.590 / 0.665 |
| 50+ | 51.9 / 18.8 / 12.7 / 16.6 | 0.117 / 0.243 / 0.047 | 5.87 | 0.541 / 0.645 / 0.711 |

**Latest-12-month sensitivity** (`window="latest"`: UNEM01 to Jul-Sep 2026, X02 to Jul-Sep 2026):

- **all:** shares 55.7 / 18.7 / 14.6 / 11.0, hazards 0.192 / 0.167 / 0.070, 4.75 months.
- **Exits:** derived inactive share 0.206; raw X02 share 0.430.
- **Direction:** exit is slower in the first year than in the central case, which `hazard_scale` (0.5-1)
  covers.

**Destination split (X02, 2025 mean of four quarters).** These are quarterly hazards for ages 16-64:

| Flow | Quarterly hazard |
|---|---|
| U->E | 28.7% |
| U->I | 20.1% |
| Still unemployed | 50.9% |
| I->E | 6.6% |
| I->U | 5.8% |

- **Raw share** of unemployment exits going to inactivity: 20.1 / (28.7 + 20.1) = **0.412**.
- **Implied exit rate.** The UNEM01 hazards imply that 38.4% of the steady-state stock leaves within a
  quarter, against X02's 49.1% (1 − still unemployed; U->E + U->I is 48.7%, as the published hazards sum
  to 99.6%).
- **Default `inactive_share` = 0.253** (`derived_inactive_share`). It is computed as 1 − 28.7 / 38.4, so
  that the model's job-finding flow out of the stock equals the X02 U->E hazard, which is the
  better-measured flow.
  - The excess of X02's total exit over the UNEM01 figure is attributed to spurious U<->I transitions.
  - LFS flows overstate transitions, particularly between unemployment and inactivity, because
    misreported status accumulates across quarters (Gomes 2009, Bank of England Working Paper 367, p.8;
    published as Gomes 2012, *Labour Economics* 19(2), 165-175). An ONS statement on upward bias from
    response error was seen only second-hand and is **unverified**.
  - The I->U return rate is used at face value, although it is subject to the same misclassification.
- **Range [0, 0.412]:**
  - 0 is the round-4 reading.
  - 0.412 is raw X02.
  - Absorbing inactivity (`inactive_returns=False`) is shown only as a stress case: about 25-41% of the
    cohort would be permanently inactive, far from the evidence below.

State probabilities for the "all" band, with returns on:

| inactive_share | Re-employed at 6 / 12 / 24 / 60 / 120 months | Inactive at the same lags | Unemployed at 12 months |
|---|---|---|---|
| 0 (round 4) | 0.709 / 0.908 / 0.959 / 0.996 / 1.000 | 0 | 0.092 |
| 0.253 (default) | 0.546 / 0.729 / 0.832 / 0.958 / 0.996 | 0.155 / 0.165 / 0.113 / 0.033 / 0.004 | 0.106 |
| 0.412 (raw X02) | 0.443 / 0.612 / 0.742 / 0.923 / 0.990 | 0.253 / 0.273 / 0.194 / 0.063 / 0.009 | 0.115 |

**Note for the engine (wave 2).** With returns on, P(inactive) peaks at about 12 months and then falls as
people return. An engine that differences these stocks to get inflows must allow negative increments
(gross flows), not clip them. Through this module, "dynamics off" reproduces statesim's 0.436 to three
decimals (0.43621 vs 0.43592; the gap is statesim's binning of spells onto 0/3/6/9/12 months), so gates
need a tolerance of about 1e-3.

- **`never_return`** (off by default, 0-0.05) is a sensitivity for the years 6-10 projection band only. A
  share of the cohort whose every unemployment exit goes to permanent inactivity brackets Upward and
  Wright's ten-year non-employment components: unemployment 2, ill-health and mortality 0.5, other 2.2pp.

## Re-employment pay

- **Default:** a flat 10% penalty (`pay_factor` = 0.9 at every lag), range 0-20%.
- **Optional profile** `upward_wright_2019`: the matched (PSM) effect on monthly pay of the re-employed,
  Table 7 col. 2 of the accepted manuscript. Losses are 0.106 (<1 year), 0.145 (1-3), 0.119 (3-5), 0.112
  (5-7) and 0.101 (7-10, held thereafter).
- **No recovery profile:** the source shows a flat penalty with no clear recovery, so adding one would be
  unsupported.

## Immediate re-employment (j)

Added 2026-12-09 (branch `dynamics-immediate-reemployment`) after the literature review
(`labour_market.md`, issue 1) found the year-1 lost pay too high: 0.436 at inactive share 0 and 0.561 at the
default, against Upward and Wright's −0.367 (PSM) and −0.382 (FE). In the hazards-only model everyone starts
unemployed, so there are no job-to-job moves and no notice periods.

- **Model.** A share j of the displaced is re-employed at lag 0, at the usual re-employment pay, and draws no
  JSA. The rest follow the hazards: P = (1 − j) P_hazards + j (0, 1, 0), applied after `never_return`. The
  default is j = 0, which skips the step, so every earlier result is reproduced byte for byte. The engine has
  the same mix as `HazardDynamics.immediate_share` (`run_path.py --immediate-share`). Use one route only;
  passing both applies j twice.
- **Estimate from UK evidence (preferred).** The ONS LFS re-employment rate is the share of people made
  redundant in the three months before interview who are employed at interview. For 1998-99 to 2002-03 it was
  38.7, 36.3, 41.8, 40.6 and 40.3%, mean 39.5% (HC Deb 30 October 2003 vol 412 cc351-2W). Those years overlap
  Upward and Wright's BHPS sample. With redundancy dates uniform over the three months, the model's
  counterpart is the mean P(re-employed) over lags 0-3 months, j + (1 − j) R0. Netting off R0, the
  re-employment the hazards already give, yields:
  - **j = 0.190** at inactive share 0 (range 0.146-0.220 over the five years);
  - **j = 0.253** at the default share 0.253 (0.213-0.281);
  - **j = 0.287** at the raw X02 share (0.249-0.314).
- **Calibration (not estimation).** The j that makes year-1 lost pay equal −0.367 is 0.206, 0.421 and 0.507
  at the three shares (0.161, 0.389 and 0.479 for FE's −0.382). At share 0 the estimate and the calibration
  agree (0.190 against 0.206). At the default share they do not (0.253 against 0.421).
- **Unemployment-share check.** Upward and Wright report that more than 40% of the displaced are unemployed
  at three months. Their footnote 24 says this comes from interviews within three months, so the model's
  counterpart is mean P(unemployed) over months 0-3. Every j above meets it (0.43-0.61), except the calibrated
  j at the raw X02 share (0.37). The check therefore does not separate the estimated j from the calibrated
  one; the LFS rate does. The calibrated 0.421 implies 53% of redundant workers employed within three months,
  against the 36-42% measured. The year-1 overshoot at the default share with the LFS j (0.445 against
  0.367 ± 0.055) is within the definitional range of the target. See gate UW in GATES.md.
- **Newer data: RED02 has no re-employment rate (checked 2026-12-09).** RED02's URL slug still says
  "re-employment rates", but the current edition does not carry one. The file is `red02nov2026.xlsx`,
  released 17 November 2026, SHA-256 `c1516c74…fdb78f`, and the page is now titled "Redundancies by age,
  industry and region". Its seven sheets are a note plus redundancy levels and redundancy rates by age,
  industry and region of residence. The levels count people made redundant in the three months before
  interview. The rates divide that level by employees in the previous quarter, ×1,000. All are LFS, UK,
  not seasonally adjusted, Jan-Mar 2009 to Jul-Sep 2026, reweighted from Jan-Mar 2019. Searching every
  cell finds no re-employment series. Redundancy levels cannot stand in for one, because they say nothing
  about the job status of redundant people at interview. So no new j comes from RED02, and the 1998-2003
  estimates above stand.

  `analysis/dynamics/red02_immediate_share.py <xlsx>` records this, with the file's URL and hash, in
  `dynamics_results/run_path/red02_immediate_share.json`. The xlsx itself is not committed. The JSON also
  gives R0, the model's own mean P(re-employed) over months 0-3 at j = 0: 0.254, 0.191 and 0.152 at
  inactive shares 0, default and raw X02. A current rate then converts directly: j = (rate − R0) / (1 − R0).
  The script reproduces 0.190, 0.253 and 0.287 from the 1998-2003 mean. A current UK rate would need an
  ONS ad hoc or user-requested LFS table (redundant in the last three months by ILO status at interview),
  or the LFS microdata.
- **Caveats.**
  - The LFS measure includes voluntary redundancy.
  - "Employed" includes self-employment.
  - The interview month is assumed uniform over the three months.
  - R0 uses the 2025 UNEM01 hazards, not 1998-2003 ones.

## Literature (verified on the source named; never from memory)

| Source | What was verified | Where |
|---|---|---|
| Upward, R. and Wright, P. (2019), "Don't look down: the consequences of job loss in a flexible labour market", *Economica* 86(341), 166-200, doi:10.1111/ecca.12254. UK BHPS 1991-2007 | Fixed effects, Table 4: first-year pay including zeros −0.382 (col. 1), total income −0.330 (col. 6). Matched estimates, Table 7. Pay including zeros: −0.367 (<1 year), −0.230, −0.179, −0.172, −0.120 (7-10 years). Pay of the re-employed: −0.106, −0.145, −0.119, −0.112, −0.101. Total income: −0.310 in the first year, −0.105 at 7-10 years. Over 60% re-employed after one year and over 70% after two. Unemployment over 40% at three months and below 15% at 12. Ten-year employment gap about 8pp: unemployment 2, self-employment 3.3, ill-health and mortality 0.5, other 2.2. | Accepted manuscript (White Rose eprint 120329), Tables 4, 7, 8; GEP WP 2015/10, p.14. The typeset journal version was not seen. |
| Arulampalam, W. (2001), "Is unemployment really scarring? Effects of unemployment experiences on wages", *Economic Journal* 111(475), F585-F606 | Wage penalty on re-entry about 6%, rising to 14% after three years (journal abstract). In IZA DP 189, the penalty is about 12% after four years, with slow recovery. Men only, BHPS 1991-97. | EconPapers abstract; IZA DP 189, p.11 and p.18. The DOI is unverified. |
| Hijzen, A., Upward, R. and Wright, P. W. (2010), "The income losses of displaced workers", *Journal of Human Resources* 45(1), 243-269, doi:10.3368/jhr.45.1.243 | Income losses over the first five years of 18-35% a year for closures and 14-25% for mass layoffs, mostly from non-employment. | **Abstract only**; the article body is unverified. |
| Davis, S. J. and von Wachter, T. (2011), "Recessions and the costs of job loss", *Brookings Papers on Economic Activity*, Fall, 1-72 | Present-value losses of 1.4 vs 2.8 years of pre-displacement earnings, split by national unemployment rate (below 6% vs above 8%), not by expansion vs recession. Recession vs expansion: 2.50 vs 1.59 years (Table 1). Losses 10-20 years out of 15-20% for recession displacements and about 10% for expansion displacements. US. | Full paper (Brookings PDF), p.1, p.17, Table 1 p.21 |
| Braxton, J. C. and Taska, B. (2023), "Technological change and the consequences of job loss", *American Economic Review* 113(2), 279-316, doi:10.1257/aer.20210182 | Technological change accounts for 45% of the post-job-loss earnings decline. This share is a structural-model result. | Abstract and online appendix (Table A24); the main text was not seen. |
| Gomes, P. (2009), Bank of England WP 367; published 2012, *Labour Economics* 19(2) | LFS flows overstate transitions, particularly U<->I, through misclassification. Quarterly U->E hazard 27.8% and U->I 18.0% (1996-2007). | WP 367, p.8, p.12. The 2012 article was not opened. |

**Correction to the frozen round-4 note.** `docs/referee/phase2-calibration.md` summarises Upward and Wright
as "an immediate income loss of nearly 40 per cent and a long-run loss of about 10 per cent, driven mainly
by lower pay on re-employment". Against the manuscript, that summary needs three corrections:

- The ~40% is earnings including zeros (−0.367 matched, −0.382 fixed effects). First-year total income
  falls by about 31-33%.
- The ~10% long-run figure is total income (−0.105).
- "Mainly lower pay" holds only in the long run. In the first year most of the loss is non-employment.

The 10% re-employment penalty itself is well supported (−0.101 to −0.145 for the re-employed). That file is
frozen for this track, so this is flagged here and not edited there.

## Sanity checks (all in `tests/dynamics/test_dyn_spells.py`)

- **Round-4 reproduction:**
  - UNEM01 2025 shares 59.1 / 17.8 / 12.9 / 10.2.
  - Fitted hazards 0.206 / 0.192 / 0.068.
  - Mean months out in year 1: 4.48.
  - At s = 0, `lost_pay_share` equals `statesim.engine.lost_pay_share()` (0.436) to three decimals.
  - At s = 0, `state_probabilities` reproduces the round-4 survival curve.
- **Steady-state duration stock.** A constant inflow pushed through the cohort path reproduces the UNEM01
  shares, for every band.
- **Probabilities sum to one** for every band, option and window. Hazard scaling over ×0.5 to ×1 is
  strictly monotone: more scaling means fewer people still out and fewer months unemployed.
- **Age bands:**
  - 16-24 is the 16+ total minus 25-49 and 50+, because the 16-17 24+ cell is suppressed in 9 of 12
    periods. On the unsuppressed columns this residual equals the direct 16-17 + 18-24 sum (difference
    0.000).
  - Spells lengthen with age: 3.5 / 5.0 / 5.9 months.
  - h2 > h1 for 25-49 and 50+ is a reduced-form feature of a just-identified fit at the 6-month bin edge.
    Read the survival curve, not individual hazards, structurally.
- **Destination split.** The default makes the model's job-finding flow equal X02 U->E exactly.
- **Consistency with Upward and Wright** (a check, not a validation): at both 0.253 and 0.412, more than
  60% are re-employed at 12 months, more than 70% at 24, and fewer than 15% are unemployed at 12 months.
  - The round-4 reading (s = 0) gives 91% re-employed at 12 months, above that evidence.
  - Absorbing inactivity fails the long-run comparison.
  - The test cannot separate 0.25 from 0.41: the bounds are one-sided, BHPS interviews are annual, and the
    BHPS sample includes job-to-job movers.
- **LFS panel module.** It recovers known transition rates on a synthetic five-quarter panel.

## Caveats

- **Not a true steady state.** In 2025 the 16+ stock rose about 21% between the first and last periods,
  and the over-12-month stock rose about 50%. The exact fit is to a moving stock.
- **The inactive share is common across ages,** because X02 has no age split. It is probably too low for
  50+ (retirement, sickness) and the destination for 16-24 differs (education). No age-specific value is
  invented. The LFS-panel refinement measures it.
- **Returns from inactivity are understated for recent leavers.** They use the whole-inactive-stock X02
  rates.
- **Long-run non-employment goes to about zero by construction,** because re-employment is absorbing. The
  module is checked over 24 months; years 6-10 rely on the `never_return` sensitivity.
- **The UNEM01 duration distribution covers all unemployed people,** not displaced workers specifically
  (see the caveats in `phase2-calibration.md`).

## Optional LFS five-quarter refinement

`python analysis/dynamics/calibrate_spells.py --lfs-panels PATH [PATH ...]` runs this where the licensed
panels are available (UK Data Service; not on the author's laptop).

- **Inputs:** tab-separated panels; the LGWT* weight is auto-detected; INCAC05q codes: 1-4 employed, 5 ILO
  unemployed, 6+ inactive.
- **Populations reported, by age band:** all unemployed (comparable to X02) and recent job losers
  (employed at q-1, unemployed at q).
- **Output:** quarterly destinations and inactive share for each population.
- **Not yet done:** it is tested only on a synthetic panel, and its output does not yet feed
  `state_probabilities`. Wiring it in is a follow-up once real panels have been run.
- **Provenance:** patterns are reused from PolicyEngine/young-worker-nics `neet.py` and
  PolicyEngine/nics-exemption-inactive-employees `lfs.py`.

## Fable 5.2 judgement calls

1. **Default inactive share.** Derived at 0.253, with X02 return flows. The range is [0, 0.412]; absorbing
   inactivity is a stress case only. Upward and Wright is described as "consistent with", not "validated
   by".
2. **Age bands.** Exact, unconstrained fits are the dynamics default, with "all" kept as the round-4
   comparator. Pooling 16-17 by residual is accepted.
3. **Pay.** Flat 10% (range 0-20%), with the Upward and Wright profile as an option and no recovery.
4. **Window.** 2025 is central and the latest 12 months a sensitivity. The window is plumbed through every
   function.
5. **Inactivity returns.** These use X02 whole-stock rates and are not made stickier by default. An
   off-by-default `never_return` of 0-5pp is used only for years 6-10.
6. **Paper A flag.** Raised as a known round-4 limitation in this doc and the PR. Whether to change Paper A
   is the author's decision; this track changes no Paper A text.

A second Fable 5.2 review of the diff found no correctness defect in `spells.py`. It asked for three fixes,
now made: the extractor reproduces the committed CSV header, unsourced claims are cited or marked
unverified, and the Paper A flag wording is narrowed. Its non-blocking test and extraction suggestions
were also taken up: per-band steady-state tests, absorbing closed form, re-entry, the implied 16-17 check,
a hand-built job-loser panel, and labels checked in full.

## Round-4 central case rescored with exits to inactivity

`analysis/dynamics/spells_round4_rerun.py` recomputes round 4's year-one spell weights (run points 0/3/6/9/12 months) from `state_probabilities`, treating P(re-employed) as the distribution of time to the first job, and rescores the saved round-4 state arrays (`central_f100`/`central_f115`, exposure rule, q' = 0.75, closed account) through `statesim.results.evaluate`. No new simulation. Run 2026-12-08, revised after the Fable 5.2 review; output `dynamics_results/spells_round4/rerun.json`.

| Case | Inactive share | Lost pay | Cost £bn, JSA as round 4 | Cost £bn, zero JSA | Poverty BHC pp (round-4 JSA / zero JSA) | Gini pp | Corporation tax £bn | Dividend factor |
|---|---|---|---|---|---|---|---|---|
| Round 4 as published | 0 | 0.436 | 2.94 | 1.15 | 0.52 / 0.60 | 0.18 / 0.22 | 6.12 | 1.048 |
| Refit, no inactivity (check) | 0 | 0.436 | 2.95 | 1.15 | 0.52 / 0.60 | 0.18 / 0.22 | 6.13 | 1.048 |
| Default split | 0.253 | 0.561 | 3.62 | 1.50 | 0.91 / 1.01 | 0.37 / 0.42 | 9.97 | 1.078 |
| Raw X02 share | 0.412 | 0.641 | 4.04 | 1.72 | 1.16 / 1.29 | 0.48 / 0.55 | 12.41 | 1.097 |

- The refit with no inactivity reproduces round 4's spell weights to within 0.0003 and its results to £0.005bn.
- **Poverty and Gini are robust:** the BHC poverty rise goes from about 0.5 to 0.9-1.0 points (default) and 1.2-1.3 (raw X02) whichever JSA treatment is used. The doubling is the reweighting of round 4's own runs toward its 12-month stress row (+2.35pt BHC, +1.04pt Gini at full weight).
- **Cost is not pinned down:** "JSA as round 4" pays new-style JSA for the first min(s, 6) months, which people moving to inactivity would not get; "zero JSA" pays none at all, a lower bound. JSA alone moves the cost by about £1.8-2.3bn, larger than the inactivity effect itself (+£0.7-1.1bn on round 4's JSA treatment, +£0.35-0.57bn with zero JSA). The right row pays JSA only for months spent unemployed; that needs the engine with item C wired (`HazardDynamics`), not this rescoring.
- The cost is net of corporation tax, which rises with the lost pay share under round 4's fixed-output closed account (£6.1bn to £10.0bn and £12.4bn); the household-side cost rises far more than the net figure.
- The inactive share comes from all unemployed people (X02), not displaced employees, so it is probably an upper range; Upward and Wright's first-year pay loss including zeros (about 0.37-0.38) sits closest to round 4's 0.436.
- Not yet tested: the 2008-10 backcast gate (G4), which may move the wrong way with longer spells, and age-specific spells.
- Suggested reading for Paper A: a labelled sensitivity range on poverty, not a new central case; whether Paper A changes is the author's decision.
