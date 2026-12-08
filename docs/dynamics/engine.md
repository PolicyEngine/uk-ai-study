# Item B: multi-year cohort engine

Status: wave 1, draft (issue #31). Code: `uk_ai_study/dynamics/engine.py`, `uk_ai_study/dynamics/paths.py`,
`analysis/dynamics/run_path.py`. Tests: `tests/dynamics/test_dyn_engine.py` (fakes only). Gates: `GATES.md`.
Design calls were reviewed by Fable 5.2 (delegated reviewer); its verdicts are recorded below where they changed the design.

## What it is

The method is cohort accounting on a statically aged cross-section. It is not a dynamic microsimulation: nobody ages and nobody enters. Each tax year from 2027-28 to 2036-37 a cohort of baseline employees is displaced at the start of the year, the same timing statesim uses. Year t holds the cohorts at lags 0 to t. A displaced worker's year is a `YearState`:

- months without pay, on the run grid {0, 3, 6, 9, 12};
- months of contributory JSA, from 0 to 6;
- how the year ends: re-employed, still out, or inactive;
- pay on re-employment, as a share of pre-displacement pay.

Outcomes are exact first-order expectations over household states, with no random draws. The engine reuses three pieces of statesim:

- `state_probabilities`, the rank trick over displacement masks;
- `expectation` and `summarise`;
- the `benefit_mix` and take-up conventions. `benefit_mix` is generalised so that JSA months are counted separately from months out.

## Interfaces frozen for C, E and F

| Item | Function the engine calls | Contract |
|---|---|---|
| C | `state_probabilities(age_band, lag_months)` | Mapping with keys `out`, `reemployed`, `inactive`. Values are non-negative and sum to one (checked). The input is months since displacement. Age bands are the UNEM01 labels `16-17`, `18-24`, `25-49`, `50-64`, `65+`, taken from baseline age. |
| C | `pay_factor(lag_years)` | Pay on re-employment relative to pre-displacement pay. |
| E | `account(labour_cost_saved, survivor_cost, params)` | Mapping with at least `corporation_tax` and `uk_household_payout` in £. PR #40 matches this, and its lines stay signed when the net saving is negative. The engine passes **private-employer** cost only: the eligible universe is private employees, and the cost covers pay, employer NI and employer pensions. Round-4 `opencap` arrays (`universe: all`) must never be fed in. |
| F | `claim_probability(entitlement, months_out, base_flag, *, prior=None)` | Probability in [0, 1] for each unit. `months_out` is the spell clock and `prior` is last year's probability. Take-up is one persistent draw per unit (PR #41). `persistent_claim()` chains F over years through `prior`, and the year-t array goes to `CohortEngine.weights(t, claim=...)`. The engine never re-mixes take-up each year. |

Until wave 2, `run_path.py` uses stubs:

- C: `SpellWeightsDynamics`, which is "dynamics off": statesim spells in year 0 and re-employment at 0.9 afterwards. A `--dynamics hazard` option uses the round-4 UNEM01 hazards instead (`hazard_state_probabilities`).
- E: `statesim_account`, which is statesim's `closed_account`.
- F: constant q' = 0.75 for every household with a displaced member. This is a stub only: it keeps 75% of every ever-displaced household in claim mode for ten years. Wave 2 must map F's benefit-unit probabilities to the household array `weights(claim=...)` takes, through `persistent_claim`, and let the claim depend on the state, so that the link between long spells and claiming is kept (Fable 5.2).

## How a year is computed

1. **Cohorts.** P_i(cohort c) = pi_i(C_c) − pi_i(C_{c−1}). pi_i(R) is statesim's rule inclusion probability at cumulative rate R, and quotas are shares of all baseline employees.
   - `rule_probabilities(rule, rate, ...)` is a rate-parameterised copy of the frozen `statesim.results.rule_probabilities`. A test checks it equals statesim at 7% for all five rules.
   - pi is monotone in R, because the water-filling tilts do not depend on the rate. Cohorts are therefore mutually exclusive, non-negative (checked) and sum to pi_i(C_T).
   - Weights scale uniformly between periods (see GATES step 0), so pi, the cohorts and the ranks are the same in every year.
2. **Year states.** C's probabilities are evaluated on a grid of 4 steps a month (`HazardDynamics`).
   - Within-year flows into re-employment and into inactivity are the increments of their probabilities. Each exit sits at the midpoint of its step, which amounts to the trapezoid rule on survival, and is tent-binned onto the run grid. Tent weights preserve means of linear functions, so the lost pay share and the JSA months are preserved.
   - People re-employed before the year starts have months_out 0. People inactive before the year starts have a full inactive year.
   - JSA is paid only in the lag-0 year, for min(s, 6) months, and never after an exit to inactivity.
   - Negative increments, which a C model with returns from inactivity could produce, are clipped. `check()` reports them.
3. **Household weights.** Members are ranked within each household by descending pi_i(C_T), with ties broken by person order. The ranking is fixed for all years (Fable).
   - Masks over the top K ranks get statesim's independent `state_probabilities` at pi_i(C_t).
   - A mask outside the allowed set is collapsed onto an allowed mask by dropping its highest-rank bits. A multiply-displaced household is therefore represented by its highest-risk members and never falls to baseline (Fable). That mass is the second-order coverage gap.
   - All displaced members in a mask share one year state, statesim's "one common spell per household". The state is drawn from the average of the members' conditional distributions. This is exact for one-member masks and for outcomes that add up across members (brute-force test).
   - Mode weights are q for "claim" and 1 − q for "flag", applied to households with a displaced member, as in statesim.
4. **Outcomes.** `household_outcome` mirrors `statesim.results._household`.
   - `tax{s}` runs give the taxes and the benefit mix gives the benefits.
   - A whole year without pay and without JSA reads the `out` run, so it carries no JSA in taxable income.
5. **Closed account, ex ante.** The account is computed from person arrays before any simulation.
   - Labour cost saved = Σ w × E[lost pay share] × (pay + employer NI + employer pension).
   - Survivor cost = Σ w (1 − pi(C_t)) × uplift_t × θ/θ̄ × pay × 1.15.
   - Both use statesim's conventions on the private universe.
   - The dividend factor is 1 + payout / baseline dividends. Each year's simulations run at that factor directly, which halves the runs compared with statesim's f100/f115 interpolation (Fable). Gate G6 flags any factor outside [1.00, 1.15] wherever interpolation is used (E's request).

## Run design and budget

Each (mask, mode) pair needs 7 run types: `out_jsa`, `out`, `re`, `tax3`, `tax6`, `tax9` and `tax12`. `tax12` carries 6 months of JSA and differs from both `out` and `out_jsa`, so it cannot be dropped (Fable).

- **Path runs: single displacement plus the pair mask (ranks 0 and 1) at K = 4, in every year.** That is 1 + 5 × 7 × 2 = **71 runs a year**, plus 1 baseline, or about 720 runs over ten years. PLAN estimated about 24 a year and about 250 in total.
  - The pair mask is used in every year, not only where the second-order gap fails, so the series has no method break (Fable 5.2). G2 decides whether more is needed.
  - K = 2 or 3 cannot pass the coverage gate: Phase 1 found 98.7% coverage at K = 3 (26,000 workers missed, about £0.4bn; `docs/referee/phase1-results.md`).
- **Smoke (G1b):** single displacement at K = 4, 1 + 4 × 7 × 2 = 57 runs plus 1 baseline.
- **Time:** about 30 s per state run (Phase 1), so about 30 minutes a year and about 5–6 hours for a path.
- **Pay factor:** the count assumes a flat pay factor. A lag-varying `pay_factor` from C needs one extra `re` and `tax` set per factor; `run_path` raises an error rather than approximating.

## Sanity checks of magnitudes

| Quantity | Value | Check |
|---|---|---|
| Baseline employees | 29.0m | 2.03m expected displaced at 7% (phase1-results.md): 2.03 / 0.07 = 29.0m [repo] |
| Displaced a year (linear) | 203,000 | 0.007 × 29.0m = 203,000 (test) |
| Cumulative by 2036-37 | 7.0%, 2.03m | 10 × 0.7% |
| Survivor uplift | 0.26pt a year, 2.6% by year 10 | 0.026 × C_t / 0.07 (test) |
| Logistic sensitivity | 0.68, 1.08, 1.39, 1.39, 1.08% in years 1–5 (80% done by year 5), then 0.68, 0.37, 0.19, 0.09, 0.04% | midpoint 3, slope 0.75 [choice; Fable suggested a slope of 0.7–0.8] |
| Mean months out in year 1 | 4.48 | ∫₀¹² S(t) dt with hazards 0.206 / 0.192 / 0.068 equals 4.479 (test, ±0.01) |
| Lost pay share, year 1 | 0.436 | dynamics off: exactly statesim's `lost_pay_share`. Hazard stub: 0.436 ± 0.001. Tent-binned weights equal SPELL_WEIGHTS to 2e-3 (tests) |
| Mean completed spell | 5.83 months | 4.479 + S(12)/0.068, with S(12) = e^(−0.206·6 − 0.192·6) = 0.0918 |
| Steady-state unemployed stock | about 98,600 | 203,000 × 5.83 / 12. The engine gives this within 2% at year 10 (test) |
| Unemployment rate effect | about +0.29pt | The OBR benchmark maps 1.67% of employees (484,000) to +1.4pt (`values_generated.tex`: `genObrRatePct`, `genObrUnempRisePp`), so 98,600 / 484,000 × 1.4 = 0.29pt [repo] |
| Gap to the OBR scenario | about 4.9× | +1.4pt against +0.29pt. Matching the OBR stock with UNEM01 spells would need about 1.0m displaced a year (484,000 × 12 / 5.83), or spells about five times longer. The OBR scenario is a stock of unemployment, while this engine displaces a flow that mostly finds work again within months. |
| Closed account on the linear path | profit +£2.2bn in year 1, +£0.4bn in year 2, −£1.4bn in year 3, −£12.6bn in year 10; dividend factor about 0.975 in year 10 | **Estimate, flagged.** Scaled from the round-4 7% account (labour cost saved £53.4bn, survivor uplift £29.0bn; `docs/referee/phase2-results.md`), dynamics off. Saved_t = 53.4 × 0.007(0.436 + 0.1t) / (0.07 × 0.436): £5.3bn, £6.6bn, £7.8bn, £16.4bn in years 1, 2, 3 and 10. Uplift_t = 29.0 × (C_t/0.07) × (1 − C_t)/0.93: £3.1bn, £6.2bn, £9.2bn, £29.0bn. Fable 5.2 checked these. |

## Limitations to state

- **Static ageing.** No re-displacement, no entrants, and age bands fixed at baseline age, so a 64-year-old stays 50–64 for ten years and nobody reaches State Pension age.
- **Wages after re-employment.** The re-employed never receive the survivor uplift, and the 10% penalty is permanent unless C supplies a recovering `pay_factor`.
- **Timing.** Cohorts are displaced at the start of the tax year, as in statesim.
- **Inactivity.** It is absorbing only if C's probabilities make it so; the engine just reads net flows. Fable advises making permanent inactivity a lead sensitivity in C, because ten years of inactivity with no ageing is easy to attack.
- **JSA in taxable income.** `tax{s}` runs tax min(s, 6) months of JSA, which biases states with fewer JSA months. These are exits after year 1 and exits to inactivity before month 6. The bias is at most about £500 of tax per affected person a year at the basic rate, and about £1,000 at the higher rate (26 weeks × £95.55 × 40%).
- **Negative profit is a specification artefact, not a finding (Fable 5.2).** The survivor uplift scales with cumulative displacement, but the saving counts only the current year's lost pay, and it treats re-employed workers' wages as a cost that produces no output. Read literally, the closed account says adoption lowers profits by £12.6bn in year 10, which a referee would see as an inconsistency. Two alternative closures are to be pre-registered with item E and shown beside the round-4 closure: (a) saved cost counts the cumulative displaced pay, and (b) the uplift is tied to the net saving (GATES G7).
- **Common state in multi-member masks.** All displaced members of a mask share one year state. This is exact for single-member masks; for the rest the error is bounded by the second-order mass.
- **Collapse across cohorts.** When a mask is collapsed onto its highest-risk members, it can keep a member re-employed years ago and drop one who is unemployed now. G2 bounds this mass.
- **Projection years.** Years after 2032 run on 2032 data (GATES step 0) and are labelled projection.
- **Price base.** Report all years in constant 2027-28 prices; the summary step deflates by the model's CPI (wave 2).

## Wave-2 obligations taken on from E and F

- **E:** pass private-employer labour cost only (asserted by construction: eligible = private).
- **F:** pass the model's JSA rates for each year (`run_path` reads `gov.dwp.JSA.contrib` at each period). Apply F's `jsa_upper_age` and its 182-day cap on the spell clock.
- **F:** keep the claim decision persistent through `persistent_claim`.
- **F:** report the realised mean q' when the entitlement gradient is on.
- **F:** report claimants and UC cost by year, split into cohorts in year 2 or later and never-displaced units.
- **F:** run a sensitivity in which never-displaced units keep their survey flag.
- **F:** apply gate F1 (GATES.md).
