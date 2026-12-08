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
  4. All years are reported in constant 2027-28 prices.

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
| F1 take-up (from item F) | Expenditure take-up minus caseload take-up (F's `expenditure_takeup` and `caseload_takeup`), each year | ≥ −0.005 in every year. On failure, hold the results and do not tune q'. | wave 2, with F |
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

### Next tests, in order

1. Pair-mask truncation on the statesim arrays (no simulation).
2. `--plan --dynamics hazard` on the linear path: stock converges to cohort × 5.829/12 (G5 plumbing, first look at G3).
3. Closures (a) and (b) in `--plan`, with item E.
4. Engine plus item C on a single cohort against `dynamics_results/spells_round4/rerun.json` (PR #45); `HazardDynamics.check` must be zero.
5. Two-year pilot, `--path linear --years 2027 2028` (about 144 runs, about 65 minutes).
6. Full path with item C's dynamics and the two-factor design. The 720-run path with dynamics off under the round-4 closure is not justified.
