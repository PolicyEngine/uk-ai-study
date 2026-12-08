# Item A: exposure indices

Issue #30. Owner files: `uk_ai_study/dynamics/indices.py`, `uk_ai_study/dynamics/data/exposure_extra_*.csv`,
`analysis/dynamics/build_index_crosswalks.py`, `analysis/dynamics/index_comparison.py`,
`tests/dynamics/test_dyn_indices.py`, this file. No frozen file is changed; `uk_ai_study/exposure.py` stays
the default path for Paper A.

## Interface

```python
from uk_ai_study.dynamics.indices import exposure
exposure(groups, measure="c_aioe", normalisation="min_shift")  # per-person array, NaN for unknown codes
```

- `measure`: packaged `c_aioe` (default), `felten_aioe`, `eloundou_beta`, `dsit_aioe`, `dsit_llm`; new
  `ilo_genai_2025`; crosswalk sensitivities `ilo_genai_2025_entry_weighted`, `ilo_genai_2025_task_mean`.
- `normalisation`, always over all nine major groups, never over the subset passed in:
  - `min_shift` (default): x minus the nine-group minimum. This is the shift `shocks._employee_groups` applies
    to the employed (test: identical eq 3.4 quotas from raw and min-shifted input, all indices).
  - `rank`: (rank - 1) / 8, average ranks for ties, unweighted. A robustness normalisation.
  - `raw`: the index as built.
- Unknown codes return NaN, as in `exposure_for_major_group`. The caller imputes, as `index_sensitivity.py`
  does: the employment-weighted mean of the matched employed, computed on the normalised values. `shocks.py`
  then re-shifts by the employed minimum, which leaves min-shift and rank values unchanged because their
  minimum is already 0, provided the zero group has employees (true for all nine groups in Microcosm).

Fable 5.2 ruled on the rank definition (2026-12-08):
- Raw ranks, rank/n and (rank-1)/(n-1) give identical quotas after `shocks.py` re-shifts and rescales.
  (rank-1)/(n-1) is the one already in the form the sampler uses.
- It is not employment-weighted, because the quota already multiplies by employment.

Caveat: rank turns near-ties into full steps. Under ILO, groups 8 and 9 differ by 0.0015 (0.2056 vs 0.2071),
yet rank decides which gets zero quota and which gets 1/8. Groups 2 and 3 differ by 0.0028.

## Sources (each checked on its primary page, 2026-12-08)

The citation counts in the table are Crossref `is-referenced-by-count` on 2026-12-08. A Crossref count is a
lower bound on citations; it is not a Google Scholar count.

| Index | Source | Checked where | Standing |
|---|---|---|---|
| `felten_aioe`, `c_aioe` input | Felten, Raj & Seamans (2021), *Strategic Management Journal* 42(12), 2195-2217, doi 10.1002/smj.3286 | Crossref record; data appendix at github.com/AIOE-Data/AIOE (`AIOE_DataAppendix.xlsx`, Appendix A, 774 US SOC occupations) | 562 |
| `eloundou_beta` | Eloundou, Manning, Mishkin & Rock (2024), *Science* 384(6702), 1306-1308, doi 10.1126/science.adj0998; working paper arXiv:2303.10130 | Crossref record; arXiv v5 HTML, Table 4 | 977 |
| `dsit_aioe`, `dsit_llm` | Department for Education (2023), *The impact of AI on UK jobs and training*, Unit for Future Skills, 28 November 2023; report PDF and Annex 1 xlsx on gov.uk | Report section 1 (pp. 6-8), Tables 2 and 3 (pp. 12-13); Annex 1 sheets | No DOI, so no Crossref count |
| `ilo_genai_2025` (new) | Gmyrek, Berg, Kamiński, Konopczyński, Ładna, Nafradi, Rosłaniec & Troszyński (2025), *Generative AI and jobs: A refined global index of occupational exposure*, ILO Working Paper 140, 20 May 2025, doi 10.54394/HETP0387 | ILO publication page; PDF Table 5 (p. 38), Annex Table A1 (pp. 48-61); authors' data release (see below) | 71 |

### ILO data

- The release is github.com/pgmyrek/2025_GenAI_scores_ISCO08 (CC BY 4.0), pinned at commit `ce5fc25c`. The
  working paper links to it (p. 37, note to Figure 16).
- File: `Final_Scores_ISCO08_Gmyrek_et_al_2025.xlsx`, 3,265 task rows, 427 ISCO-08 occupations. It was added
  on 2025-05-23 and re-uploaded on 2025-07-29.
