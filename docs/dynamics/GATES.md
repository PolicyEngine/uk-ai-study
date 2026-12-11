# Dynamics extension: pre-registered gates

Registered on 2026-12-08, before the first remote run (PLAN.md, "Referee risks").

Rules for every gate:

- **Pinned code.** Gates are evaluated on code pinned at `e0f6522`, the base of `dynamics/integration`, unless a later rebase is recorded here.
- **No literals.** Reference values are recomputed when the gate runs, from the pinned code and the saved arrays. The £2.94bn central cost (`docs/referee/phase2-results.md`) is quoted only for orientation and is never written into code.
- **On failure.** A failed gate holds the results. Record the failure and the diagnosis here, and do not retune parameters to pass.

Commands are run remotely by the author (see "Commands" below).

## Step 0: do Microcosm weights or demographics vary by year?

Checked by reading code only, on 2026-12-08. No simulation was run.

- **Dataset.** The dataset is single-year. In `data/microcosm_uk_2024_25.h5`, `time_period` = 2024, with calibrated household weights.
  - The weights were solved at a solve year. The last entry of the build's mass log says the release weights are the solved weights divided by policyengine-uk's own projection of `household_weight` from 2024 to the solve year.
  - So the engine returns the calibrated weights at the solve year. No year-specific recalibration happens beyond that year.
- **Projection.** policyengine-uk 2.174.1 (`policyengine_uk/data/economic_assumptions.py`) projects the dataset forward: `extend_single_year_dataset` copies the 2024 tables for every year to `PROJECTION_END_YEAR = 2032`, then `apply_uprating` runs on the copies.
  - **Weights.** `household_weight` grows by a single index, `gov.economic_assumptions.yoy_growth.ons.population` (`uprating_indices.yaml`). Every household grows by the same factor, so relative weights are identical in every year.
  - **Demographics.** `age` is not an uprated variable and is copied unchanged. Household composition is the same records. Demographics do not change by year.
  - **Money amounts.** These grow by their own indices (earnings, CPI and so on).
  - **After 2032.** Core serves each stored input from 2032. Inputs whose variable has an `uprating` attribute keep growing; the rest, including rent and council tax, are held. Parameters keep moving.
- **Consequences for the engine.**
  1. Inclusion probabilities, cohorts and within-household ranks do not depend on the year: `prescribed_inclusion_probabilities` is invariant to a uniform scaling of weights. `run_path` therefore computes them once per period without loss.
  2. Years up to 2032-33 run at their own period.
  3. Years 2033-34 to 2036-37 run at period 2032 with their own cohort composition. They are labelled "projection at constant 2032 policy and prices", following Fable 5.2's review: do not hold every year at 2027, which would discard legislated policy in the headline window.
  4. The plan is to report all years in constant 2027-28 prices. **Not done yet:** results so far, including the 2027-2028 pilot, are in each year's own prices.

## Gates

