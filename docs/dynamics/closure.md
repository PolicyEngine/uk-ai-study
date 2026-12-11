# Item E: firm-side closure

Code: `uk_ai_study/dynamics/closure.py`. Tests: `tests/dynamics/test_dyn_closure.py`.
Data: `uk_ai_study/dynamics/data/ownership_ons_quoted_2024.csv`. Issue #33.

## What it does

`account(labour_cost_saved, survivor_cost, params)` is a pure accounting split of the labour cost that
private employers save when they displace workers. It is not a firm model: nothing responds to anything.
Each £1 saved goes to exactly one of seven lines, and the lines sum to the saving.

| Line | Formula | Who gets it |
|---|---|---|
| Survivor uplift | `S` (input) | Surviving workers (already in the household simulation) |
| Price pass-through | `pi * N` | Buyers, through lower prices (not distributed here) |
| Non-profit leakage | `(1 - kappa) saved + (1 - phi)(1 - pi) N` | Replacement inputs (AI services, capital costs) and any other cost that keeps the saving out of reported profit |
| Corporation tax | `t P` | Exchequer |
| Retained profit | `(1 - payout)(1 - t) P` | Companies (accrues to owners as unrealised value, not distributed here) |
| UK-household dividends | `s * payout * (1 - t) P` | UK households, as taxable dividends |
| Overseas and institutional | `(1 - s) * payout * (1 - t) P` | Overseas owners, UK pension funds, insurers and other institutions |

Here `N = kappa * labour_cost_saved - survivor_cost` and `P = phi (1 - pi) N`. `kappa` (default 1, the
round-4 corner) takes the cost of the replacing inputs off the gross saving *before* the survivor uplift, as
the literature review of 2026-12-09 recommends (item 1d); `phi` still applies after price pass-through. At
`kappa = 1` the function does exactly the arithmetic it did before (pinned byte for byte in
`test_dyn_closure_c.py`). The function also returns the round-4
keys `profit`, `corporation_tax` and `uk_household_payout`, the shares per £100 (`per_100`), and a memo line
`memo_wage_shifting` outside the sum. `dividend_factor(acc, baseline_dividends)` gives round 4's
multiplier on baseline dividends.

**Input definition.** In round 4 (`statesim/results.py`, `closed_account`), `labour_cost_saved` is the
expected first-year saving of *private* employers only, and it covers pay, employer NI **and employer pension
contributions**. `survivor_cost` is the survivor uplift those employers pay, with employer NI at 15 per cent.
Public-sector employers are excluded because their saving cannot become company profit.

