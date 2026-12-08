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
| Non-profit leakage | `(1 - phi)(1 - pi) N` | Replacement inputs (AI services, capital costs) and any other cost that keeps the saving out of reported profit |
| Corporation tax | `t P` | Exchequer |
| Retained profit | `(1 - payout)(1 - t) P` | Companies (accrues to owners as unrealised value, not distributed here) |
| UK-household dividends | `s * payout * (1 - t) P` | UK households, as taxable dividends |
| Overseas and institutional | `(1 - s) * payout * (1 - t) P` | Overseas owners, UK pension funds, insurers and other institutions |

Here `N = labour_cost_saved - survivor_cost` and `P = phi (1 - pi) N`. The function also returns the round-4
keys `profit`, `corporation_tax` and `uk_household_payout`, the shares per £100 (`per_100`), and a memo line
`memo_wage_shifting` outside the sum. `dividend_factor(acc, baseline_dividends)` gives round 4's
multiplier on baseline dividends.

**Input definition.** In round 4 (`statesim/results.py`, `closed_account`), `labour_cost_saved` is the
expected first-year saving of *private* employers only, and it covers pay, employer NI **and employer pension
contributions**. `survivor_cost` is the survivor uplift those employers pay, with employer NI at 15 per cent.
Public-sector employers are excluded because their saving cannot become company profit.

**Not included.** No reinvestment-to-wage-growth channel, no capital accumulation, no price-level effect on
real incomes, no loss-relief timing, no profit shifting. Those are general-equilibrium questions for OG-UK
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

## Unverified or choices

- `s = 0.5` as a point value (only direct household holdings of quoted shares, 0.116, are sourced, and they
  do not bound taxable dividends).
- Payout 0.5 (the 0.36-0.82 range is a constructed average, not a published ratio).
- `phi` below 1, including 0.5 in the lower bound.
- `pi = 0.5` midpoint.
- The "49 cents" wording in the published EER text (read in the working-paper revision only).