| Gate | What | Pass criterion | When |
|---|---|---|---|
| G0 plan | `run_path.py --plan` for both paths, which loads person arrays only and runs no shocked simulation | Before any path run, this file records the coverage gaps for each year, the closed-account path (profit sign and dividend factor for each year) and the run count. The coverage design is then fixed from that table under G2. | before the first path run |
| G1a statesim reproduction, no simulations | Engine weights (single 7% cohort, dynamics off, statesim's person-order ranks, K = 4 full masks, f100/f115 blend) applied to statesim's saved `central_f100` and `central_f115` arrays (`run_path.py --gate-statesim`) | Cost, BHC and AHC poverty and Gini equal `statesim.results.evaluate` at `e0f6522` on the same arrays to a relative error of 1e-9. The reference is computed in the same call, not hard-coded. Also reports the single-mask truncation (K = 4 single displacement against full masks) as a diagnostic. | before the smoke run |
| G1b year-1 smoke | `run_path.py --smoke`: a single 7% cohort in 2027-28, dynamics off, person-order ranks, single masks at K = 4, dividend factor fixed at 1.00 (57 runs plus the baseline). Then `--compare-smoke` and `--smoke --summarise` | (i) For every run, the household `gov_balance` and `hbai_household_net_income` are within £1 of statesim's saved `central_f100` arrays for the same state, compared directly with no interpolation. This needs the same model and data versions. (ii) The smoke summary minus `single_mask_f100` from G1a (the same single masks on the f100 arrays, with the same corporation tax) is within £0.05bn of cost, 0.02pp of poverty and 0.01pp of Gini. The full-mask central total is not the reference, because a reduced-mask smoke cannot match it (Fable 5.2). | first remote run |
| G2 coverage | `CohortEngine.coverage(t)` for every year and both paths | rank_gap + second_order_gap < 1% of expected displaced in every year. Path runs use single displacement plus the pair mask in every year, so the series has no method break. If that fails in any year, raise K or use full masks for the whole path. Record the design actually used. | G0 |
| G3 UNEM01 stock (integration check, not validation) | Steady-state stock of the displaced by elapsed duration, from the engine at year 10 on the linear path with item C's probabilities | Stock shares under 6, 6–12, 12–24 and 24+ months reproduce UNEM01 (59.1 / 17.8 / 12.9 / 10.2%) within 2 points each; the tolerance allows for start-of-year timing. The stock level is within 5% of 203,000 × (mean completed spell) / 12, which is about 98,600 at the round-4 hazards. This check is circular, because the hazards were fitted to these shares, so it tests the plumbing only. | wave 2, with C |
| G4 2008-10 backcast | `analysis/recession_backcast.py` logic with spells on (item C) | The BHC poverty backcast error (+0.99pt against flat outturn with spells off) moves toward zero. Fail if the error grows or changes sign by more than its own size. | wave 2, with C |
| G5 unemployment effect | Year-10 unemployment effect on the linear path | The engine's steady-state stock is within 5% of the analytic value from the C inputs in use: 203,000 × mean completed spell / 12, converted with the OBR benchmark's own mapping of 1.67% of employees to +1.4pt. At the round-4 hazards that is about +0.29pt. Failing this holds the results. The gap to the OBR scenario's +1.4pt (about 4.9× at the round-4 hazards) is not gated; the paper reports it with its cause: a displaced flow with UNEM01 spells, against an unemployment stock. | after the first path run |
| G6 dividend-factor range (from item E) | Every place that interpolates household outcomes between dividend factors 1.00 and 1.15 (G1a, G1b, any statesim-array reuse) | Flag, and do not extrapolate, if a factor falls outside [1.00, 1.15]. E's upper-bound closure case gives 1.079 at 7%. The smoke runs at 1.00 and is compared with f100 directly. Path runs simulate each year at its own factor and are exempt, but every year with a factor below 1 (net saving negative, E's `net_saving_negative` flag) is listed in the results. | every run |
| G7 closed account | Closed-account profit by year from `--plan` | Recorded before the first path run. Scaled from round 4, the round-4 closure turns negative in year 3 and reaches about −£12.6bn in year 10 on the linear path. This is a specification artefact: the uplift is cumulative while the saving counts current lost pay only. Before any path result is reported, pre-register with item E two alternative closures and show them beside round 4: (a) saved cost counts the cumulative displaced pay; (b) the uplift is tied to the net saving. Do not fix the sign by retuning the uplift. | G0, with E |
| G8 pay factor | Distinct re-employment pay factors in a year | Exactly one. Otherwise `run_path` stops, and wave 2 adds runs for each factor. | every run |
| F1 take-up (from item F) | Expenditure take-up minus caseload take-up (F's `expenditure_takeup` and `caseload_takeup`), each year | ≥ −0.005 in every year. On failure, hold the results and do not tune q'. | wave 2, with F; needs benefit-unit flags, which the saved household arrays lack (household proxies only, see "Item F wired") |
| U1 weights | Each household's weights over (mask, mode, state) | Sum to one within 1e-12 in every year. With dynamics off the tolerance is 1e-12 + \|1 − ΣSPELL_WEIGHTS\| (about 1e-6), because statesim's spell weights sum to 0.999999 and are used unnormalised so that G1a matches exactly. Unit-tested on fakes and re-checked in the summary step. | every run |

## Commands (remote; never on the author's laptop)

Run from the repository root at `dynamics/integration`, with the project environment and `HUGGING_FACE_TOKEN` set.

```
python analysis/dynamics/run_path.py --gate-statesim             # G1a (needs statesim's saved arrays; no Microcosm)
python analysis/dynamics/run_path.py --smoke                     # G1b runs: 57 state runs + baselines (~30 min)
python analysis/dynamics/run_path.py --compare-smoke             # G1b (i), run by run
python analysis/dynamics/run_path.py --smoke --summarise         # G1b (ii), against G1a's single_mask_f100
python analysis/dynamics/run_path.py --plan --path linear        # G0/G2/G7 (one baseline load per period)
python analysis/dynamics/run_path.py --plan --path logistic
# after G0-G2 are recorded here:
python analysis/dynamics/run_path.py --path linear [--years 2027 2028]     # pair masks at K=4 by default, 71 runs/yr
python analysis/dynamics/run_path.py --path linear --summarise
```

Arrays go to `~/uk-ai-study-rescue/dynamics-arrays/<name>/<year>/` and summaries to `dynamics_results/run_path/`. Runs are resumable: existing files are skipped.

## Recorded results (2026-12-08)

Run on the author's Mac under the shared heavy-job lock (a deviation from "remote only", at the author's request). Reviewed by Fable 5.2.