- The headline is the published occupation mean (`mean_score_2025`, the Table A1 "Mean" column).

## Decisions on candidates

These rulings come from the Fable 5.2 review of 2026-12-08.

### LM-AIOE: not added

The DfE report's methodology "broadly follows the approach described by Felten et al" (footnote: Felten, Raj
& Seamans 2023, "How will Language Modelers like ChatGPT Affect Occupations and Industries?", arXiv:2303.01157,
verified on arXiv). It builds the AIOE "overall for all AI applications, and individually for each
application, e.g. language modelling" (p. 8). It does this on UK SOC 2010 with O*NET 28.0 (pp. 7-8).

The packaged `dsit_llm` column is that language-modelling score, chained to SOC2020. For example, SOC 7113
Telephone salespersons has an Annex 1 LLM score of 1.966 and a packaged score of 1.966.

`dsit_llm` is therefore DfE's UK SOC implementation of the Felten, Raj & Seamans language-modelling AIOE. The
authors' US SOC file is not added, to avoid a duplicate. That is not a claim that the two sets of values are
identical: they use different O*NET vintages and crosswalks. No Spearman check was run. Fable ruled one
unnecessary, because a value below 1 would reflect crosswalk noise.

### Henseke et al.: not added

- The source is Henseke, Davies, Felstead, Gallie, Green & Zhou, arXiv:2507.22748. v4 (6 August 2026) is
  retitled *Nine raters, one index: Carrying LLM disagreement into labour-market estimates*.
- Crossref records the published version as *Technological Forecasting and Social Change* 236, article 124933
  (issue dated March 2027), doi 10.1016/j.techfore.2026.124933, with 0 citations.
- The preprint states that the replication package will be released on publication.
- As of 2026-12-08 no public occupation-level scores were found. Places searched:
  - arXiv abstract and HTML v4 (no ancillary data);
  - the Crossref record (no data relation);
  - a GitHub repository search;
  - the journal article page, which returned HTTP 403.
- The journal data-availability statement is **unverified**.
- The index is built on 1,100 task x SOC2010 sub-major cells, computed per worker, and used at 3-digit SOC2010 in its tables. A SOC2010 to
  SOC2020 chain would be needed if scores appear.
- Follow-up: recheck after publication.

### Anthropic Economic Index: exists, not added

- An occupation-level usage-based measure exists: `labor_market_impacts/job_exposure.csv` in
  huggingface.co/datasets/Anthropic/EconomicIndex, field `observed_exposure`; the downloaded file has 756
  rows at US SOC 2018 6-digit (the report gives no count). The dataset card's text says "Data released under
  CC-BY" (its YAML header says `license: mit`).
- Source: Massenkoff & McCrory, "Labor market impacts of AI: A new measure and early evidence", Anthropic, 5
  March 2026.
- The measure combines Eloundou β task feasibility with Claude usage, weighting automated use fully and
  augmentative use by half.
- The blocker is the crosswalk. Mapping to UK needs the BLS ISCO-08 x US SOC 2010 crosswalk, which is
  published only as `.xls`. The project environment has no reader for it, and no new dependencies are allowed.
  A third-party CSV transcription would be unverified.
- The measure is also on SOC 2018, so it would need a SOC 2018 to SOC 2010 hop first.
- Fable ruled that a hand-written BIFF reader is disproportionate for an optional item. If this is done later,
  validate the reader against a second independent reading of the file.

## Construction (`build_index_crosswalks.py`)

Pipeline: ISCO-08 occupation mean, then SOC2020 unit group, then major group.

- **ISCO to SOC2020.** An unweighted mean over the unique SOC2020 x ISCO-08 pairs of the ONS SOC2020 Volume 2
  coding index, Version 13. The file is dated 03122025; its sha256 is in `exposure_extra_sources.csv`. This is
  the convention used for the packaged indices.
- **SOC2020 to major group.** An ASHE 2025 Table 14 jobs-weighted mean. The ASHE copy is vendored in
  PolicyEngine/populace, pinned at commit `6ec6461d`.
- **Raw files** are downloaded with `--download` into a directory outside the repo and read with a stdlib
  zip/xml reader. The reader refuses any part that contains a DTD. Run with `python -I`.
- **Determinism.** A second build from a fresh download gave byte-identical CSVs and identical hashes. The
  build fails if a download's sha256 differs from the committed one (override with `--accept-new-hashes`),
  and keeps the recorded retrieval date when it matches.

