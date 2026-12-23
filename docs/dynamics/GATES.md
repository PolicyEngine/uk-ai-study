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
| UW displaced-worker pay profile (added 2026-12-09) | Item C's lost-pay share, averaged over each of Upward and Wright's windows (0–1, 1–3, 3–5, 5–7, 7–10 years since displacement), against their monthly pay including zeros (accepted manuscript, col. 1). `analysis/dynamics/gate_uw.py`, item C only, no Microcosm. The engine's year states give the same windows within 1e-4 (`uw_gate.engine_profile`) | **Pass:** the model lies inside the 95% interval (estimate ± 1.96 s.e.) of the matched PSM estimate (Table 7) in every window. The tolerance is the target's own sampling error, because the model has none; s.e. is 0.027–0.051. A tighter band would be finer than the evidence. Fixed effects (Table 4) and the stayer control (Table D.2 col. 6) are reported beside it, not gated. Also reported, not gated: Upward and Wright's states (more than 40% unemployed at 3 months, under 15% at 12, more than 60% re-employed in year 1). Not circular, because C is fitted to UNEM01 stocks of all unemployed people. The exception is year 1 when j is calibrated to it: that window is then circular, and only years 1–10 count (`pass_years_1_10`). The 7–10 year window (s.e. 0.051) barely discriminates. The criterion was written into `uw_gate.py` before the gate first ran; year-1 losses by j had already been seen (see the record). | every change to C's inputs or j |
| U1 weights | Each household's weights over (mask, mode, state) | Sum to one within 1e-12 in every year. With dynamics off the tolerance is 1e-12 + \|1 − ΣSPELL_WEIGHTS\| (about 1e-6), because statesim's spell weights sum to 0.999999 and are used unnormalised so that G1a matches exactly. Unit-tested on fakes and re-checked in the summary step. | every run |

## Commands (remote; never on the author's laptop)

Run from the repository root at `dynamics/integration`, with the project environment and `HUGGING_FACE_TOKEN` set.