**Not included.** No reinvestment-to-wage-growth channel, no capital accumulation, no loss-relief timing, no
profit shifting. The price line's effect on real incomes is not in the account; `run_path.py` can score it as
a uniform price-level deflator (below, "Price pass-through and household incomes"). Those are general-equilibrium questions for OG-UK
(Paper B, #13).

**Negative net saving.** If survivors cost more than the saving, `N < 0` and every line except the survivor
uplift turns negative in proportion: price pass-through becomes a price rise, leakage and profit turn
negative, corporation tax falls (no loss-relief timing) and `dividend_factor` drops below 1. The lines still
sum to the saving, and the result carries `net_saving_negative = True`; the engine decides how to treat it.

**Caller contract.** Inputs are finite non-negative scalars. The engine (item B) must pass private-employer
amounts only: round-4 `opencap` runs use `universe: all` and must not be fed in unfiltered.

## Parameters and sources

Provenance tags as in `PLAN.md`: [repo], [web] (checked on the source page in this session), [choice].
Symbols map to `ClosureParams` fields: `t` = `ct_rate`, `s` = `uk_share`, `omega` = `wage_shift`; `payout`,
`phi` and `pi` keep their names.

| Parameter | Default | Range | Source and status |
|---|---|---|---|
| Corporation tax `t` | 0.25 | none | UK main rate from 1 April 2023 [repo, round 4]. Static: no allowances, small-profits rate or marginal relief. |
| Payout | 0.5 | 0.36-0.82 | **[choice, round 4]**. Range: constructed average payout, ONS sector accounts (below). |
| UK-household share `s` | 0.5 | 0.1-0.5 | **[choice, round 4], unverified as a point value.** ONS direct household holdings of quoted shares: 11.6 per cent; lower end set at 0.1 (below). |
| Profit share `phi` | 1 | 0.5-1 | [choice]. 1 is the round-4 corner: zero cost of the replacing inputs. 0.5 has no source. |
| Price pass-through `pi` | 0 | 0, 0.5, 1 | Corners 0 and 1; 0.5 is a labelled midpoint [choice]. Harasztosi and Lindner (2019) as analogy only (below). |
| Wage shifting `omega` (memo) | 0 | 0-0.49 | Arulampalam, Devereux and Maffini (2012), memo only (below). |
| Net cost-saving share `kappa` | 1 | 0.15-1 | [choice]. 1 is the round-4 corner (the replacing AI and capital inputs cost nothing). 0.3 is the literature review's central for closure (c): robot cost savings of about 30% of labour costs (Acemoglu 2025, citing Acemoglu and Restrepo 2020), an analogy, not an AI estimate. |
| Price phase-in `pi_phase_years` | 0 | 0, 4 | [choice]. `pi_t = pi * min(1, t / N)` with t = 0 in the first path year; 0 applies `pi` from the start. Closure (c) uses N = 4: 0 in 2027, 0.3 from 2031 ("0 in year 1 to 0.3 by year 5"). |

Every parameter is settable from `run_path.py` (`--payout`, `--uk-share`, `--kappa`, `--price-share`,
`--price-phase-years`). Unset, round4, (a) and (b) keep the defaults above, which reproduce every recorded
result byte for byte, and (c) keeps `C_PARAMS`. None of them changes survivor pay under round4, (a) or
(b), so the saved arrays score them by interpolation at the new dividend factor.

### UK-household share `s`

ONS, *Ownership of UK quoted shares: 2024* (bulletin and dataset "Ownership of UK Shares",
`srs2024datasetfinalv2.xlsx`, released 29 January 2026), Table 8, value of holdings at 31 December 2024
[web, read from the dataset in this session]. Copied to `ownership_ons_quoted_2024.csv`.

| Sector | £bn | Per cent |
|---|---|---|
| Rest of the world | 1,489.8 | 58.8 |
| Other financial institutions | 314.9 | 12.4 |
| Individuals | 295.0 | 11.6 |
| Unit trusts | 208.8 | 8.2 |
| Banks | 90.5 | 3.6 |
| Pension funds | 40.2 | 1.6 |
| Private non-financial companies | 34.0 | 1.3 |
| Insurance companies | 29.9 | 1.2 |
| Investment trusts | 16.6 | 0.7 |
| Charities | 11.3 | 0.4 |
| Public sector | 4.7 | 0.2 |
| Total | 2,535.7 | 100 |

Caveats from the bulletin: it covers only LSE-listed, UK-incorporated companies, about 80 per cent of the
value of UK shares on the LSE; pooled nominee accounts (51.9 per cent) are allocated to beneficial owners
from share-register analysis; paper holdings are apportioned. AIM and unquoted companies are not covered.

What this does and does not support:

- **0.5 cannot be a quoted-share figure.** Rest of the world holds 58.8 per cent, so all UK sectors together
  hold 41.2 per cent of quoted shares, and households hold far less directly.
- **11.6 per cent is direct household holdings of quoted shares, not a floor on `s`.** `s` counts taxable
  dividends, and ONS "Individuals" likely includes ISA and nominee holdings whose dividends are untaxed. It
  anchors the lower end of the range, set at 0.1. Households also hold quoted shares through unit and
  investment trusts.
- **The case for 0.5 rests on unquoted owner-managed companies**, where household ownership is near
  complete and dividends are a large part of owners' pay. This is unverified as a share of the profit that
  AI displacement would raise; it is a round-4 choice.
- **No aggregate check pins `s`.** Baseline household dividends in the model are £95.9bn (round-4 JSON).
  Against gross PNFC dividends paid (£189-230bn in 2023-2025, RVFT) the ratio is 0.42-0.51, but that base
  is the one the payout section calls unusable. On the net basis below, 2025 distributable payout is about
  0.44 x (265.5 - 84.2) = £80bn, below household dividends, so the ratio exceeds 1 (household dividends also
  come from financial, overseas and owner-managed companies). The comparison is uninformative either way.
- Because 0.5 sits at the top of its range, the `s` sensitivity is one-sided: run 0.1 and 0.3.

### Payout ratio

No published payout ratio for UK companies was found. Constructed from ONS sector accounts (author's
calculation, [web]; series fetched from the ONS time-series API in this session):

    payout = (D.421 dividends paid, RVFT - D.42 distributed income received, ROAZ)
             / (B.2n net operating surplus, FACU - D.51 taxes on income, RPLA)

RVFT, ROAZ and RPLA are UKEA, current prices, seasonally adjusted (release 30 September 2026); FACU is
Blue Book (release 30 October 2026), so the vintages differ.

| Year | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Payout | 0.73 | 0.64 | 0.73 | 0.77 | 0.42 | 0.63 | 0.82 | 0.51 | 0.36 | 0.47 | 0.44 |

Range 0.36-0.82, mean 0.59, median 0.63. The series and the calculation are in `closure.py`
(`PNFC_SERIES`, `constructed_payout`), and a test recomputes the range that sets the case bounds. Caveats:

- The gross version (dividends paid over post-tax operating surplus) is 0.96-1.20 in every year, because
  dividends are also paid out of dividends and interest received. It is not a usable payout ratio.
- The net version nets received dividends from the numerator only; the denominator still omits other
  property income received and paid (interest). It is a rough average, not a measured ratio.
- An average payout is not the marginal payout of a profit windfall. Under dividend smoothing the marginal
  payout is plausibly lower, which is the defence of keeping 0.5, below the constructed mean and median.
  But 0.5 sits at the top of the 2022-2025 values (0.36-0.51), so recent years point lower.
- Retained profit accrues to the same owners as unrealised value; the static closure does not distribute it.

### Price pass-through `pi`

Harasztosi and Lindner (2019), "Who Pays for the Minimum Wage?", *American Economic Review* 109(8),
2693-2727, doi 10.1257/aer.20171445 [web]: in Hungary's large minimum-wage rise, about 75 per cent of the
labour-cost increase was paid by consumers and 25 per cent by firm owners. That is a cost *increase* in one
country. Pass-through of cost decreases may be slower and smaller (asymmetric pass-through; not reviewed
here, so treat as unverified), so the study is cited only as an analogy that pass-through can be large, not as an estimate of
`pi`. The labelled midpoint 0.5 is a choice. A price cut is a transfer to buyers (some overseas), not a loss
to households; this closure does not distribute it, so `pi` is a separate axis and is not used to rank cases.

### Wage shifting (memo)

Arulampalam, Devereux and Maffini (2012), "The direct incidence of corporate income tax on wages",
*European Economic Review* 56(6), 1038-1054, doi 10.1016/j.euroecorev.2012.03.003 (citation confirmed via
Crossref). Their long-run elasticity of the wage bill with respect to tax is -0.093, which at the mean
implies a $1 rise in tax cuts the wage bill by 49 cents. That wording was read in the authors' revised
working paper (IZA DP 5293 revision, hosted at Warwick); the published text was not accessed.

They identify from variation in tax liabilities in a wage-bargaining setting. Here corporation tax rises
because profit rises, and the workers' share of that rent is already the survivor uplift. So `omega` is a
memo line outside the sum (default 0, illustrative 0.49) and is never fed back into survivor wages, which
would double count.

### Dropped

No "OBR incidence assumption" is used: no published OBR source for a profit-incidence or payout assumption
was found, so none is cited.

## Allocation across households

The UK-household line is defined as **taxable dividends**, so it is allocated **pro rata to baseline
person-level `dividend_income`**: every recipient's dividends scale by `dividend_factor` (1.048 in round 4).
The tax system then prices the extra dividends consistently (dividend allowance, bands).

PolicyEngine UK (installed version 2.174.1) offers a different key:

- `corporate_sector_wealth` (household) adds `corporate_wealth` and `private_pension_wealth`. Its own
  documentation calls it a compatibility allocation proxy that keeps pension funds in the key.
- `shareholding` (household) is that wealth over its weighted total. The model uses it to spread corporate
  tax incidence, business rates, corporate SDLT and the employer-NI capital response.

`shareholding` is the wrong key for this line. It would hand taxable dividends to households in proportion
to pension wealth, whose returns arrive inside pension funds, untaxed and not as current income. The
round-4 rule is consistent with the line's definition. Two caveats:

- Pro rata allocation concentrates gains on existing recipients (owner-managers and direct shareholders)
  and inherits the survey's under-reporting of top dividends.
- `shareholding` can serve as a memo for the wealth incidence of the **UK-institutional** part of the
  residual only. The rest-of-world part (58.8 per cent of quoted shares) must not be spread over UK
  households. No cash is allocated from the memo.

## Cases

All at `t = 0.25` and round-4 inputs at 7 per cent displacement (labour cost saved £53.43bn, survivor uplift
£28.95bn, net saving £24.47bn). £bn, with per £100 of labour cost saved in brackets. Lower and upper are
**bounds on UK-household dividends** that compound extremes, not scenarios (the upper bound leaves
corporation tax unchanged). The middle case is called **reference (round 4)**, not
central: it sits at the corner for `phi` and `pi` and at the top of the `s` range, so it leans towards high
profit.

| Case | phi | payout | s | Profit | Corporation tax | UK-household dividends | Overseas and institutional | Retained | Leakage |
|---|---|---|---|---|---|---|---|---|---|
| Lower bound | 0.5 | 0.36 | 0.1 | 12.24 | 3.06 (5.7) | 0.33 (0.6) | 2.97 (5.6) | 5.87 (11.0) | 12.24 (22.9) |
| Reference (round 4) | 1 | 0.5 | 0.5 | 24.47 | 6.12 (11.5) | 4.59 (8.6) | 4.59 (8.6) | 9.18 (17.2) | 0 |
| Upper bound | 1 | 0.82 | 0.5 | 24.47 | 6.12 (11.5) | 7.53 (14.1) | 7.53 (14.1) | 3.30 (6.2) | 0 |

The survivor uplift is £28.95bn (54.2 per £100) in every case. Price pass-through on the reference case:

| Case | Price pass-through | Corporation tax | UK-household dividends |
|---|---|---|---|
| Reference, `pi = 0.5` | 12.24 (22.9) | 3.06 (5.7) | 2.29 (4.3) |
| Reference, `pi = 1` | 24.47 (45.8) | 0 | 0 |

These are `CASES` in `closure.py`. Recommendation for dynamics runs: keep the round-4 defaults, and always
show the lower bound beside the reference.

## Sanity checks

- **Reproduces round 4.** At defaults the function matches `statesim.engine.closed_account` exactly (tested):
  profit £24.5bn, corporation tax £6.1bn, UK payout £4.6bn, dividend factor 1.048 on £95.9bn.
- **Conservation.** The seven lines sum to the saving (100 per £100) on a grid of `pi`, `phi`, payout and
  `s`, including the corners (tested).
- **Monotonicity (tested).** UK-household dividends rise in `s` and the residual falls by the same amount;
  tax does not move with `s`. Profit, tax and UK dividends rise in `phi`; leakage falls. Profit falls in
  `pi`, and at `pi = 1` all profit-side lines are zero.
- **Scale.** Reference profit of £24.5bn is 9 per cent of 2025 PNFC net operating surplus (£265.5bn, FACU).
  Reference corporation tax of £6.1bn is 7 per cent of 2025 PNFC taxes on income (£84.2bn, RPLA). The UK
  payout raises baseline household dividends by 4.8 per cent. None is implausible for a 7 per cent
  displacement of employees.
- **Wage-shifting memo** leaves every line unchanged (tested).
- **Doc tables are tested.** Every figure in the two case tables is pinned in `test_cases_match_doc_table`.
- **Note for item B.** Round 4 interpolates household outcomes between dividend factors 1.00 and 1.15. The
  upper bound gives 1.079 at 7 per cent; higher displacement could push the factor above 1.15, which would be
  extrapolation and needs a gate.

## Closure (c): NOT pre-registered

**Status (11 December 2026): lead case for the path results.** The author chose it, after a Fable 5.2 recommendation and
after the round4/(a)/(b) pilots had been seen. Report it as a range: κ 0.3 (AI costs 70% of the wages saved) beside
κ 1 (AI costs nothing) at ρ 0.15, with κ 1 at ρ 0.045 (survivor pay held at the κ 0.3 level) to isolate the cost of
AI. Show (a) beside them and round 4 as a labelled comparison. It is a range for cost and not for poverty. Both κ 1
rows have been run for 2027 and 2028. `s` = 0.25 assumes that
adopters are mostly large, quoted or foreign-owned firms; 0.5 is the upper row.

Proposed in the literature review of 2026-12-09 (`firm_fiscal_exposure.md`, section 2.4): (a)'s base, (b)'s
form, AI input costs netted. It was not pre-registered with Fable 5.2, and every parameter is a [choice]
anchored in that review. `CohortEngine.account(..., closure="c")`, `run_path.py --closure c`.

    S^a_t = sum w_i P_i(t) L_i               cumulative displaced labour cost, as (a)
    R_t   = kappa S^a_t                      net rent after AI/capital input cost (kappa 0.3; 0.15-1)
    U_t   = rho R_t                          survivor uplift (rho 0.15; 0.05-0.30), allocated by theta as now
    Price = pi_t (R_t - U_t)                 pi_t = 0.3 min(1, t/4): 0 in 2027, 0.3 from 2031 (sensitivity 0, 0.75)
    P_t   = (1 - pi_t)(R_t - U_t)            profit: CT 25%, payout 0.5, UK-household share 0.25
    Leakage = (1 - kappa) S^a_t              AI/capital suppliers (partly overseas)

The survivor uplift rate is U_t / B_t, as for (b). Survivor pay therefore depends on the product
`rho * kappa` only (0.045 at the defaults), so (c) needs one array set per distinct `rho * kappa`
(`..._uc-rk0.045`); for example kappa 1 with rho 0.045 shares the central set. Like round4/(a) arrays they do
not depend on the dynamics, because S^a does not. Price pass-through, payout and `s` are scored from those arrays.
`C_PARAMS`, `RHO_C` and `C_RANGES` in `closure.py` hold the values.

**Plan, linear path** (`run_path.py --plan --path linear --closure c`, no shocked simulations;
`dynamics_results/run_path/linear_exposure_hazard-idefault-all-jsaunemployed_pairK4_risk_uc-rk0.045_plan.json`;
£bn nominal; uplift as % of the survivor wage bill B_t):

| Year | Closure | Base £bn | Uplift £bn | Uplift % | Price £bn | Profit £bn | CT £bn | UK dividends £bn | Dividend factor |
|---|---|---|---|---|---|---|---|---|---|
| 2027 | round4 | 6.88 | 3.18 | 0.260 | 0 | 3.70 | 0.92 | 0.69 | 1.0072 |
| 2027 | a | 12.26 | 3.18 | 0.260 | 0 | 9.07 | 2.27 | 1.70 | 1.0177 |
| 2027 | b | 6.88 | 2.90 | 0.237 | 0 | 3.99 | 1.00 | 0.75 | 1.0078 |
| 2027 | **c** | 12.26 | 0.55 | 0.045 | 0 | 3.13 | 0.78 | 0.29 | 1.0031 |
| 2028 | round4 | 10.73 | 6.45 | 0.520 | 0 | 4.29 | 1.07 | 0.80 | 1.0081 |
| 2028 | a | 25.09 | 6.45 | 0.520 | 0 | 18.64 | 4.66 | 3.50 | 1.0352 |
| 2028 | b | 10.73 | 4.52 | 0.364 | 0 | 6.22 | 1.55 | 1.17 | 1.0117 |
| 2028 | **c** | 25.09 | 1.13 | 0.091 | 0.48 | 5.92 | 1.48 | 0.55 | 1.0056 |
| 2031 | round4 | 19.05 | 16.90 | 1.300 | 0 | 2.15 | 0.54 | 0.40 | 1.0036 |
| 2031 | a | 68.03 | 16.90 | 1.300 | 0 | 51.14 | 12.78 | 9.59 | 1.0866 |
| 2031 | b | 19.05 | 8.01 | 0.617 | 0 | 11.03 | 2.76 | 2.07 | 1.0187 |
| 2031 | **c** | 68.03 | 3.06 | 0.236 | 5.20 | 12.14 | 3.04 | 1.14 | 1.0103 |
| 2036 | round4 | 27.70 | 33.02 | 2.600 | 0 | -5.32 | -1.33 | -1.00 | 0.9913 |
| 2036 | a | 140.27 | 33.02 | 2.600 | 0 | 107.25 | 26.81 | 20.11 | 1.1754 |
| 2036 | b | 27.70 | 11.65 | 0.918 | 0 | 16.04 | 4.01 | 3.01 | 1.0262 |
| 2036 | **c** | 140.27 | 6.31 | 0.497 | 10.73 | 25.04 | 6.26 | 2.35 | 1.0205 |

Every year is in the plan file; the round4, (a) and (b) accounts in it equal the committed
`..._u4_plan.json` exactly. Checks:

- **Against the review.** U = 0.045 S^a in every year (£0.55bn, £1.13bn, £6.3bn in 2027, 2028, 2036, as the
  review computes), 0.045% of the survivor wage bill in 2027 and 0.50% in 2036 (review: "about 0.5%"). Profit
  in 2036 £25.0bn (review: "about £25bn"), between (b) (£16.0bn) and (a) (£107.3bn).
- **Gate G6.** (c)'s dividend factor runs from 1.0031 (2027) to 1.0205 (2036), inside the run factors 0.95-1.20
  in every year; no closure-year factor of any closure falls outside them. One at a time over (c)'s ranges
  (computed from the plan's S^a and baseline dividends) the factor stays inside in every year: maximum 1.0682
  at kappa = 1, 1.0409 at s = 0.5, 1.0336 at payout 0.82, 1.0292 at pi = 0, 1.0229 at rho = 0.05; minimum
  1.0012 at s = 0.1. Compounded upper values (kappa 1, s 0.5, payout 0.82, pi 0) reach 1.32 by 2036 and leave
  the bracket from 2033, so that corner would need other run factors. (c)'s factors sit in the lower
  quarter of the bracket (interpolation weight 0.21-0.28), so tighter run factors (for example 0.99 and 1.05)
  would cut interpolation error if (c) is run.
- **Direction.** Profit is below (a)'s in every year (input cost and price line), above round 4's from 2028,
  and positive in every year; the uplift is a fifth of (a)'s and grows with S^a, as the review wants.

## Price pass-through and household incomes

The price line is a fall in the prices that UK private employers charge. Two ways to put it into household
incomes were considered: a transfer (a lump sum per household, which needs a consumption key the model does
not have) or a price-level deflator. `run_path.py` uses the **uniform price-level deflator**, the simplest
defensible choice:

    d_t = household share x price line_t / baseline aggregate household net income (BHC, weighted)
    real equivalised income = nominal equivalised income / (1 - d_t), every household, BHC and AHC

Equivalently, the poverty lines are scaled by `1 - d_t` (`summarise_year`). Consequences:

- **Gini unchanged**, by construction (a uniform scaling).
- **Nominal cost unchanged.** `cost_bn` stays the nominal fiscal cost; benefit uprating does not respond to
  the price fall.
- **Poverty falls only against a fixed line.** The runs' poverty lines equal the baseline's (checked in the
  saved arrays: £25,264 BHC and £21,881 AHC in 2028), so a price fall lowers measured poverty. Against a
  relative line recomputed on deflated incomes it would not move.
- **Household share** (`--price-household-share`, default 0): the share of the price line that reaches UK
  households. The default was 1 until 11 December 2026. 1 is an upper bound, because part goes to exports,
  government and investment buyers. Anything above 0 is a memo item (Fable 5.2).
- **Size.** In the pilot years d is at most 0.1% (2028, closure (a) at (c)'s price setting); under (c) on the
  linear path the 2036 price line is £10.7bn, 0.7% of 2027 baseline household net income (£1,564bn); the 2036
  baseline was not loaded here and is larger in nominal terms, so d is somewhat below 0.7%.
- The account's corporation-tax and dividend loss from `pi` is scored in any case; the deflator only adds the
  buyers' side. It is off by default (no price line).

Decided (Fable 5.2, 11 December 2026): report the price line as a memo only. A consumption-weighted transfer
(item J) could replace the deflator later.

## Unverified or choices

- `s = 0.5` as a point value (only direct household holdings of quoted shares, 0.116, are sourced, and they
  do not bound taxable dividends).
- Payout 0.5 (the 0.36-0.82 range is a constructed average, not a published ratio).
- `phi` below 1, including 0.5 in the lower bound.
- `pi = 0.5` midpoint.
- The "49 cents" wording in the published EER text (read in the working-paper revision only).
- Every closure (c) value: kappa 0.3 (robot analogy), rho 0.15, pi 0.3 with its phase-in, `s` 0.25.
- The price-level deflator and its household share (0 by default; 1 as an upper bound).
