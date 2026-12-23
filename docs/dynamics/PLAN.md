# Dynamics extension: plan

Status: wave 1 started 2026-12-08. Plan reviewed by Fable 5.2 (delegated reviewer for judgement calls).
Tracking issue: see GitHub issue "Dynamics extension: tracking".

## Where this lives

- A third track in this repo, not Paper A's main text and not a rival to Paper B (#13).
- Code: `uk_ai_study/dynamics/`, `analysis/dynamics/`, `tests/dynamics/`, sources in `docs/dynamics/<item>.md`,
  outputs in `dynamics_results/` (never `results/`, which `analysis/rebuild.py --check` polices).
- Branch: `dynamics/integration`, cut from `e0f6522` on `revision/referee-round-4` (PR #26), because the
  round-4 `statesim` engine exists only there. Item PRs target `dynamics/integration`. Nothing is pushed to
  `revision/referee-round-4`; PR #26 is never merged from this track.
- Paper A takes one row from this track: the steady-state flow that round-4 plan item 6 promises.
- The engine takes the macro path (displacement, survivor wage, capital return by year) as an input, so it is
  the micro layer Paper B needs. Endogenous prices and capital accumulation stay with OG-UK (#13).

## Method

"Multi-year cohort accounting on a statically aged cross-section" — not "dynamic microsimulation": nobody
ages, no one enters. Each year a cohort is displaced; year t holds cohorts at lags 0, 1, 2, ..., each in a
state (months out this year, pay factor when working, exited to inactivity, claim mode). Outcomes are exact
first-order expectations over household states, reusing statesim's rank trick, `expectation`, `benefit_mix`
and `takeup_mix`. No random draws (at 0.7%/yr draw noise would swamp the signal).

- Horizon 2027-28 to 2036-37, 0.7% of baseline employees a year (cumulative 7.0%).
- Headline window years 1-5 (inside the OBR forecast); years 6-10 labelled projection.
- Survivor uplift phases in with cumulative displacement (0.26 points a year).
- Budget about 24 simulations a year, about 250 total, remote only.

## Frozen files (no wave-1 session edits these)

`pyproject.toml`, `uv.lock` (no new dependencies: numpy and pandas only; lazy imports for optional LFS path),
`README.md`, `paper/**`, `results/**`, `analysis/emit_tex_values.py`, `analysis/rebuild.py`,
`uk_ai_study/{shocks,runner,exposure,data,checkpoint}.py`, `statesim/**`, `docs/referee/**`.

Tests run on fakes (CI has no Microcosm). Test files are named `tests/dynamics/test_dyn_<item>.py`.

## Wave 1 (parallel)

| Item | Owns | Interface |
|---|---|---|
| A indices | `uk_ai_study/dynamics/indices.py`, `uk_ai_study/dynamics/data/exposure_extra_*.csv`, `analysis/dynamics/build_index_crosswalks.py`, `analysis/dynamics/index_comparison.py`, `tests/dynamics/test_dyn_indices.py`, `docs/dynamics/indices.md` | `exposure(groups, measure, normalisation)` |
| B engine | `uk_ai_study/dynamics/engine.py`, `uk_ai_study/dynamics/paths.py`, `analysis/dynamics/run_path.py`, `tests/dynamics/test_dyn_engine.py`, `docs/dynamics/engine.md`, `docs/dynamics/GATES.md` | consumes C/E/F functions below (stubs until they land) |
| C spells | `uk_ai_study/dynamics/spells.py`, `uk_ai_study/dynamics/data/unem01_*.csv`, `uk_ai_study/dynamics/data/x02_*.csv`, `analysis/dynamics/calibrate_spells.py`, `uk_ai_study/dynamics/lfs_panels.py` (optional), `tests/dynamics/test_dyn_spells.py`, `docs/dynamics/spells.md` | `state_probabilities(age_band, lag_months)` -> out / re-employed / inactive; `pay_factor(lag_years)` |
| E closure | `uk_ai_study/dynamics/closure.py`, `uk_ai_study/dynamics/data/ownership_*.csv`, `tests/dynamics/test_dyn_closure.py`, `docs/dynamics/closure.md` | `account(labour_cost_saved, survivor_cost, params)` |
| F take-up | `uk_ai_study/dynamics/takeup.py`, `tests/dynamics/test_dyn_takeup.py`, `docs/dynamics/takeup.md` | `claim_probability(entitlement, months_out, base_flag)` |

## Wave 2 (after B merges and one remote single-year smoke run passes)

- Integration of C, E, F into `run_path.py` (B's owner only).
- D+G merged, `labour_supply.py`: survivors and partners of the displaced only (never the displaced).
- H `assets.py` (depends on B, C). I `youth.py` (depends on B, A). `validate.py` gates. Write-up in `paper/sections/dynamics.tex`.

## Wave 3 (optional)

J `mobility.py` (decomposes C's penalty by destination; must not add to it), price pass-through real-income
table, OG-UK coupling.

## Defaults, ranges, checks

Provenance tags: [repo] read in repo; [web] confirm on source page; [recall] verify at the place named;
[choice] author's choice. Every [recall]/[web] number must be verified against the primary source by the
session that uses it, and the verified citation (author, year, venue, page/table) recorded in its doc.
Never invent a number or citation; if a figure cannot be verified, mark it "unverified" and use a range.

### A. Exposure indices
- Default C-AIOE unchanged. Already packaged: `c_aioe`, `felten_aioe`, `eloundou_beta`, `dsit_aioe`, `dsit_llm`.
- Check whether LM-AIOE (Felten, Raj & Seamans 2023) is the existing `dsit_llm` (DfE 2023 Annex 1) before adding a duplicate.
- Add ILO refined index: Gmyrek et al. (2025), ILO Working Paper 140, doi 10.54394/HETP0387 [web].
- Add Henseke et al. (2025, arXiv:2507.22748) only if occupation-level scores are public. Optional: one usage-based index (Anthropic Economic Index) if an occupation-level release exists.
- Report min-shift and rank normalisation. Unit: each index reproduces its source's published top/bottom occupations; Spearman at unit-group level (412) and major-group level. Benchmark: under ILO, group 4 (administrative and secretarial) ranks first.
- Gate: Gini rises and decile-10 transition share exceeds decile 1 under each index.

### B. Engine
- Sensitivity: front-loaded logistic adoption with same cumulative 7%.
- Unit: one cohort, spells inside the year, dynamics off returns statesim's `lost_pay_share` (0.436); probabilities sum to one; cohort stacking equals brute-force enumeration on a toy table.
- Gates: year 1 at 7% reproduces statesim central case at e0f6522 (do not hard-code £2.94bn); second-order coverage gap under 1% of expected displaced.
- Magnitudes: 0.7% x 29.0m ≈ 203,000 displaced a year; steady-state stock near 100,000 (≈ +0.3pt unemployment rate) vs OBR scenario +1.4pt. State the gap.
- Step 0: check whether Microcosm weights/demographics vary by year.

### C. Spells and re-employment
- Hazards 0.206 / 0.192 / 0.068 monthly for 0-6, 6-12, 12+ months (round-4 fit to ONS UNEM01 2025) [repo]; range x0.5-1. Age-specific from UNEM01 age tables [verify bands].
- UNEM01 exits include exits to inactivity: split with ONS X02 flows (U->E vs U->I) [verify]. Flag to author: affects Paper A.
- Penalty 10% flat (Upward & Wright 2019, Economica 86(341)) [repo]; range 0-20%. Verify event-study profile before adding any recovery.
- Corroboration [recall, verify]: Arulampalam (2001, EJ); Hijzen, Upward & Wright (2010, JHR); Davis & von Wachter (2011, BPEA); Braxton & Taska (2023, AER).
- Unit: steady-state duration stock reproduces UNEM01 shares 59.1/17.8/12.9/10.2 [repo].
- Gate: 2008-10 backcast (+0.99pt BHC vs flat outturn) moves toward zero with spells on.
- Optional LFS five-quarter refinement (`--lfs-panels PATH`), reusing patterns from PolicyEngine/young-worker-nics `neet.py` and PolicyEngine/nics-exemption-inactive-employees `lfs.py`. Panels are licensed and not on the author's laptop.

### E. Closure
- Defaults CT 25%, payout 50%, UK-household share s = 0.5, phi = 1 [repo, round 4].
- s: ONS "Ownership of UK quoted shares: 2024" rest-of-world 58.8% [web]; individuals ~11% [recall]. Range s 0.1-0.5; note quoted shares exclude owner-managed companies.
- Payout: source it (ONS Blue Book, PNFC accounts) or range it.
- Arulampalam, Devereux & Maffini (2012, EER) is CT incidence on wages only — use only for a wage-shifting row.
- Price pass-through pi: corner cases pi = 0 and pi = 1 plus labelled midpoint; Harasztosi & Lindner (2019, AER) as an analogy only [verify].
- No reinvestment-to-wage-growth channel (general equilibrium, Paper B).
- Read model variables `shareholding`, `corporate_sector_wealth` and justify the dividend allocation rule.
- Unit: each £1 sums to 100 across lines; at 7%: profit £24.5bn, tax £6.1bn, UK payout £4.6bn [repo].

### F. Take-up
- Not a logistic fitted on baseline flags (recovers the 0.55 data-build seed, not behaviour).
- Default round-4: 88% among entitled existing unemployed, q' = 0.75; JSA 26 weeks at £95.55 [repo].
- External check and lower sensitivity: DWP take-up statistics FYE 2025, 72% of entitled families [web, verify].
- Entitlement gradient as sensitivity only: Anderson & Meyer (1997, QJE) [recall, verify].
- Claim persists while entitled. Unit: monotone in entitlement, bounded. Gate: take-up by expenditure exceeds by caseload.

### D+G, H, I, J (wave 2-3)
- D+G: OBR tables in code (men participation 0.227 to 0.023 by quintile; substitution 0.15) [repo]; range zero to Stephens (2002, JOLE) [verify]; Halla, Schmieder & Weber (2020, AEJ Applied) [verify]. Partners' participation rises; offset under ~10% of household earnings loss in years 1-2.
- H: UC capital limits £6,000/£16,000; spending cut 0.64 per £1 income loss (Bunn et al. 2018, JME) [verify], range 0.4-0.8; statutory redundancy pay as initial capital [verify cap]. No capital accumulation.
- I: reallocate share (0, 0.5, 1) of annual quota from layoffs to non-hiring, never add to it; Brynjolfsson, Chandar & Chen (2026 version) 19% relative decline ages 22-25 [repo]; Klein Teeselink figures from the paper, not the press release; range includes zero (Humlum & Vestergaard 2025); scarring Gregg & Tominey (2005) [verify].
- J: reduced-form wage pressure eta 0.15 (existing) to 0.3-0.4 (Borjas 2003, QJE) [verify].

## Referee risks to pre-empt

Name the method honestly; macro path as input; constant-hazard sensitivity and OBR comparison; split
unemployment exits by destination; scarring as lead sensitivity with years 1-5 and 6-10 shown separately;
source or range s, payout, pi; measured take-up and DWP benchmark; conservation rules in tests (C/J, D/G,
I/age tilt); headline on OBR window; register gates in `docs/dynamics/GATES.md` before the first remote run;
pin e0f6522 and rebase once when round 4 finishes.

## Rules for every session

- Never `uv run`; use `/Users/vahid/uk-ai-study-rescue/env/.venv/bin/python -m pytest tests/dynamics`.
- No heavy jobs on the author's laptop: unit tests on fakes only; no Microcosm simulations locally. Remote
  runs are documented as commands for the author to start.
- No Prettier, no Slack, no new dependencies. Draft PRs into `dynamics/integration`; never merge.
- Judgement calls go to a Fable 5.2 reviewer, not the author. Every PR gets a Fable 5.2 review before it is
  marked ready, and its doc records the sanity checks and the verified literature for every number.