Outputs:
- `exposure_extra_ilo_isco08.csv`: ISCO mean, SD, task-recomputed mean, task count and gradient.
- `exposure_extra_soc_isco_pairs.csv`: the 1,896 SOC2020 x ISCO-08 pairs with coding-index entry counts
  (ONS, OGL), so every unit-group value can be recomputed offline (a test does).
- `exposure_extra_unit_group.csv`: 412 rows with ASHE jobs.
- `exposure_extra_major_group.csv`
- `exposure_extra_sources.csv`: URL, retrieval date, sha256 and licence.

Coverage:
- **ILO occupations.** 427 ISCO occupations are scored. Nine ISCO codes in the coding index have no ILO
  score: armed forces 0110, 0210 and 0310, plus 1439, 3139, 3435, 5249, 7319 and 8189.
- **Unit groups.** 408 of 412 are scored. The four unscored are 1161 Officers in armed forces, 1225 Travel
  agency managers, 1252 Garage managers and 1253 Hairdressing salon managers. All four link only to unscored
  ISCO codes, and none has an ASHE job count. Dropping them therefore removes no weighted employment.
- **ASHE weights.** Unit groups without an ASHE count drop out of the weighted mean, exactly as in the
  packaged files. Unweighted unit groups per major group, 1 to 9: 13, 9, 11, 1, 19, 3, 5, 7, 4 (72 of 412).
  ASHE suppresses those counts, so their employment share cannot be measured from the same source.

## Sanity checks and outcomes

1. **The aggregator reproduces the packaged major groups.** Re-aggregating the packaged unit-group columns
   with the downloaded ASHE file reproduces all five packaged major-group indices to 5e-7 (the rounding of
   the packaged CSV). It also reproduces `employment_jobs_thousands` exactly and the weighted unit-group
   counts (29, 88, 57, 26, 38, 26, 14, 32, 30). The build script asserts this, and a test repeats it on the
   packaged files.
2. **ILO reproduces Table A1.**
   - Spot values asserted in the build: 4132 Data entry clerks 0.70/0.03 (first row), 4131 0.65/0.05, 4311
     0.64/0.07, 2643 0.59/0.11, 9611 0.09/0.02, 9624 0.09/0.03 (last row).
   - A one-off parse of the PDF text matched 222 Table A1 rows. All 222 agree on mean, SD and gradient. The
     remaining rows sit on pages whose extracted text is column-scrambled and were not parsed. This comparison was a one-off and is not reproducible from the
     repo (the PDF text extraction used macOS PDFKit); the spreadsheet-side checks are asserted in the build.
   - There are 13 Gradient 4 occupations, as stated on p. 40.
   - Source discrepancy: 7126 Plumbers and pipe fitters is published at 0.18, but its five task scores average
     0.1515. Every other occupation's published mean is its task mean rounded to 2 decimal places. It is not
     corrected; the `ilo_genai_2025_task_mean` column carries the alternative.
3. **Top and bottom occupations (unit-group level) match each source.**
   - ILO top: 7113 Telephone salespersons 0.62, 4136 HR administrative 0.60, 4215 Personal assistants 0.58,
     4217 Typists 0.58, 4122 Book-keepers and payroll 0.58. This matches "clerical occupations exhibit the
     highest levels of exposure" (p. 40) and the Table A1 head (data entry clerks, typists, accounting clerks).
   - ILO bottom: 9121 Groundworkers, 9222 Street cleaners, 5313 Bricklayers, 5322 Floorers (0.09-0.10). This
     matches the Table A1 tail (bricklayers, cleaners, labourers, 0.09).
   - `dsit_aioe` top: management consultants, chartered accountants, psychologists, purchasing managers.
     Bottom: sports players, roofers, groundworkers and elementary construction, steel erectors. This matches
     DfE Tables 2 and 3.
   - `dsit_llm` top: telephone salespersons, psychologists, FE teaching, market traders, credit controllers.
     Bottom: fork-lift drivers, roofers, steel erectors. This matches DfE Tables 2 and 3.
   - `felten_aioe` top: accountants, psychologists, management consultants, taxation experts. Bottom: sports
     players, plasterers, groundworkers. Felten Appendix A is a US list: genetic counselors, financial
     examiners, actuaries, purchasing agents at the top; dancers, fitness trainers and construction helpers at
     the bottom. The match is qualitative: unit groups pool several US occupations, so names cannot match one
     for one.
   - `eloundou_beta` top: public relations professionals, authors/writers/translators, newspaper editors and
     journalists. This matches the human-rated β list of Eloundou et al. Table 4 (survey researchers, writers
     and authors, interpreters and translators, PR specialists).
