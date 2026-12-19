# Exposure crosswalk data

Provenance: built in PolicyEngine/microcosm#325 (SOC2020 AI-exposure crosswalk).

- `uk_soc2020_ai_exposure.csv` — unit-group (4-digit SOC2020) exposure indices:
  C-AIOE, complementarity θ (reconstructed from O*NET with a documented level
  offset), Felten AIOE, Eloundou β, DSIT AIOE/LLM scores. The US measures
  (Felten, Eloundou) are chained US SOC2018→US SOC2010→ISCO-08→SOC2020 with
  unweighted many-to-many means. The DfE/DSIT scores are published on UK SOC
  2010 (DfE 2023, PDF p.7: "SOC 2010 was used instead of SOC 2020") and are
  mapped UK SOC2010→SOC2020 with the ONS coding index. ASHE 2025 Table 14
  employment weights cover 340 of 412 unit groups.
- `uk_soc2020_major_group_ai_exposure.csv` — the nine 1-digit major-group
  aggregates used by `exposure.py` (employment-weighted means of the above).

Sanity check: the `c_aioe` column of the major-group file must reproduce the
nine values in `results/appendix/job_loss_by_major_group.csv`
(0.619, 0.604, 0.472, 0.744, −0.333, −0.140, 0.269, −0.539, −0.729).

## Upstream pin (C-AIOE crosswalk)

- Source: PolicyEngine/microcosm pull request 325 (open, not merged as of
  2026-12-19), head commit `579b4a633fd50e6aa5d9947aa84a40a3c119cb3f`
  (2026-12-14). Files under
  `packages/microcosm-build/src/microcosm/build/uk_runtime/`:
  `ai_exposure.py` (method docstring), `ai_exposure_sources.py` (pinned
  source URLs and builders), `ai_exposure_data/*.csv`,
  `occupation_targets_data/ashe_table14_2025_soc4.csv`.
- The two exposure CSVs here and `ashe_table14_2025_soc4.csv` are
  byte-identical to that commit (SHA-256 `2cb46020…` unit group,
  `9c9a1225…` major group, `64ee952b…` ASHE).
- Inputs: Felten, Raj and Seamans (2021) AIOE (github.com/AIOE-Data/AIOE);
  complementarity θ reconstructed from O*NET 27.3 Work Context and Job Zones
  (Pizzinelli et al. 2023, IMF WP/23/216 recipe); Eloundou et al. (2023)
  β; DSIT/DfE (Nov 2023) Annex 1 on UK SOC 2010; BLS US SOC 2010↔2018
  crosswalk (Nov 2017); BLS ISCO-08↔US SOC 2010 crosswalk (2012); ONS SOC
  2020 Volume 2 coding index (ISCO-08 and SOC 2010 links); ASHE 2025
  Table 14 employee jobs on SOC 2020 4-digit codes.

## Processing order (as implemented upstream)

1. θ per US SOC 2018 occupation from O*NET 27.3: 11 work-context elements
   plus job zone, each rescaled to [0, 1], grouped into six components,
   unweighted mean. Validated against the published extremes (min 51-9031,
   max 29-1022); level offset ≈ +0.03–0.04 vs the paper.
2. C-AIOE = AIOE × (1 − (θ − θmin)) composed **on US SOC 2018 codes**, with
   Felten's already-standardised AIOE and θmin from the reconstruction.
   This step happened *before* the crosswalk and its code is not in
   microcosm#325 (the builder carries the packaged `c_aioe` through).
3. Crosswalk US SOC 2018 → US SOC 2010 → ISCO-08 → SOC 2020, unweighted
   mean at each many-to-many step (upstream code chains θ, Felten AIOE and
   Eloundou β separately; that C-AIOE went through the same chain is
   inferred from the docstring, not shown in code). DSIT scores go UK SOC 2010 → SOC 2020 via the
   coding index. Unit groups still missing a measure take 3-digit, then
   2-digit, sibling means (`imputed-from-parent`).
4. Aggregate to the 9 SOC 2020 major groups, weighted by ASHE 2025 Table 14
   jobs; suppressed (blank) ASHE cells get zero weight, so 340 of 412 unit
   groups carry weight.

Consequence: the UK unit-group columns do not satisfy the C-AIOE formula row
by row (the implied θmin ranges from about −1.96 to 1.21), because the
formula was applied before averaging across crosswalk links.

## Verification

`python analysis/verify_exposure_crosswalk.py` (offline; also
`tests/test_exposure_crosswalk.py`) recomputes step 4 from the unit-group
file and the ASHE copy and asserts all six major-group measures, the job
totals and the counts match within 1e-6 (max abs diff 5e-7, CSV rounding).
Steps 1–3 are not re-run: they need network downloads of the raw sources,
and step 2 has no upstream code.

- `uk_soc2020_major_group_genai_expertise.csv` — major-group (1-digit)
  GenAI expertise measures from Hosseini & Lichtinger (2026), "Generative AI,
  Expertise, and Effective Labor Supply" (SSRN 6059674), public data release
  at https://github.com/s-mahdihosseini/GenAI_Expertise
  (Final_Occupation_Dataset.xlsx): `pss` (potential supply shift), `ppg`
  (predicted productivity gain = AI-exposed work-volume share x 0.5),
  `expertise_baseline_months` / `expertise_post_months` (required training
  months without / with a GenAI assistant, `avg_mmwo_without` /
  `avg_mmwo_combined`). Built by `analysis/build_pss_crosswalk.py`:
  O*NET-SOC 2018 -> US SOC 2018 (strip suffix, simple mean) -> US SOC 2010
  (BLS Nov 2017 crosswalk, US public domain) -> ISCO-08 (BLS 2012 crosswalk,
  US public domain) -> SOC2020 unit groups (ONS SOC 2020 Volume 2 coding
  index, Dec 2025 edition, OGL v3.0) with unweighted many-to-many means,
  then aggregated to major groups with ASHE 2025 Table 14 employment weights
  (same convention as the exposure files above). ISCO-08 major group 0
  (armed forces) has no SOC2020 counterpart and is dropped. Spearman rank
  correlation of `pss` with `c_aioe` across the nine major groups: 0.78.

# Baseline benchmarks

- `baseline_benchmarks.csv` — official figures beside which the appendix's
  baseline validation table (`\genBaselineValidationRows`, built by
  `analysis/emit_tex_values.py` from `results/appendix/baseline_validation.json`)
  sets the model's baseline aggregates. Columns: `line` (the JSON key the
  benchmark is compared with), `value`, `unit`, `year`, `source` (publisher,
  table, release date), `url`, `note` (concept, coverage and later vintages).
  Each value was read from the primary source on 19 December 2026. One is
  derived from a published monthly series: RTI employment income for 2025-26 is
  the sum of the twelve monthly aggregate-pay values; the other figures are
  quoted as published.