```
python analysis/dynamics/gate_uw.py                              # UW (item C only; seconds)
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

### Correction: re-employment rate for all ages (2026-12-11, branch `dynamics-immediate-reemployment`)

**This replaces every "LFS" j in the next section.** Fable 5.2 reviewed this branch on 11 December 2026 and found that the 1998-2003 rates (mean 39.5%) cover only people aged over 41, although they were applied to all ages. The all-ages series is in ONS RED02 up to May 2018 (spells.md, "Immediate re-employment"). The windows were set by the sources: 1997-2007 for the gate, the last 16 published quarters for projections. They were fixed before this series was run through the gate, but after Fable had estimated the rate needed to pass, so the result is not blind.

| Inactive share | j | 0–1 y | 1–3 y | 3–5 y | 5–7 y | 7–10 y | PSM pass | Pass, pay-restated |
|---|---|---|---|---|---|---|---|---|
| UW PSM (Table 7), ± 1.96 s.e. | | 0.367 ± 0.055 | 0.230 ± 0.053 | 0.179 ± 0.063 | 0.172 ± 0.071 | 0.120 ± 0.100 | | |
| 0 | 0.248 (1997-2007) | 0.353 | 0.131*+ | 0.106*+ | 0.101*+ | 0.100 | Fail | Fail |
| 0.253 (default) | **0.306 (1997-2007)** | 0.420 | 0.209 | 0.143 | 0.117 | 0.106 | **Pass** | **Pass** |
| 0.253 (default) | 0.244 (2014-2018) | 0.449* | 0.219 | 0.147 | 0.119 | 0.106 | Fail (year 1) | Pass |
| 0.412 (X02) | 0.339 (1997-2007) | 0.458*+ | 0.258 | 0.171 | 0.132 | 0.112 | Fail (year 1) | Fail (year 1) |

- **Not rejected, rather than validated.** The default inactive share meets the registered criterion with the 1997-2007 rate, by 0.002 in year 1 (0.420 against 0.422). It is the only setting with an estimated j that does.
  - The pass is not robust to sampling error: it needs a rate of at least 43.57%, and the estimate is 43.9% with a standard error of about 0.7 points.
  - The periods do not match: the target covers 1991-2007, the rate starts in 1997, and the model's own hazards are from 2025.
  - Years 1-10 pass at every j from 0.145 to 0.315 at the default share. That is the firmer result.
- **At the projection value the year-1 tension remains:** 0.449 at j = 0.244, against 0.445 with the old j.
- **The 2014-2018 row is not the gate.** It compares a later labour market with a 1991-2007 target. It is shown because 0.244 is the value for projections.

Rescored at the default inactive share (no new simulations):

| Case | j | Cost £bn | BHC pt | AHC pt | Gini pt |
|---|---|---|---|---|---|
| Single 7% cohort | 0.244 | 1.887 | +0.701 | +0.641 | +0.289 |
| Single 7% cohort | 0.306 | 1.524 | +0.639 | +0.563 | +0.266 |
| Pilot round4, 2027 | 0.244 | 0.128 | +0.078 | +0.061 | +0.028 |
| Pilot round4, 2028 | 0.244 | −0.089 | +0.096 | +0.010 | +0.045 |
| Pilot (a), 2027 | 0.244 | −2.019 | +0.078 | +0.061 | +0.048 |
| Pilot (a), 2028 | 0.244 | −5.302 | +0.096 | +0.006 | +0.091 |

The 2028 AHC figures rest on one sample household near the poverty line (PR #47, pilot README).

**Rulings (Fable 5.2, 11 December 2026), with what changed after the new series was found:**

- (l) Which j: the estimate, not the calibrated value. Fable confirmed **0.244** (2014-2018) as central for projections in a second review the same day. Quote it as 0.24, since nearby windows give 0.233 to 0.256. Show 0.306 (1997-2007) as the high row and 0.145 (2008-2013, a rate of 30.9%) as the low row; the low row has not been scored yet. 0.421 is a circular reference only. `--immediate-share` keeps its default of 0 here and should change when the full path is scored, after (p).
- (m) Add no new structure for the year-1 tension.
- (n) Keep the registered PSM target (0.367). The pay-restated reading stays a sensitivity.
- (o) Answered up to Q1 2018. Later years need an ONS ad hoc table or LFS microdata.
- (p) People re-employed at lag 0 keep their survey take-up flag. Not yet coded.
- (q) Do not make new closure (b) arrays at j.
- (r) Do not use the stayer control.

Fable could not open Upward and Wright (2019), so the target values have not been independently checked.

### Immediate re-employment and gate UW (2026-12-09, branch `dynamics-immediate-reemployment`)

**The "LFS" values of j in this section (0.190, 0.253, 0.287) are superseded by the correction above.**

Reviewed by Fable 5.2 on 11 December 2026; the rulings are in the correction above. No shocked simulation was run.

- **Change.** Item C and `HazardDynamics` take an immediate re-employment share j (`immediate_share`, `run_path.py --immediate-share`). A share j of the displaced is re-employed at lag 0 at the usual pay factor; the rest follow the hazards. See spells.md, "Immediate re-employment".
- **j = 0 reproduces exactly.** `--gate-statesim` and `--gate-spells` rewrite `gate_G1a.json` and `gate_spells_single_cohort.json` byte for byte. `--summarise` reproduces the three pilot summaries byte for byte (apart from the committed copies' trailing newline). The test suite passes, including 56 new tests in `tests/dynamics/test_dyn_immediate_reemployment.py`. Output names and saved settings change only when j ≠ 0 (a `-j<j>` tag).
- **j.** The estimate comes from the ONS LFS re-employment rate of redundant workers (mean 39.5% over 1998-2003), net of the model's own re-employment in months 0–3: **0.190** at inactive share 0 and **0.253** at the default share. Calibrated to the PSM year-1 loss instead, j is 0.206 and 0.421.

**Gate UW** (`dynamics_results/run_path/gate_UW.json`). Lost-pay share by window, flat 10% penalty, all-ages band.

- * marks a value outside the PSM 95% interval (the gate).
- + marks a value outside it once UW is restated relative to pay (a sensitivity, see below).
- The last five columns are reported, not gated.
- "U 0–3 m" is mean P(unemployed) over months 0–3. UW footnote 24 says their 3-month figure comes from interviews within three months, so this is probably the right reading of "more than 40% … after three months". "U 3.0 m" is the point value.

| Inactive share | j | 0–1 y | 1–3 y | 3–5 y | 5–7 y | 7–10 y | PSM pass | Pass, pay-restated | U 3.0 m | U 0–3 m (> 0.40) | U 9–12 m (< 0.15) | E, year-1 mean (> 0.60) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UW PSM (Table 7), ± 1.96 s.e. | | 0.367 ± 0.055 | 0.230 ± 0.053 | 0.179 ± 0.063 | 0.172 ± 0.071 | 0.120 ± 0.100 | | | | | | |
| UW PSM restated relative to pay | | 0.391 ± 0.059 | 0.245 ± 0.056 | 0.191 ± 0.067 | 0.183 ± 0.075 | 0.128 ± 0.107 | | | | | | |
| UW FE (Table 4), ± 1.96 s.e. | | 0.382 ± 0.053 | 0.259 ± 0.049 | 0.219 ± 0.059 | 0.224 ± 0.061 | 0.169 ± 0.082 | | | | | | |
| 0 | 0 | 0.436* | 0.141*+ | 0.108*+ | 0.102+ | 0.100 | Fail | Fail | 0.540 | 0.746 | 0.124 | 0.626 |
| 0 | 0.190 (LFS) | 0.372 | 0.133*+ | 0.106*+ | 0.101*+ | 0.100 | Fail | Fail | 0.437 | 0.605 | 0.101 | 0.697 |
| 0 | 0.206 (calibrated) | 0.367 (circular) | 0.132*+ | 0.106*+ | 0.101*+ | 0.100 | Fail | Fail | 0.428 | 0.593 | 0.099 | 0.703 |
| 0.253 (default) | 0 | 0.561*+ | 0.257 | 0.162 | 0.125 | 0.108 | Fail | Fail | 0.543 | 0.747 | 0.137 | 0.487 ✗ |
| 0.253 (default) | 0.253 (LFS) | 0.445* | 0.218 | 0.146 | 0.119 | 0.106 | **Fail (year 1, by 0.023)** | **Pass** | 0.406 | 0.559 | 0.103 | 0.617 |
| 0.253 (default) | 0.421 (calibrated) | 0.367 (circular) | 0.191 | 0.136 | 0.114 | 0.105 | Pass (year 1 circular; years 1–10 pass) | Pass | 0.314 | 0.432 | 0.080 | 0.703 |
| 0.412 (X02) | 0 | 0.641*+ | 0.339*+ | 0.207 | 0.148 | 0.118 | Fail | Fail | 0.545 | 0.748 | 0.146 | 0.399 ✗ |
| 0.412 (X02) | 0.287 (LFS) | 0.486*+ | 0.270 | 0.176 | 0.134 | 0.113 | Fail (year 1) | Fail (year 1) | 0.388 | 0.533 | 0.104 | 0.571 ✗ |
| 0.412 (X02) | 0.507 (calibrated) | 0.367 (circular) | 0.218 | 0.153 | 0.124 | 0.109 | Pass (year 1 circular; years 1–10 pass) | Pass | 0.269 | 0.369 ✗ | 0.072 | 0.703 |

**What the gate shows** (recorded without tuning anything):

- **Pre-registration caveat.** The criterion was written into `uw_gate.py` before the gate script first ran. The year-1 losses at each j had already been printed while j was being estimated, so the year-1 window is not blind.
- **Share 0 fails in years 1–7 under every reading.** With the LFS j, year 1 passes (0.372). Years 1–7 sit at 0.10–0.13 against 0.17–0.23, because the long run is only the 10% penalty. More j makes this worse.
- **Default share with the LFS j is the borderline case.** Years 1–10 pass, but year 1 (0.445) misses the PSM upper bound (0.422) by 0.023. It passes under two other readings of the target:
  - **Pay-restated.** The Table 4 note scales every column by the treated's total income at r = 0; the text (p.21) says mean pay. The text's "1% increase in total income" for benefit coefficient 0.011 fits the note. Read that way and restated relative to pay (matched r = 0 pay £1,526 against total income £1,627, Table 6), the year-1 target is 0.391 ± 0.059, and every window passes.
  - **Stayer control.** UW's general control group includes people who leave work, whereas the model assumes the job is kept, so the model's loss is larger than UW's like for like. Against Table D.2 col. 6 (stayer control, year 1 0.399 ± 0.063), year 1 passes. Later windows (0.32–0.38) do not, because the model has no tenure-related pay growth for stayers.
- **The raw X02 share with the LFS j fails year 1 under every reading** (0.486), and its year-1 re-employment is below 60%.
- **Calibrated j passes PSM in year 1 by construction, and then years 1–10 pass** at the default and X02 shares.
  - The 3-month check does not rule out j = 0.421 at the default share: its 0–3-month mean unemployment (0.432) meets UW's "more than 40%", and footnote 24 favours that window reading over the point value at 3.0 months (0.314).
  - What separates it from the LFS estimate (0.253) is the LFS re-employment rate alone: j = 0.421 implies 53% of redundant workers employed within three months, against the 36–42% measured.
- **Inference, conditional on the general-control PSM target as registered.** No setting with an estimated j passes. The pattern is a tension between year 1 (few early exits from work) and years 1–7 (lasting non-employment, which UW attribute to self-employment, sickness and family care). Share 0 fits year 1; the default share fits years 1–10.
  - Under the pay-restated reading, the default share with the LFS j fits every window, so the tension may come from definitions rather than structure.
  - If Fable reads the target as registered, candidate structures are a spell-duration-dependent inactive share or `never_return` from year 1.
- **FE (Table 4)** is harder to meet in years 1–7 at every setting.
- **j = 0.253 at inactive share 0.253 is a coincidence** (0.2526 against 0.2534), not a bug. j comes from the LFS rate net of the model's own three-month re-employment.
- **G5.** With j > 0 the unemployed stock and the G5 reference both scale by 1 − j, because the j share never enters unemployment. G5's plumbing test is unchanged, and the unemployment effect falls by the factor 1 − j.

**Single cohort rescored** (`run_path.py --gate-spells --immediate-share j`, files `gate_spells_single_cohort_j<j>.json`; statesim's arrays, K = 4 full masks, JSA in unemployed months only, corporation tax netted). `HazardDynamics.check` is 0 in every case.

| Inactive share | j | Cost £bn | BHC pt | AHC pt | Gini pt | Dividend factor | Year-1 lost pay | JSA months |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 2.950 | +0.525 | +0.461 | +0.184 | 1.0479 | 0.436 | 3.45 |
| 0 | 0.190 (LFS) | **1.907** | **+0.415** | +0.318 | +0.150 | 1.0326 | 0.372 | 2.79 |
| 0 | 0.206 (calibrated, by interpolation) | about 1.82 | about +0.41 | | | | 0.367 | |
| 0.253 | 0 | 3.317 | +0.929 | +0.940 | +0.378 | 1.0780 | 0.561 | 3.47 |
| 0.253 | 0.253 (LFS) | **1.834** | **+0.692** | +0.630 | +0.285 | 1.0500 | 0.445 | 2.59 |
| 0.253 | 0.421 (calibrated) | 0.851 | +0.524 | +0.421 | +0.223 | 1.0314 | 0.367 | 2.01 |

- **Direction and size.** Poverty falls roughly in proportion to 1 − j (BHC −21% at j = 0.19). JSA months fall by exactly 1 − j. Cost falls by more (−35%) because it is a small difference of large terms. Cost before corporation tax is exactly linear in j: −£15.8bn per unit of j at share 0 and −£20.0bn at the default share. Both lines meet at about −£6.7bn at j = 1, where the share no longer matters: with everyone re-employed at once the government would gain, because survivor-uplift and dividend revenue exceed the tax lost on a 10% pay cut. The closed account falls with j, since less pay is saved: corporation tax drops from £6.13bn to £4.17bn at share 0. That offsets about £2bn of the £3bn fall in cost before corporation tax.
- **G6.** Every factor lies in [1.0140, 1.0780], inside statesim's [1.00, 1.15]; nothing is extrapolated.
- **The `*_minus_rerun_*` fields in the j > 0 files are not a reproduction check.** `rerun.json` was made at j = 0.
- **Comparison.** The share-0 LFS row (£1.91bn, +0.42pt) is below the round-4 central (£2.94bn, +0.52pt). The default-share LFS row (£1.83bn, +0.69pt) has lower cost than round 4 but higher poverty.

**Pilot rescored** (2027–2028 linear, `--summarise --immediate-share j`, default inactive share, files `linear_exposure_hazard-idefault-all-jsaunemployed-j<j>_pairK4_risk_u4_<closure>_summary.json`):

| Closure | Year | j | Cost £bn | BHC pt | AHC pt | Gini pt | Profit £bn | Dividend factor |
|---|---|---|---|---|---|---|---|---|
| round4 | 2027 | 0 | 0.270 | +0.102 | +0.092 | +0.037 | 3.70 | 1.0072 |
| round4 | 2027 | 0.253 (LFS) | **0.123** | **+0.077** | +0.060 | +0.028 | 2.27 | 1.0044 |
| round4 | 2027 | 0.421 (calibrated) | 0.025 | +0.060 | +0.039 | +0.022 | 1.32 | 1.0026 |
| round4 | 2028 | 0 | 0.092 | +0.133 | +0.057 | +0.059 | 4.29 | 1.0081 |
| round4 | 2028 | 0.253 (LFS) | **−0.096** | **+0.094** | +0.008 | +0.044 | 2.21 | 1.0042 |
| round4 | 2028 | 0.421 (calibrated) | −0.220 | +0.069 | −0.024 | +0.034 | 0.82 | 1.0016 |
| a | 2027 | 0 | −1.438 | +0.102 | +0.092 | +0.052 | 9.07 | 1.0177 |
| a | 2027 | 0.253 (LFS) | **−2.041** | **+0.077** | +0.060 | +0.048 | 9.07 | 1.0177 |
| a | 2027 | 0.421 (calibrated) | −2.440 | +0.060 | +0.038 | +0.044 | 9.07 | 1.0177 |
| a | 2028 | 0 | −4.482 | +0.133 | +0.053 | +0.100 | 18.64 | 1.0352 |
| a | 2028 | 0.253 (LFS) | **−5.333** | **+0.094** | +0.004 | +0.091 | 18.64 | 1.0352 |
| a | 2028 | 0.421 (calibrated) | −5.898 | +0.069 | −0.029 | +0.085 | 18.64 | 1.0352 |

- **Closure (a)'s account does not move with j** (profit and factor identical), as it should: (a) counts all cumulative displaced pay. Its cost therefore falls more than round 4's, since there is no offsetting fall in corporation tax.
- **Round 4's profit roughly halves at j = 0.253**, because current lost pay falls.
- **G6.** All factors lie in [1.0016, 1.0352], inside the run factors [0.95, 1.20].
- **Closure (b) needs new arrays.** Its λ and its tied uplift u_t^b depend on lost pay saved, so its survivor pay changes with j. Its arrays were made at j = 0. `--summarise --closure b --immediate-share j` finds no `_ub` arrays for the j tag and stops. The arrays have not been made.

**Questions put to Fable** (continuing the list above; answered in the correction above):
- (l) **Which j.** The candidates:
  - the LFS-estimated j, specific to each inactive share (0.190 at share 0, 0.253 at the default);
  - a j calibrated to Upward and Wright's year 1 (0.206 or 0.421). This is circular in year 1 and implies 53% of redundant workers re-employed within three months, against the 36–42% the LFS measures.
- (m) **The tension gate UW exposes,** if the target is read as registered, between year 1 (few early exits to inactivity) and years 1–7 (lasting non-employment). Options:
  - a spell-duration-dependent inactive share;
  - `never_return` allowed from year 1;
  - accepting failure in one range of windows.
- (n) **Upward and Wright's denominator.** Is it total income (the Table 4 note, which the benefit "1% of total income" sentence supports) or pay (the text, p.21)? The year-1 target is 0.391 or 0.367, and under 0.391 the default share with the LFS j passes every window.
- (r) **Counterfactual.** UW's general control group includes people who leave work; the model's counterfactual keeps the job. Should gate UW also accept the stayer control (D.2 col. 6) in year 1, where the default share with the LFS j passes?
- (o) **Re-score with 2025 data. Still open: RED02 cannot answer it (checked 2026-12-09).** The current RED02 (`red02nov2026.xlsx`, released 17 November 2026, downloaded with approval and not committed) has no re-employment rate. It has redundancy levels and rates by age, industry and region only (`analysis/dynamics/red02_immediate_share.py`, `dynamics_results/run_path/red02_immediate_share.json`; spells.md, "Newer data"). So j stays 0.190, 0.253 and 0.287 from the 1998-2003 LFS rates, and gate UW is unchanged. Should a current rate be requested from ONS (an ad hoc LFS table of people redundant in the last three months by status at interview) or computed from LFS microdata? The JSON's R0 values (0.254, 0.191, 0.152) turn any such rate into j in one line.
- (p) **Open question (g) changes.** With j > 0, some displaced people do have a 0-month spell clock (P(re-employed at lag 0) = j). They get the constant q' like everyone else, and under item F they read the "re" runs. Should they keep their survey flag (takeup.md's months_out = 0 sensitivity)?
- (q) **New closure (b) arrays at the chosen j.** Should they be made (286 runs for the pilot)? They depend on the λ ruling (c).

## G4: 2008-10 backcast, how it will be read (written 11 December 2026, before the first run)

Script: `analysis/dynamics/gate_g4.py`, on statesim's saved `uplift_u0` arrays (no survivor uplift, dividend factor 1.00, K = 3). No new simulation, no closed account.

- **Registered rule, unchanged.** Same 2.6% inflow, spells on. It passes if the BHC error against a flat outturn shrinks. It is expected to pass almost by construction: with the same inflow, people who find work again lose less pay, so the shock is smaller. A pass here is not validation.
- **Matched-stock rows, NOT pre-registered.** The inflow is scaled so that average unemployment rises by 2.6% of employees, the size of the historical rise. `matched_flow3` (three equal yearly cohorts, third year read) is the row to judge the model by. The same rule is applied and reported next to the registered verdict.
- **Comparators, not targets.** Absolute BHC poverty fell 1.2 points from 2007-08 to 2010-11 (IFS C124, Table 4.6) and AHC rose 0.4 (not significant, Table 4.5). Bargain et al. (2013, IZA DP 7737, Table A.6) put the fixed-line fall of 1.9 points from 2008 to 2010 at −1.7 from tax-benefit policy and −0.2 from everything else. "Everything else" is closer to what this model simulates, but it also holds pay, pensions and population change.
- No parameter is changed because of the result.

### G4 results (11 December 2026, revised after a Fable 5.2 review the same day)

Points of absolute BHC / AHC poverty. Household-bootstrap s.e. are 0.01-0.06 (BHC) and 0.02-0.08 (AHC). Full output: `dynamics_results/gate_g4/gate_g4.json`. Rows marked † were added after the first run, following the review.

| Row | Displaced, total | Unemployed | Inactive | BHC | AHC |
|---|---|---|---|---|---|
| Old backcast (five draws, all sectors) | 2.6 | 2.6 | 0 | +0.99 | +1.20 |
| Bridge: spells off, survey take-up | 2.6 | 2.6 | 0 | +1.00 | +1.13 |
| Bridge: spells off, central take-up | 2.6 | 2.6 | 0 | +0.92 | +1.08 |
| **Registered: same inflow, spells on** | 2.6 | 0.99 | 0.34 | **+0.40** | +0.49 |
| **Matched stock, three equal years** | 15.6 | 2.6 | 1.89 | **+1.59** | +1.88 |
| One cohort | 6.8 | 2.6 | 0.90 | +1.06 | +1.30 |
| Nobody becomes inactive | 16.8 | 2.6 | 0 | +0.82 | +1.02 |
| Inactive share set to the ONS ratio (0.094) † | 16.4 | 2.6 | 0.71 | +1.11 | +1.34 |
| No return from inactivity † | 16.8 | 2.6 | 3.60 | +2.32 | +2.69 |
| Job-finding rates halved | 7.5 | 2.6 | 0.73 | +1.18 | +1.40 |
| 14.5% re-employed at once | 18.3 | 2.6 | 1.89 | +1.63 | +1.92 |
| Inflow front-loaded 3:2:1 † | 23.7 | 2.6 | 2.72 | +2.06 | +2.40 |
| Front-loaded, job-finding rates halved † | 9.3 | 2.6 | 0.90 | +1.30 | +1.53 |

Displaced, unemployed and inactive are % of employees; "displaced, total" is over the one or three years.

- **Recorded as: pass as registered, with a failed substantive reading.** The registered error falls from +0.92 to +0.40 only because the shock is smaller: unemployment rises by 0.99% of employees instead of 2.6%. (The change is measured from the bridge row, so that only spells differ; against the paper's +0.99 the verdict is the same.)
- **Matched-stock reading (not pre-registered): fail.** With the historical unemployment rise, every design with exits to inactivity gives a larger error than spells off, +1.06 to +2.32 against +0.92.
- **Exits to inactivity are the largest part of this, not all of it.** With none the error is +0.82. With the share set so that inactivity rises by as much per unemployed person as in the ONS data, the reading still fails (+1.11).
- **The default adds too much inactivity for 2008-10.** From 2008 Q1 to 2010 Q1 the unemployment rate rose 2.8 points and the 16-64 inactivity rate 0.6 points. At the 2008 Q1 population that is 3.4% and 0.9% of employees, a ratio of 0.27; the three-year flow gives 0.73. The ONS figure is net of changes in study, retirement and State Pension age, and one net figure cannot separate the inactive share from job-finding rates and returns, so it does not estimate the share.
- **The paper's 2.6 understates the stock.** It applies percentage points of the labour force to employees. At 3.4% of employees the spells-off row is +1.21 and the three-year flow +2.13, so the conclusion is stronger, not weaker.
- **The all-person outturn is a hard yardstick.** Bargain et al. attribute −1.7 of a −1.9 point fixed-line change (2008-2010) to policy. The breakdown by age group in the JSON was added after the first run and is descriptive; no cell of it is evidence of fit.

**Rulings (Fable 5.2, 11 December 2026):** keep the inactive share at 0.253 and show the existing bounds, 0 and the raw X02 share of 0.41, with the inactive stock printed for each year. Do not add a row fitted to 2008-10, which would look like an estimate. The ten-year runs may go ahead, with poverty worded as follows:

> Poverty levels are not validated. Against 2008-10 the model overstates the all-person rise under every reading: +0.4 to +2.3 points, against an outturn of −1.2, and the result is sensitive to exits to inactivity. Read differences between scenarios, not levels.

**Limits.** 2027-28 policy and population; private employees only; K = 3 (1.3% of displaced people not covered); and every extra unemployed person is modelled as a layoff, while in 2008-10 part of the rise was slower hiring. No parameter has been changed.

## Item I: youth hiring margin (registered 12 December 2026, before the first scored row)

Rules in `docs/dynamics/youth_hiring.md`, section 5, "Checks registered before scoring" (I1 to I6). Coverage for G2
is the scoring engine's, not the main case's saved figure. Results, 12 December 2026 (`analysis/dynamics/youth_score.py`):

- **I1 conservation:** pass in every year and share.
- **I2 identity:** pass; s = 0 reproduces cost, BHC and AHC of the main long-run rows to 1e-9.
- **I3 arrays:** pass at s ≤ 0.5 (gap 0.49% and 0.78% in 2029-30). **s = 1 fails G2** in 2028-29 (1.05%) and 2029-30
  (1.47%) and is shown only as a stress row.
- **I6 direction:** as expected at every share and both ends.