| Gate | Status | Record |
|---|---|---|
| G0 | Pass | Year-by-year plan for both paths in `dynamics_results/run_path/plan_both_paths.json`; 72 runs a year including the baseline, 720 per path (about three times PLAN's budget of about 250) |
| G1a | Pass | Differences ≤ 1e-13 against `statesim.results.evaluate` (£2.9439657bn, BHC +0.524pt, AHC +0.461pt, Gini +0.184pt). Single-mask truncation: −£0.81bn, −0.033pt BHC, −0.043pt AHC, −0.010pt Gini |
| G1b | Pass (i) and (ii) | Maximum difference £0.0 on all 57 runs; smoke summary equals `single_mask_f100` exactly (£3.7899605bn). Smoke gap share 3.63% is diagnostic only (single masks) |
| G2 | Pass | Maximum gap share 0.73% on both paths (linear 0.10% rising to 0.73%). Design fixed at single plus pair mask, K = 4, risk rank. A 3.6% gap removed about 28% of the net cost in G1a, so 0.73% is roughly £0.16bn by year 10 pro rata |
| G6 | Flag recorded | Dividend factor below 1 in 2029-2036 on both paths (linear 0.9971 to 0.9767; logistic 0.9999 to 0.9694) |
| G7 | Recorded; reporting blocked | Linear profit +2.16, +0.28, −1.61 … −14.28 £bn (nominal; matches the −£12.6bn scaled from round 4 in 2027 terms); logistic −0.06 (2029) to −18.69 £bn. Alternative closures below must be implemented before any path result |
| G8 | Pass at plan stage | One pay factor (0.9) in every year |
| U1 | Pass for the smoke | |
| G3, G4, G5, F1 | Not run | G5 cannot be judged with dynamics off: the plan's ~76k unemployed is the within-year stock (cohort × 4.479/12); the G5 reference with the tail is cohort × 5.829/12 ≈ 98.7k, using each year's cohort size |

Scope of G1: a single cohort, person-order ranks, single masks and dividend factor 1.00. Cohort stacking, risk ranks and pair masks are untested in real simulations.

### Alternative closures (pre-registered, Fable 5.2)

Notation: P_i(t) = `displaced_by(t)`; L_i = pay + employer NI + employer pension; sums over eligible people with weights w_i; B_t = Σ w_i (1 − P_i(t)) (θ_i/θ̄) e_i × 1.15.

- **Round 4:** S_t = Σ w_i Σ_c cohort_c,i · lps(t − c) · L_i; U_t = u_t · B_t with u_t = 0.026 · C_t / 0.07; profit = S_t − U_t.
- **(a) Cumulative displaced pay:** S_t^a = Σ w_i P_i(t) L_i (lost-pay share 1 at every lag); U_t unchanged. Assumes re-employed workers' pay is matched by their new job's output. Unit test: a single 7% cohort equals `statesim.results.closed_account` with spells {12: 1.0}. Year-10 linear factor about 1.175, above the saved-run range.
- **(b) Uplift tied to net saving:** λ = U/S on the single-cohort 7% path at t = 0, computed at run time (about 0.54); u_t^b = min(u_t, λ · S_t / B_t); profit ≥ (1 − λ) S_t > 0. Changes survivor pay inside every simulation, so it needs its own runs (suggested years 1, 5, 10) and must be fixed after item C is wired.
- **Design consequence:** run each year at two bracketing dividend factors (about 0.95 and 1.20) and interpolate, as round 4 did between 1.00 and 1.15, so one set of arrays scores round 4 and (a) under any dynamics.
- **(c), NOT pre-registered** (literature review 2026-12-09, added 2026-12-09 without a Fable ruling): (a)'s base, U_t = ρκ S_t^a (ρ 0.15, κ 0.3), price pass-through phased to 0.3, s = 0.25 (docs/dynamics/closure.md). Planned on the linear path: dividend factor 1.0031-1.0205, inside the run factors in every year (G6). Arrays for 2027 and 2028 were run on 9 and 11 December 2026. **Lead case for path results since 11 December 2026** (chosen by the author after a Fable 5.2 recommendation, with the pilots already seen): always show κ 0.3 beside κ 1 at ρ 0.15 (arrays `uc-rk0.15`, run 11 December 2026 for 2027 and 2028), (a) beside them, and round 4 as a labelled comparison. Price gains to households are a memo item (`--price-household-share` defaults to 0).

### Tests 1-4 (2026-12-08, branch `dynamics-wiring`)

Reviewed by Fable 5.2 on 11 December 2026 (see "Fable 5.2 review of the path runs" below). Of the questions listed here, (c) is answered: λ is the one computed at the dynamics in use (0.4207 at the default share). (f) is overtaken: the pilot has been run. (a), (b), (d) and (e) were ruled on in a second review the same day (same section): (a) differencing only P(re-employed) in `HazardDynamics`; (b) the unemployed-months JSA rule versus a per-person alternative with the same aggregate; (c) which λ for closure (b) is "as pre-registered" (0.5415 at share 0, 0.4207 at C's default); (d) path-run defaults (C all-ages band, default share, `--jsa unemployed`, round-4 arrays, factors 0.95/1.20); (e) G3 judged only at share 0 for now; (f) launching the two-year pilot.

No shocked simulation was run. Tests 1 and 4 read statesim's saved `central_f100`/`central_f115` arrays. Test 2-3 plans loaded one baseline per period under the shared heavy-job lock (about 6 minutes for both paths).

**1. Pair-mask truncation** (`run_path.py --gate-statesim`, `dynamics_results/run_path/gate_G1a.json`). Single 7% cohort, statesim's person-order ranks, K = 4, f100/f115 blend; G1a still passes (differences ≤ 2e-13). The pair mask is ranks 0 and 1 together in **person order**, because the saved arrays use person-order ranks; path runs use risk ranks.

| Masks | Gap share | Cost £bn | BHC pt | AHC pt | Gini pt |
|---|---|---|---|---|---|
| Full (reference) | 0.23% (rank gap only) | 2.944 | +0.524 | +0.461 | +0.184 |
| Single minus full | 3.63% (second-order 3.40%) | −0.812 | −0.033 | −0.043 | −0.010 |
| Single + pair minus full | 1.05% (second-order 0.82%) | −0.148 | −0.003 | −0.006 | +0.001 |

The pair mask removes 82% of the single-mask cost truncation; what is left is £0.148bn, 5.0% of the net cost. Against full masks only the second-order gap counts (full masks carry the 0.23% rank gap too): 0.82% for single plus pair, 3.40% for single, so about £0.18bn and £0.24bn per point of second-order gap respectively. On the path (risk ranks) the total gap is at most 0.73% in year 10 (G2), so the pair-mask truncation should stay under about £0.13bn a year, a pro-rata reading only. Poverty and Gini truncation with the pair mask are negligible.

**2. Item C wired as `HazardDynamics`** (`--dynamics hazard`, C's all-ages band, `dynamics_results/run_path/*hazard*_plan.json`, summary `plan_hazard_closures_summary.json`). Only P(re-employed) is differenced (absorbing in C); P(inactive) is read as a level, so its fall after about 12 months needs no negative flows. `HazardDynamics.check` is exactly 0 for every band, lag 0-9 and inactive share 0, 0.253 and 0.412 (tests), and 0 in every plan year. With inactive share 0, year-1 lost pay is 0.43628 against statesim's 0.43592.

| Linear path | 2027 | 2028 | 2029 | 2032 | 2036 |
|---|---|---|---|---|---|
| Cohort size (that period's weights) | 203,224 | 203,569 | 203,997 | 205,448 | 205,448 |
| Unemployed, inactive share 0 | 75,933 | 88,832 | 94,683 | 99,495 | **99,873** |
| G5 reference, cohort × 5.833/12 | 98,788 | 98,955 | 99,163 | 99,869 | 99,869 |
| Unemployed, default share 0.253 | 77,464 | 93,406 | 101,874 | 111,112 | 113,053 |
| Inactive, default share | 26,750 | 54,877 | 74,081 | 101,214 | 109,414 |

- **G5 plumbing passes:** at share 0 the stock converges to cohort × mean completed spell / 12 (99,873 vs 99,869, 0.004%; C's fitted hazards give 5.833 months, round 4's rounded hazards 5.829). The stock is 98.7k-equivalent in 2027 weights and rises with the cohort size to 99.9k.
- **G3 first look passes at share 0:** year-10 stock shares by elapsed duration are 59.1 / 17.8 / 12.9 / 10.2%, equal to UNEM01 (circular, plumbing only). At the default share the 24+ share is 16.6%, but the engine buckets by time since displacement, not by current spell, and C sends returners from inactivity back to unemployment at duration zero; G3 is therefore only meaningful at share 0 until the stock is bucketed by spell duration.
- At the default share the unemployed stock is 13% higher (returns from inactivity to unemployment) and another 109k are inactive in year 10; displaced and not working ≈ 222k.
- Logistic path: the stock peaks at 189k (share 0) and 204k (default) in 2030 and falls to 12k and 20k by 2036 as cohorts shrink.

**3. Closures (a) and (b)** (`--closure round4|a|b`; `--plan` records all three). λ for (b) is computed at run time on the single-cohort 7% path at t = 0 with the dynamics in use: **0.5415** at inactive share 0 (the pre-registered "about 0.54") and **0.4207** at the default share, because the default lost pay share (0.561) raises S. Unit test: (a) on a single 7% cohort equals `statesim.results.closed_account` with spells {12: 1.0} to 1e-12. Profit (£bn, nominal) and dividend factor, item C wired, all-ages band:

| Path, inactive share | Year | Profit round 4 / (a) / (b) | Factor round 4 / (a) / (b) | u^b / u |
|---|---|---|---|---|
| Linear, 0 | 2027 | 2.16 / 9.07 / 2.45 | 1.0042 / 1.0177 / 1.0048 | 0.91 |
| | 2029 | −0.56 / 28.82 / 4.24 | 0.9990 / 1.0524 / 1.0077 | 0.51 |
| | 2031 | −4.19 / 51.14 / 5.83 | 0.9929 / 1.0866 / 1.0099 | 0.41 |
| | 2036 | −12.85 / 107.25 / 9.25 | 0.9790 / 1.1754 / 1.0151 | 0.33 |
| Linear, 0.253 | 2027 | 3.70 / 9.07 / 3.99 | 1.0072 / 1.0177 / 1.0078 | 0.91 |
| | 2029 | 4.06 / 28.82 / 8.03 | 1.0074 / 1.0524 / 1.0146 | 0.60 |
| | 2031 | 2.15 / 51.14 / 11.03 | 1.0036 / 1.0866 / 1.0187 | 0.47 |
| | 2036 | −5.32 / 107.25 / 16.04 | 0.9913 / 1.1754 / 1.0262 | 0.35 |
| Logistic, 0 | 2027 | 2.09 / 8.78 / 2.37 | 1.0041 / 1.0172 / 1.0046 | 0.91 |
| | 2030 | −1.41 / 64.88 / 8.98 | 0.9975 / 1.1137 / 1.0157 | 0.51 |
| | 2036 | −18.25 / 107.25 / 6.77 | 0.9702 / 1.1754 / 1.0111 | 0.24 |
| Logistic, 0.253 | 2027 | 3.58 / 8.78 / 3.86 | 1.0070 / 1.0172 / 1.0075 | 0.91 |
| | 2030 | 8.29 / 64.88 / 16.97 | 1.0145 / 1.1137 / 1.0298 | 0.59 |
| | 2036 | −14.76 / 107.25 / 10.57 | 0.9759 / 1.1754 / 1.0173 | 0.23 |

- Round 4 still turns negative in 2029 on the linear path at share 0, as with dynamics off, but by less: +0.99, −0.56 … −12.85 £bn against the dynamics-off +0.28, −1.61 … −14.28. Spells beyond 12 months add lost pay at lags of one year or more (about 0.10 of one cohort's labour cost by year 10, roughly £1.4bn). C's default share delays the sign change to 2033 and roughly halves year 10, because inactivity raises current lost pay.
- (a) does not depend on dynamics; its year-10 factor is 1.1754 (pre-registered "about 1.175"). (b) is positive in every year by construction; it cuts the survivor uplift to between 23% and 35% of the round-4 rate by year 10.
- **G6:** every closure-year factor on both paths and both shares lies in [0.9702, 1.1754], inside the run factors [0.95, 1.20]; nothing would be extrapolated.
- **Two-factor design** is the default for path runs (`--factors 0.95 1.20`, arrays in `f0.95/` and `f1.20/`, interpolated per closure in `--summarise`, which refuses to extrapolate). Run count from the plan: **143 a year** (71 state runs × 2 factors + baseline), so the two-year pilot is **286 runs**, not 144, and the full path about 1,430. Closure (b) needs its own arrays (`_ub` directories, tagged with their dynamics). Round-4/(a) arrays do not depend on the dynamics: `run_year` simulates the full run set (71 per factor) and pays survivors u_t, `engine.npz` keeps the person arrays of the account, and `--summarise` takes the dynamics flags, recomputes the account and interpolates at each closure's factor (test on fake two-factor arrays). Inactive share, JSA treatment and age bands are therefore scoring-time choices.

**4. Engine + C on a single 7% cohort against `rerun.json`** (`run_path.py --gate-spells`, `dynamics_results/run_path/gate_spells_single_cohort.json`). Statesim's rule probabilities, person-order ranks, K = 4 full masks, f100/f115 blend at the engine's own round-4 closed-account factor, corporation tax netted.

| Inactive share | JSA treatment | Cost £bn | BHC pt | AHC pt | Gini pt | Factor | JSA months per displaced |
|---|---|---|---|---|---|---|---|
| 0 | either | 2.950 (rerun 2.949) | +0.525 (0.525) | +0.461 | +0.184 | 1.0480 | 3.45 |
| 0.253 (default) | round 4 | **3.623** (rerun 3.622) | **+0.907** (0.907) | +0.911 | +0.366 | 1.0780 | 4.06 |
| 0.253 (default) | unemployed months only | **3.317** | **+0.929** | +0.940 | +0.378 | 1.0780 | 3.47 |
| 0.412 (raw X02) | round 4 | 4.040 (rerun 4.040) | +1.162 (1.162) | +1.203 | +0.483 | 1.0971 | 4.44 |
| 0.412 (raw X02) | unemployed months only | 3.543 | +1.198 | +1.249 | +0.502 | 1.0971 | 3.48 |

- **Reproduction passes:** with round 4's JSA treatment the engine matches every `with_jsa` row within £0.0012bn and 0.0002pt (tolerance £0.1bn and 0.03pt). The residual is the binning (4 grid steps a month against the rerun's 0.01 months). There is no JSA gap to explain once the treatment is the same.
- **Correct treatment** pays JSA only in unemployed months: jobs found at s carry min(s, 6) months, the unemployed at year end 6, and the inactive the rest of the expected unemployed months in the first six (mean 2.4 months). Total JSA months per displaced worker are 3.47, almost the 3.45 of share 0, because the exit hazard from unemployment is unchanged; only the destination changes. **The default-split cost is £3.32bn** (−£0.31bn against round 4's treatment), inside the [£1.50bn, £3.62bn] bracket of the rerun. The cost depends only on aggregate JSA months, so it does not depend on how those months are spread across people. BHC +0.93pt does depend on the spread, so report it as bracketed by [0.91, 1.01]. Against the round-4 central (£2.94bn, +0.52pt) the inactivity effect is +£0.37bn and +0.40pt.
- Remaining bias: inactive states with 3 JSA months read the `tax12` run, which taxes 6 JSA months (at most about £500 a person at the basic rate).

### Amendment (2026-12-08, branch `dynamics-wiring`)

- G6: path runs are no longer exempt. They run each year at the two bracketing factors 0.95 and 1.20 and interpolate at each closure's own factor; `--plan` lists any closure-year factor outside the run factors, and `--summarise` refuses to extrapolate.
- Commands: path runs are 71 state runs a year at each factor, 143 a year with the baseline. `--dynamics hazard` (item C) is now the default; `--closure round4|a|b`; `--gate-spells` is test 4.

### Fable 5.2 review of the path runs (2026-12-11)

Corrections and rulings. The pilot README has the figures.

- **AHC in 2028.** The uplift lifts one heavily weighted sample household over the line; it is not a general effect, as the earlier text said. Path results must come with `analysis/dynamics/year_diagnostics.py`: household bootstrap, largest households and cost split.
- **Poverty line.** Every run uses the baseline line of its year, so poverty is measured against an anchored line. Say so wherever it is reported.
- **Prices.** Nothing is deflated yet.
- **Interpolation.** Costs are understated by at least £0.017bn (2027) and £0.020bn (2028). Add one `s00_flag_re` run a year at dividend factor 1.00 before the full path.
- **Closure (b)** does not equal round 4 in year 1 at the default inactive share (ratio 0.910). λ is the one computed at the dynamics in use. The current (b) arrays are for the pilot only.
- **Round 4** stays as a labelled comparison.
- **JSA tax at lags of a year or more** is suspected to be overstated (£0.006bn in 2028, £0.016bn in 2036). Open.

**Second review, same day** (wording corrections above, and the questions left open under "Tests 1-4"):

- (a) Differencing only P(re-employed): accepted. Revisit if item C ever allows a second job loss.
- (b) The unemployed-months JSA rule: accepted as the default. Report single-cohort BHC with its bracket (0.91 to 1.01).
- (d) Path defaults: the all-ages band, `--jsa unemployed` and factors 0.95/1.20 are accepted, with one everyone-employed run a year at factor 1.00. The inactive share (0.253) stays the author's call.
- (e) G3 only at share 0: accepted as a plumbing check. It is circular, so do not cite it as validation.

### Next tests, in order

1. Pair-mask truncation on the statesim arrays (no simulation).
2. `--plan --dynamics hazard` on the linear path: stock converges to cohort × 5.829/12 (G5 plumbing, first look at G3).
3. Closures (a) and (b) in `--plan`, with item E.
4. Engine plus item C on a single cohort against `dynamics_results/spells_round4/rerun.json` (PR #45); `HazardDynamics.check` must be zero.
5. Two-year pilot, `--path linear --years 2027 2028` (286 runs with the two bracketing factors, about 2.2 hours at 27 s a run).
6. Full path with item C's dynamics and the two-factor design. The 720-run path with dynamics off under the round-4 closure is not justified.

### Item F wired (2026-12-09, branch `dynamics-takeup-wiring`)

Reviewed by Fable 5.2 on 11 December 2026 (sound as a draft; rulings below). The gradient fix was made after that review. No simulation was run. The branch contains item F (PR #41) by merge.

- **Wiring.** `run_path.py --takeup constant|f`, in `--plan` and `--summarise`. `constant` (the default) is the round-4 q' = 0.75, used by every result above. `f` evaluates F's `takeup.claim_probability` per (mask, year state) through `CohortEngine.weights(t, claim=callable)`. F's entitlement comes from the paired claim- and flag-mode runs (`engine.key_takeup_inputs`): claim-mode UC minus flag-mode UC is never negative in the 280 saved pairs, and it is positive exactly where the displaced unit is unflagged and entitled. `--takeup-setting` selects F's named q' and `--takeup-elasticity` its gradient. Take-up enters neither the account nor the runs, so `--plan` only records it and any saved arrays can be rescored.
- **Constant mode reproduces exactly.** With `--takeup constant`, `--gate-statesim` (G1a) and `--gate-spells` rewrite `gate_G1a.json` and `gate_spells_single_cohort.json` byte for byte. `--summarise` reproduces the three pilot summaries (`pilot_2027/summary_2027_2028_{round4,a,b}.json`) byte for byte, apart from the trailing newline of the committed copies. The existing test suite passes.
- **Unit tests** (`tests/dynamics/test_dyn_takeup_wiring.py`, fakes):
  - F at its round-4 setting equals the constant stub to 1e-12 on paired fake runs.
  - U1 holds with per-key claim probabilities at every setting and at ε up to 2.
  - Every claim probability lies in [0, 1].
  - Outcomes are linear in q'.
  - A `weights` callable that returns q' everywhere reproduces `weights(t)` bit for bit.
  - The only F-minus-stub gap is a household that is not entitled to UC but whose claim run differs.
- **Pilot rescored** (`pilot_2027/README.md`, "Take-up from item F"):
  - F at default equals constant q' to within £0.000001bn and 0.0000001pt in every closure and year. The two-household gap is explained there.
  - F's DWP setting (q' = 0.404) lowers cost by £0.045bn and £0.082bn (2027, 2028) and raises BHC poverty by 0.005pt and 0.009pt.
  - flags_only and full bound the take-up effect at −£0.098bn/−£0.177bn and +£0.033bn/+£0.059bn on cost.
  - The gradient, with mean q' held at 0.75, is a bound on who claims, not a test of the elasticity. It raises cost by £0.030bn to £0.031bn (2027) and £0.050bn to £0.052bn (2028). Corrected on 11 December 2026; the first version let mean q' fall to 0.52–0.61.
- **F1.** Not run. It needs benefit-unit flags, which the saved household arrays do not hold. The household-level proxies show expenditure take-up at least equal to caseload take-up in every row, but they are not F1 and no pass is recorded.
- **Not scoreable without new runs:** F's JSA age cap of 67 (`jsa_upper_age`), which changes JSA eligibility inside the simulations.
- **Rulings (Fable 5.2, 11 December 2026):**
  - (g) The "never displaced" reading counts, so the sensitivity does not apply under C without immediate re-employment.
  - (h) Set E_ref so that the realised mean q' is 0.75 (done). A fresh decision each year is acceptable if labelled.
  - (i) One pooled entitlement per household is acceptable: pair masks hold about 0.15% of the displaced.
  - (j) Use F's reading. The effect is about £0.000001bn.
  - (k) Yes: the state dependence through entitlement is what was meant.
  - F1 stays not run. Do not cite F's results as validated until it has been.
  - **For the author:** whether central take-up stays at about 88% or moves towards DWP's 72%. It moves the 2028 cost by £0.08bn.
- **The questions as put to Fable:**
  - (g) **The months_out = 0 sensitivity.** takeup.md asks for months_out = 0 units to keep their survey flag; engine.md's obligation says "never-displaced". Under C nobody has a spell clock of 0 (P(re-employed at 0) = 0), so the sensitivity is empty. On the run grid, however, 19% of a lag-0 cohort is binned at 0 months, and `YearState` keys pool lags, so the engine cannot tell a clock of 0 from re-employment before the year began. Which reading counts?
  - (h) **The gradient.** Should E_ref be the weighted mean entitlement (F's rule, which gives a realised mean q' of 0.52 to 0.61) or be chosen so that the realised mean is 0.75? And is a fresh decision each year acceptable in place of F's carry-forward, which needs joint state histories?
  - (i) **Household-level entitlement.** A pair mask with two displaced benefit units has one entitlement, their sum.
  - (j) **The two households** that lose a non-UC benefit in claim mode with no UC: F's reading (not entitled, so flag mode) against the stub's.
  - (k) **engine.md's earlier note** asks that the claim "depend on the state, so that the link between long spells and claiming is kept". F at defaults does not depend on spell length, but the state dependence enters through entitlement: in 2027, about 3% of the 0-month state is unflagged and entitled, against about 19.5% of the whole-year-without-pay states (`takeup_diagnostics.by_state`). Is that what was meant?