4. **Benchmark: under ILO, group 4 ranks first.** Passes, at 0.523 against 0.386 for the next group (group 1).
   ILO order: 4, 1, 3, 2, 7, 6, 5, 9, 8.
5. **Spearman correlations** (`index_comparison.py`; n = 412 unit groups, or 408 for pairs involving ILO, and
   9 major groups).

   | | c_aioe | felten | eloundou | dsit_aioe | dsit_llm | ilo |
   |---|---|---|---|---|---|---|
   | unit-group: ilo | 0.86 | 0.84 | 0.89 | 0.78 | 0.76 | 1 |
   | major-group: ilo | 0.97 | 0.97 | 0.93 | 0.95 | 0.95 | 1 |

   - Among the packaged indices, unit-group rho ranges from 0.84 (eloundou vs dsit_llm) to 0.99 (c_aioe vs
     felten). Major-group rho ranges from 0.88 to 1.00.
   - ILO correlates most with Eloundou β, the other GenAI-specific task index, at unit-group level.
6. **Rank stability of the ILO crosswalk variants** (major-group order, most to least exposed).

   | Variant | Order | Zero-quota group (min-shift) |
   |---|---|---|
   | headline: published mean, unique pairs | 4, 1, 3, 2, 7, 6, 5, 9, 8 | 8 |
   | task mean, unique pairs | 4, 1, 3, 2, 7, 6, 5, 9, 8 | 8 |
   | published mean, coding-index entry-weighted | 4, 7, 1, 3, 2, 8, 6, 5, 9 | 9 |

   - The task-mean variant changes no group value by more than 0.0011.
   - Entry weighting moves group 7 (sales and customer service) from 0.354 to 0.412, and from fifth to
     second. Two unit groups drive the move:
     - 7111 Sales and retail assistants (895,000 jobs): unique-pair mean 0.292, entry-weighted 0.365. 127 of
       146 entries link to 5223 Shop sales assistants (0.38). The unique-pair mean also averages in 5211
       stall salespersons, 5246 food counter attendants (0.24), 9520 street vendors (0.20) and 9629.
     - 7219 Customer service n.e.c. (299,000 jobs): 0.460 vs 0.552. 60 of 72 entries link to 4225 Inquiry
       clerks (0.57).
   - Fable ruled to keep unique pairs as the headline. This matches the packaged indices, so index
     differences are not mixed with crosswalk differences. Entry counts measure job-title synonyms, not jobs.
   - The entry-weighted variant is a labelled sensitivity, and it is not harmless for groups 7, 8 and 9.
7. **Illustrative eq 3.4 quota shares** (ASHE jobs x min-shift exposure, `quota_shares.csv`; the model uses
   Microcosm employee weights instead). The ILO index moves the displacement quota towards administrative
   work and away from skilled trades:
   - Group 4: 15.3% under C-AIOE, 24.0% under ILO.
   - Group 2: 37.3% under C-AIOE, 33.6% under ILO.
   - Group 6: 5.1% under C-AIOE, 2.0% under ILO.
   - Group 1 is similar under both: 15.1% and 14.8%.

   This is the expected direction for a GenAI task index against an AI-abilities index.

## Gate (Gini rises; decile-10 transition share above decile 1, under each index)

**Not run; open for ILO.** It needs Microcosm, which does not run on this laptop.

Paper A already reports the gate passing for the five packaged indices (Table `tab:indexsens`). For ILO it is
to be run remotely by a dynamics-owned script (item B / wave 2) that calls `indices.exposure` and writes to
`dynamics_results/`. Do not edit or rerun `analysis/index_sensitivity.py`: it writes to the policed
`results/robustness/`.

## Unverified or open

- The Henseke journal data-availability statement could not be read (HTTP 403).
- Felten 2021 and Eloundou 2024: top and bottom lists were checked against the authors' data appendix and the
  arXiv Table 4, not against the journal PDFs.
- About 205 Table A1 rows were not machine-compared with the PDF, because of scrambled text extraction. The
  release spreadsheet is the authors' own file and agrees on every row that was compared.
- For the author: Paper A's methodology section (`paper/sections/methodology.tex`) says the AIOE scores come from "the UK SOC2020 mapping
  published with" DfE (2023). The DfE report and Annex 1 publish SOC 2010 scores (report p. 7; the SOC column
  in Annex 1). The SOC2020 columns are a chain built in PolicyEngine/populace#325. The wording may need a
  check; `paper/**` is frozen and was not edited.

