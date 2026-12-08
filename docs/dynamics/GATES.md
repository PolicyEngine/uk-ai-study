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
| G1b year-1 smoke | `run_path.py --smoke`: single 7% cohort in 2027-28, dynamics off, person-order ranks, single masks at K = 4 (57 runs plus baselines). Then `--compare-smoke` | For every run, the household `gov_balance` and `hbai_household_net_income` are within £1 of statesim's saved arrays for the same state, interpolated to the smoke's dividend factor. The comparison is like-for-like, so the model and data versions must match the statesim arrays (Fable 5.2: a reduced-mask smoke cannot be compared with the full-mask central total). Also run `--summarise`: the year-1 summary minus the G1a single-mask diagnostic must be within £0.05bn of cost, 0.02pp of poverty and 0.01pp of Gini. | first remote run |
| G2 coverage | `CohortEngine.coverage(t)` for every year and both paths | rank_gap + second_order_gap < 1% of expected displaced in every year. If single displacement fails in a year, add the pair mask for ranks 0 and 1 in that year. If it still fails, raise K or use full masks. Record the design actually used. | G0 |
| G3 UNEM01 stock | Steady-state stock of the displaced by elapsed duration, from the engine at year 10 on the linear path with item C's probabilities | Stock shares under 6, 6–12, 12–24 and 24+ months reproduce UNEM01 (59.1 / 17.8 / 12.9 / 10.2%) within 2 points each; the tolerance allows for start-of-year timing. The stock level is within 5% of 203,000 × (mean completed spell) / 12, which is about 98,600 at the round-4 hazards. | wave 2, with C |
| G4 2008-10 backcast | `analysis/recession_backcast.py` logic with spells on (item C) | The BHC poverty backcast error (+0.99pt against flat outturn with spells off) moves toward zero. Fail if the error grows or changes sign by more than its own size. | wave 2, with C |
| G5 OBR comparison | Year-10 unemployment effect on the linear path | The engine's steady-state rise in the unemployment rate lies in [0.2, 0.4]pt; the analytic value is about +0.29pt, using the OBR benchmark's own mapping of 1.67% of employees to +1.4pt. The paper states the gap to the OBR scenario's +1.4pt, about 4.9×, and its cause: a displaced flow with UNEM01 spells, against an unemployment stock. A value outside the band holds the results until it is explained. | after the first path run |
| G6 dividend-factor range (from item E) | Every place that interpolates household outcomes between dividend factors 1.00 and 1.15 (G1a, G1b, any statesim-array reuse) | Flag, and do not extrapolate, if a factor falls outside [1.00, 1.15]. E's upper-bound closure case gives 1.079 at 7%. Path runs simulate each year at its own factor and are exempt, but every year with a factor below 1 (net saving negative, E's `net_saving_negative` flag) is listed in the results. | every run |
| G7 closed account sign | Closed-account profit by year from `--plan` | Recorded before the first path run. A negative profit path, which the engine.md estimate expects from about year 2 on the linear path, is reported as a finding, with E's signed lines. It is not suppressed and not fixed by retuning the uplift. | G0 |
| G8 pay factor | Distinct re-employment pay factors in a year | Exactly one. Otherwise `run_path` stops, and wave 2 adds runs for each factor. | every run |
| F1 take-up (from item F) | Expenditure take-up minus caseload take-up (F's `expenditure_takeup` and `caseload_takeup`), each year | ≥ −0.005 in every year. On failure, hold the results and do not tune q'. | wave 2, with F |
| U1 weights | Each household's weights over (mask, mode, state) | Sum to one within 1e-12 in every year. Unit-tested on fakes and re-checked in the summary step. | every run |

## Commands (remote; never on the author's laptop)

Run from the repository root at `dynamics/integration`, with the project environment and `HUGGING_FACE_TOKEN` set.

```
python analysis/dynamics/run_path.py --gate-statesim             # G1a (needs statesim's saved arrays; no Microcosm)
python analysis/dynamics/run_path.py --smoke                     # G1b runs: 57 state runs + baselines (~30 min)
python analysis/dynamics/run_path.py --compare-smoke             # G1b comparison
python analysis/dynamics/run_path.py --plan --path linear        # G0/G2/G7 (one baseline load per period)
python analysis/dynamics/run_path.py --plan --path logistic
# after G0-G2 are recorded here:
python analysis/dynamics/run_path.py --path linear [--masks pair] [--years 2027 2028]
python analysis/dynamics/run_path.py --path linear --summarise
```

Arrays go to `~/uk-ai-study-rescue/dynamics-arrays/<name>/<year>/` and summaries to `dynamics_results/run_path/`. Runs are resumable: existing files are skipped.