## Reproduce

```
# raw dir: any fresh empty directory outside the repo; fails if upstream hashes changed
/Users/vahid/uk-ai-study-rescue/env/.venv/bin/python -I analysis/dynamics/build_index_crosswalks.py --raw <raw-dir> --download
/Users/vahid/uk-ai-study-rescue/env/.venv/bin/python analysis/dynamics/index_comparison.py   # writes dynamics_results/indices/
/Users/vahid/uk-ai-study-rescue/env/.venv/bin/python -m pytest tests/dynamics
```

## Multi-draw runs by index

`analysis/dynamics/index_runs.py` reruns the central preset for all six indices (C-AIOE, Felten, Eloundou, DfE AIOE, DfE LLM, ILO 2025) over seeds 0-19 and writes to `dynamics_results/index_runs/`. It closes the open Gini / decile-10 gate for ILO and replaces the single-draw cost comparison, whose gaps (about £2-4bn) are within one draw's standard deviation (about £1.9bn).

- Same seeds for every index, but little variance reduction: different inclusion probabilities select mostly different people under the same seed (Fable 5.2 review; offline overlap 14-15% against about 10% for independent draws). Per-seed differences are independent across seeds, so their SE is valid, expected near £0.6bn for cost. `summary.json` reports the realised cost correlation with C-AIOE and t-statistics without multiplicity adjustment.
- After the C-AIOE seed-0 cell the run stops if the cost differs from the frozen `results/robustness/index_sensitivity_full.json` value.
- Cells are stamped with the certified data build and written atomically; a run without `--resume` refuses to overwrite existing cells.
- Remote only: 120 simulations plus one baseline. `python analysis/dynamics/index_runs.py`; smoke `--seeds 2 --measures c_aioe ilo_genai_2025`.

### Results (run 2026-12-08, 20 draws per index, data build `microcosm-uk-2024-25-national-20261107T020434Z-eeb6093e`, tax year 2027-28)

Means ± Monte Carlo SE over seeds 0-19. Differences against C-AIOE are per seed; t has no multiplicity adjustment. The C-AIOE seed-0 cell reproduces the frozen £7.329972bn.

| Index | Cost £bn | Poverty BHC pp | Gini pp | Decile 1 / 10 displaced % | Central cost per displaced £k | Cost diff vs C-AIOE (t) |
|---|---|---|---|---|---|---|
| C-AIOE | 7.18 ± 0.46 | 2.38 ± 0.04 | 1.73 ± 0.02 | 0.75 / 5.63 | 3.55 | — |
| Felten AIOE | 7.91 ± 0.50 | 2.50 ± 0.05 | 1.79 ± 0.03 | 0.74 / 5.76 | 3.86 | +0.73 (0.9) |
| Eloundou β | 6.23 ± 0.55 | 2.41 ± 0.05 | 1.79 ± 0.02 | 0.80 / 5.44 | 3.04 | −0.95 (−1.2) |
| DfE AIOE | 8.54 ± 0.47 | 2.42 ± 0.06 | 1.73 ± 0.03 | 0.78 / 5.78 | 4.18 | +1.36 (2.1) |
| DfE LLM | 6.29 ± 0.44 | 2.44 ± 0.05 | 1.79 ± 0.03 | 0.76 / 5.48 | 3.11 | −0.89 (−1.1) |
| ILO 2025 | 5.48 ± 0.35 | 2.46 ± 0.05 | 1.82 ± 0.02 | 0.79 / 5.38 | 2.69 | −1.70 (−2.9) |

- Gini rises and decile 10 is displaced more than decile 1 in every draw under every index (gate closed for ILO).
- Poverty and Gini barely move across indices (within about 0.1 points); the cost is what moves.
- Only ILO's lower cost is clearly distinguishable from C-AIOE (t −2.9, about the Bonferroni threshold for five comparisons); DfE AIOE's higher cost is marginal (t 2.1); the rest are within noise. ILO's lower cost per displaced worker follows from moving displacement into administrative work, which pays less than professional work, so less tax is lost per job.
- The realised cost correlation with C-AIOE under the same seed is −0.55 to 0, so pairing gave no variance reduction, as expected.
- The seed-0 single-draw table in Paper A (`results/robustness/index_sensitivity_full.json`) is misleading on cost: Eloundou's £3.2bn there is £6.2bn over 20 draws, and Felten's £9.3bn is £7.9bn. Paper A's index-sensitivity statement should move to multi-draw means.
