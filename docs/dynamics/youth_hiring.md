# Item I: youth hiring margin (design)

Status: designed 11 December 2026 (issue #37); reviewed by Fable 5.2 and scored from the saved arrays on 12 December
2026, with no new simulation (section 8). Code: `uk_ai_study/dynamics/youth.py` (helpers),
`analysis/dynamics/youth_ex_ante.py` (person-array arithmetic), `analysis/dynamics/youth_score.py` (scoring).
Tests: `tests/dynamics/test_dyn_youth.py` (fakes). `run_path.summarise_year` takes an engine builder (section 5).

Provenance tags follow PLAN.md: [repo] read in this repository or in the installed model; [web] read on the source
page on 11 December 2026; [recall] from memory, **unverified**; [choice] a choice for the author.

## Summary

- The quota stays at 0.7% of baseline employees a year. A share of it stops being layoffs of workers of every age and
  becomes jobs that 16-24s would have filled and are not hired into.
- In the microdata a job not filled is a baseline private employee aged 16-24 who loses the job. This person stands in
  for the entrant. What differs from a layoff is the state: no contributory JSA, because a job never held builds no
  National Insurance record.
- Proposed central share 0.25, shown with 0, 0.5 and 1. No paper estimates this share. At 0.25 employment of 16-24s
  in the more exposed 57% of their jobs falls 11% in three years, close to the fall in levels that Brynjolfsson,
  Chandar and Chen report for the United States (11% over 43 months; about 9% pro-rated to 36 months, our calculation). At 0.5 the model matches
  their larger relative gap instead.
- **New simulations for 2027-28 to 2029-30 at ρ 0.15:**
  - κ 1 (AI is free): **0**, by interpolating between the two saved array sets. The interpolation is new code
    and is not tested.
  - κ 0.3 (AI costs 70%): **426**, one new array set, about 3.8 hours.
  - **0 at both ends** if the author accepts another reading: survivors are paid the same pounds as in the main
    case, which means ρ is no longer 0.15 but 0.173 at the central share (0.203 at 0.5, 0.311 at 1). This is the
    proposed first step, because it costs nothing and its error can be bounded (about £0.06bn and £0.19bn in
    2029-30).
  - In both cases `summarise_year` needed three small changes, now made (section 5). Results: section 8.
- Expected direction, written before scoring: the job-loss cost falls (lower pay, no JSA, lower Universal Credit for
  under-25s), the corporation tax gain falls in step with the pay displaced, and the poverty rise is smaller because
  most young employees live with other earners.

## 1. Mechanism

### Who is affected

Every outcome in the engine is a difference from a baseline in which the person works. Two readings of "non-hiring"
were considered.

| Reading | What it does | Verdict |
|---|---|---|
| Baseline non-employed 16-24s stay out of work | They are already out of work in the baseline, so the change is zero for every household. Scoring a loss would need a new baseline with entrants and imputed wages. That breaks "nobody ages and nobody enters" (PLAN.md) and the new rows could not be compared with the 2027-2029 results | Rejected |
| Baseline private employees aged 16-24 stand in for the entrants not hired | The stock of young employment is lower than in the baseline by the number of jobs not filled. Pay, household and benefit position come from people who hold such jobs now | **Proposed** |

The person table has no job tenure, so recent entrants cannot be picked out among young employees
(`runner.build_person_table`) [repo]. Age is the only handle.

### The two channels

Each year's cohort is split in two (`youth.reallocate`). With share s, cohort probability p_i, head count
q = Σ w p and q_young the same sum over eligible 16-24s:

- layoff channel: (1 − s) p_i for every eligible employee;
- non-hire channel: s p_i q / q_young for eligible 16-24s, zero for everyone else.

The two sum to q in every year, so the quota never grows (test). Each young person's risk is their own layoff risk
times one multiple, 1 + s (q / q_young − 1). On the saved arrays q / q_young is 11.0, so the multiple is 3.5 at
s = 0.25, 6.0 at 0.5 and 11.0 at 1.

**Pooling.** The sums can run over the whole economy (proposed) or within each occupation group. Within groups the
occupation mix of the quota is untouched, but small cells break: young managers are a small cell (its count is not
published), so s = 0.5 removes 73% of young managers by 2029 and s = 1 hits the cap in 2028-29. With one pool the
exposure gradient among the young is kept and no cell breaks; the cost is that the quota shifts towards occupations
where the young work.

**Cap.** A young person's non-hire probabilities may add up to at most 1 minus the layoff probability the path gives
them over ten years. If that binds, the rest stays as layoffs and the realised share is reported. With one pool it
never binds at s ≤ 0.5. At s = 1 it binds in 2032-33, and the rule then stops the whole pool, which is too crude:
a finer rule is needed before any year after 2031-32 is scored at s = 1.

**Rule.** Only with `--rule exposure`. The `junior` and `top_loaded` rules already tilt towards under-25s by
Klein Teeselink's 5.8/4.5; adding this channel to them would count the age gradient twice (PLAN.md, conservation
rule I / age tilt). `youth.ALLOWED_RULES` records this.

### What differs between a layoff and a job not filled

| | Layoff (as now) | Job not filled | In the saved arrays? |
|---|---|---|---|
| Contributory JSA | 26 weeks for those aged 18 to 65 with baseline pay of 50 × the lower earnings limit; £75.65 a week under 25, £95.55 from 25 [repo] | None | Yes: states with no JSA months read the `out`, `re` and `tax` runs (`youth.NoJSA`) |
| Spell | Main-case hazards, 24.4% re-employed at once, 25.3% of exits to inactivity | The same (proposed), read as time to a first job. 16-24 hazards shown beside | Yes, either way |
| Pay once in work | 0.9 of baseline pay | 0.9, read as a lower entry wage after a late start | Yes; another factor needs new runs |
| Universal Credit take-up | q′ 0.75 | The same | Yes |
| Firm's saving | Pay, employer NI and pension of the job | The same: the firm does not pay a job it does not fill | Yes |
| Redundancy pay, notice | Not modelled | Not relevant | n/a |

`youth.TwoChannelEngine` is the engine with the two channels. Masks, coverage and the firm account read the total;
only the mix of year states of each person changes. With s = 0 it returns the engine's weights exactly (test).

## 2. What the reallocation does, before any scoring

From the saved person arrays (`engine.npz`), no household outcome read. `python analysis/dynamics/youth_ex_ante.py`
reproduces the two tables of shares; it takes two minutes and runs no simulation. The household shares, the age split and
the coverage with extra masks came from one-off reads of the same file and are not committed.

These counts come from the licensed microdata as weighted by Microcosm. They are rounded to the nearest 10,000, and cells below 100,000 are not published (author's decision, 12 December 2026). They were **not** checked against ONS: no ONS level for 16-24 employment was found. The count of employees aged 16-17 in these data looks low against ONS (unverified) and should be checked; it is not published.

Eligible (private) employees: 23.33m. Aged 16-24: 2.82m, 12.1%, mean pay £24,400 against £44,900 for all.
By age: 22-24 1.52m (£27,800); the rest are under 22. Under the exposure rule the young are
9.1% of the displaced, about 20,000 of 200,000 a year, because they work in less exposed occupations.

One pool for the economy, cumulative to 2029-30 (three cohorts, about 610,000 people):

| Share s | Young among the displaced | Fall in 16-24 private employment | In the three most exposed groups | Mean pay of the displaced | Pay displaced, £bn | Lost pay in the year, £bn | Uplift rate needed at ρ 0.15, relative to the runs | ρ that holds survivor pay | Coverage gap (G2 limit 1%) |
|---|---|---|---|---|---|---|---|---|---|
| 0 (main case) | 9.1% | 2.0% | 3.8% | £52,700 | 38.6 | 9.5 | 1.00 | 0.150 | 0.25% |
| **0.25** | 31.8% | 6.9% | 13.1% | £46,300 | 33.7 | 8.4 | 0.87 | 0.173 | 0.49% |
| 0.5 | 54.6% | 11.8% | 22.5% | £40,000 | 28.8 | 7.2 | 0.74 | 0.203 | 0.78% |
| 1 | 100% | 21.6% | 41.2% | £27,300 | 18.9 | 4.9 | 0.48 | 0.311, outside the 0.05-0.30 range of `closure.C_RANGES` | **1.47%** |

"Three most exposed groups": the groups with a yearly probability of 1.20% to 1.32%, about 620,000 young employees.
The largest fall for any young person is 13.9%, 23.7% and 43.5% at s = 0.25, 0.5 and 1. Within occupation groups
instead: 18.9%, 34.1% and 58.0% in the same three groups, and up to 38%, 73% and 89% for a single group.

At s = 0.5 the displaced by 2029 are 22.0% aged under 22, 32.6% aged 22-24, 30.4% aged 25-49 and 15.1% aged 50 or
over. In the main case the last two are 60.8% and 30.1%.

Household position of young private employees: 87% live with someone aged 25 or over, 77% with another private
employee, 4% alone. Weighted by the non-hire channel: 84%, 5% alone, mean pay £27,300, 12% paid less than £12,570.
Weighted by layoffs in the main case: mean pay £52,700, 61% with another private employee, 11% alone.

Other figures that do not need scoring:

- The unemployed stock is unchanged at 77,000 in 2029-30 when both channels use the same spells. With 16-24 hazards
  for the non-hire channel (0.301, 0.116, 0.100 a month against 0.206, 0.192, 0.068 [repo, item C]) it is 68,000 at
  s = 0.5.
- Corporation tax in 2029-30, survivor pay held: £2.09bn, £1.78bn, £1.46bn and £0.83bn at s = 0, 0.25, 0.5 and 1
  when AI costs 70% of the wages saved; £6.98bn, £5.92bn, £4.87bn and £2.77bn when AI is free.
- Dividend factors stay between 1.001 and 1.025, inside the run factors 0.95 and 1.20 (G6).
- Every run the two-channel engine reads is on disk: 71 at each factor, 61 at s = 1 where no state carries JSA.

## 3. Parameters and sources

### The share s

**No paper estimates s.** It is a choice, [choice], tied to the evidence by one identity: a young person's risk is
their layoff risk times 1 + 10.0 s. For the comparison below, "the more exposed young" are the 57% of young private
employees with the highest yearly probability (mean 1.03%; the rest 0.16%), because the two most exposed quintiles
of Brynjolfsson, Chandar and Chen held 57% of employment of 22-25s in November 2022.

| Share s | Fall by 2029-30, more exposed young | Fall, other young | Gap |
|---|---|---|---|
| 0 | 3.1% | 0.5% | 2.6 points |
| 0.2 | 9.3% | 1.4% | 7.8 |
| **0.25** | 10.8% | 1.7% | 9.1 |
| 0.5 | 18.5% | 2.9% | 15.7 |
| 1 | 34.0% | 5.3% | 28.7 |

Their fall in levels, 11% in 43 months, is about 9% in 36 months: s ≈ 0.2. Their relative gap, 19% in 43 months, is
about 16% in 36: s ≈ 0.5. The two differ because in their data the less exposed young grew by 10%, and in this
model nobody is hired anywhere.

| Source | What it reports | Status | Share it points to |
|---|---|---|---|
| Brynjolfsson, Chandar & Chen, "Canaries in the Coal Mine? Six Facts about the Recent Employment Effects of Artificial Intelligence", Stanford Digital Economy Lab, version of August 2026 (ADP payroll data to June 2026) | Ages 22-25 in AI-exposed occupations stand 19% below where they would be had they kept pace with less exposed workers of the same age; the shortfall was 15% at the July 2025 data; experienced workers show no such gap (abstract and introduction). In levels, the two most exposed quintiles fell about 11% between November 2022 and June 2026 and the three least exposed grew about 10%; the two most exposed quintiles held about 57% of employment at these ages, and total employment of 22-25s was roughly flat (introduction and main text). The adjustment works "primarily through reduced hiring of young workers rather than increased separations" (abstract). The authors call the facts descriptive, not causal; they weaken when education is controlled for, show some trends that predate generative AI, and are stronger in the ADP sample than in national surveys (abstract) | [web] the working paper's PDF and the lab's news page of 12 August 2026. Text was extracted without page breaks, so page and figure numbers are **not** recorded. The 13% of the August 2025 version and the 16% of the November 2025 version are [recall]/[repo README], unverified here | Levels: about 0.2. Relative gap: about 0.5. On composition alone (older workers unaffected): 1 |
| Hosseini & Lichtinger, "Generative AI as Seniority-Biased Technological Change: Evidence from U.S. Résumé and Job Posting Data", SSRN 5425555, first version 31 August 2025, this version 6 May 2026 | Résumé data on 65 million US workers at more than 280,000 firms, 2015-2025. After adoption junior employment falls sharply at adopting firms against non-adopters while senior employment is largely unchanged; the fall is driven mainly by slower hiring, not separations (abstract). From 2023Q1 junior employment at adopters falls by about 9% against controls after six quarters (introduction and the difference-in-differences section) | [web] the May 2026 PDF from the first author's site; page numbers not recorded. The 7.7% often quoted is from an earlier version and is **unverified**. Author order is Hosseini, Lichtinger; the task brief's "Lichtinger & Hosseini (2025)" is the same paper | Towards 1 on composition. It is a gap between firms, so it gives no level for the economy |
| Klein Teeselink, King's College London, SSRN 5516798 | UK firms highly exposed to AI cut employment by 4.5% on average, almost all of it in junior positions, which fell by 5.8%; job postings for highly exposed roles fell 23.4%. Job postings and LinkedIn profiles, 2021 to 2025 | [web] King's press release of 7 October 2025 only. PLAN.md asks for the paper's own tables: **not done** | The ratio 5.8/4.5 = 1.29 is the `junior` rule already. As a multiple of young risk it is s ≈ 0.03 |
| Humlum & Vestergaard, NBER working paper 33777 | Danish administrative data: precise zeros on earnings and recorded hours. The May 2025 version ("Large Language Models, Small Labor Market Effects") rules out effects above 1%; the NBER version revised March 2026 ("Still Waters, Rapid Currents") says 2%, two years after ChatGPT | [web] NBER page and search summary of the May 2025 abstract | 0: no age gradient to add. It also questions the 0.7% a year, which is this study's scenario and not this item's choice |
| Hampole, Papanikolaou, Schmidt & Seegmiller, "Artificial Intelligence and the Labor Market" (2025) | Offsetting task-displacement and productivity effects on labour demand | [recall], **unverified**; not about age; no parameter taken | none |
| Adzuna UK job market report, mid-2025 | Entry-level vacancies down 31.9% since November 2022; 25% of postings, from 28.9% | [web] trade-press reports of the release, not Adzuna's page. Posting counts, not hiring, and not shown to be caused by AI | none; context |
| Indeed Hiring Lab, UK graduate postings down about a third on the year (2025) | | **Unverified**: no source page found | none |
| ONS, "Young people not in education, employment or training (NEET), UK: August 2026" (27 August 2026) | April to June 2026: 981,000 aged 16-24, 13.0%; 393,000 unemployed and 588,000 inactive | [web] bulletin main points | none; scale. Against it, s = 0.25 displaces about 60,000 to 70,000 16-24s a year: about 50,000 not hired and 10,000 to 20,000 laid off |
| IFS, "Why has the NEET rate risen? Understanding trends and drivers using administrative data" (19 May 2026) | The recent fall in youth employment approaches those of 2008 and COVID, and NEET rates rose similarly for graduates and non-graduates, which does not single out graduate entry jobs | [web] **search summary only**: the IFS page refused the fetch, so no figure is taken | none; a caution against reading the UK slowdown as an AI effect |
| Resolution Foundation | | One search today found no report on AI and youth hiring; nothing taken | none |

Proposed: **central 0.25, range 0 to 0.5, and 1 as a labelled stress row.** PLAN.md lists 0, 0.5 and 1; all four
values cost nothing to score. Reasons:

- 0.25 is close to the US fall in levels (table above) and gives 13.1% in the three most exposed groups. 0.5 matches
  the US relative gap. 1 gives 34% for the more exposed young, about twice anything reported.
- The share was chosen to match these figures. It is a scenario choice, not an estimate: no paper estimates s.
- Zero is a live possibility (Humlum and Vestergaard; Klein Teeselink's ratio is close to it).
- Known mismatches: the US evidence is for ages 22-25 and this channel covers 16-24; it is relative to less exposed
  young workers, whose employment grew, while nobody is hired elsewhere in this model except through re-employment;
  the UK entry-level slowdown overlaps with the April 2025 rise in employer National Insurance and in youth minimum
  wage rates [recall, unverified], so UK vacancy counts are not used.

### Other parameters

| Parameter | Value | Source | Status |
|---|---|---|---|
| Ages | 16 to 24 | Issue #37; UNEM01 band 16-24; the under-25 rates of Universal Credit and JSA | [choice] |
| Contributory JSA for a job not filled | None | Jobseekers Act 1995 s.2: Class 1 contributions actually paid in one of the last two complete years on earnings of at least 26 × the lower earnings limit (s.2(1)(a), (2)), and paid or credited on 50 × that limit in both (s.2(1)(b), (3)) | [web] legislation.gov.uk. A first job never held meets neither |
| JSA in the saved runs | Aged 18 to 65, baseline pay at least 50 × the limit; 26 weeks at £75.65 (18-24) or £95.55 (25+) | `analysis/displaced_takeup_runs.py`, model parameters `gov.dwp.JSA.contrib` | [repo]. The model holds both rates flat from 2026 to 2029 |
| Universal Credit standard allowance, single, a month | Under 25: £353.17, £368.37, £378.62 in 2027, 2028, 2029. 25 or over: £443.21, £462.28, £475.15. Under-25s get 20% less | Installed policyengine-uk, `gov.dwp.universal_credit.standard_allowance`; its 2026 values, £338.58 and £424.90, match published 2026-27 rates | [repo]; later years are the model's projection |
| Pay on entry after a late start | 0.9 of baseline, built into the runs | Gregg & Tominey (2005), Labour Economics 12(4), 487-509: youth unemployment leaves a wage scar of 13-21% at age 42, 9-11% for those who avoid further unemployment | [web] published abstract. It supports a penalty of at least 10%; it is for men born in 1958 and for long spells, so the match is loose |
| Spell for a job not filled | Main-case spells; 16-24 hazards beside | Item C, UNEM01 2025 | [repo] |

## 4. What the benefit system does differently

Statute, with what the model computes marked.

- **No contributory JSA.** A laid-off worker with a contribution record gets up to 26 weeks whatever the household's
  income. JSA is taxable and is deducted in full from Universal Credit. A young person never hired gets none. For a
  household that does not claim Universal Credit this is a pure loss of up to £1,967 (26 × £75.65); for one that
  claims, Universal Credit fills most of it. In the engine this is the state with no JSA months. [model: yes]
- **Lower standard allowance under 25**, 20% below the rate from 25. [model: yes]
- **Minimum age and students.** Universal Credit starts at 18 with listed exceptions, and most full-time students
  cannot claim. [model: `meets_uc_minimum_age_condition`, `meets_uc_education_condition`, with proxies the model
  documents.] A student who loses a part-time job loses the pay and gets nothing.
- **Living with parents.** A young adult at home is a separate benefit unit. Their claim is not means-tested on the
  parents' income and carries no housing element, so the award is the standard allowance less any income, about
  £4,240 for a whole year in 2027-28. The parents' Universal Credit does **not** change: the housing cost
  contribution for a non-dependant is a flat amount (£96.55 a month in 2026-27) that does not depend on the
  non-dependant's earnings, and none is taken for a non-dependant under 21. The model does the same (flat amount,
  age threshold 21, exemptions with no earnings term). Only Housing Benefit has a deduction that depends on work.
  [Fable 5.2 review, 12 December 2026: GOV.UK and the model's parameters.]
- **16-19s who would stay in education.** Their parents would keep child benefit and the Universal Credit child
  element. The stand-in is scored as an adult who loses a job, so for this small group the cost is slightly
  understated and the poverty rise slightly overstated.
- **Renting alone under 35**: housing support at the shared accommodation rate. [model: `is_lha_shared_accommodation_rate_specified_renter` exists; not read.]
- **Take-up.** The engine applies the same q′ 0.75 to both channels. Whether young people at home claim less is not
  known here; it is not varied.

Why cost and poverty may move, and which way. These are expectations, to be recorded before scoring:

1. **Tax lost per person is much lower.** At the mean pay of the two channels, £27,300 and £52,700, income tax and
   both sides of National Insurance come to roughly £7,500 and £18,700 a year. This is hand arithmetic at 2026-27
   thresholds [recall], at the means only; the model's figure will differ.
2. **Benefits per person are lower**: no JSA, a lower allowance, often no housing or child elements.
3. **The firm saves less**, so corporation tax and dividends fall. With survivor pay held, corporation tax in 2029-30
   falls 14.8% at s = 0.25 (£2.09bn to £1.78bn) and 30% at s = 0.5. This is exact and known now (section 2). When AI is free this line is the
   largest in the account: corporation tax alone falls by £1.05bn in 2029-30 (that year's prices) at s = 0.25, before
   the lower job-loss cost is set against it. When AI costs 70% of the wages saved the fall is £0.32bn.
4. **Poverty.** 84% of the non-hire channel live with someone aged 25 or over, so fewer households should cross the
   line than when a main earner is laid off. The 5% who live alone on low pay go the other way. Expected: a smaller
   rise in both measures, and a smaller rise in child poverty. Poverty levels are not validated (LONG_RUN.md).

Not captured: a young person who would have left home and does not; parents supporting an adult child; lower pension
saving; any scar beyond the 10%.

## 5. Scoring, array reuse and simulation count

### Which saved arrays can be reused

The arrays are keyed by (mask over within-household ranks, take-up mode, run type) at two dividend factors. Four
things are built into them.

| Built in | Effect of item I | Reusable? |
|---|---|---|
| **Rank** of each eligible person in the household (`engine.npz`) | The masks name people by rank. The single masks cover every eligible person ranked 1 to 4, whoever they are, so a young member's displacement is on disk already | Yes, **if the saved rank is used and never recomputed** from the new probabilities. `TwoChannelEngine` takes the rank as an input |
| **Pair mask** for ranks 1 and 2 only | With more weight on the young, more doubly-displaced households fall outside it; `collapse` then keeps the higher-ranked member | Yes while G2 holds: gap 0.49% (s = 0.25) and 0.78% (0.5) in 2029-30. At s = 1 it is 1.05% in 2028-29 and 1.47% in 2029-30: **fails** |
| **Survivor uplift rate**, ρκ × pay displaced / uplift base | Young workers are paid less, so the pay displaced falls and a fixed ρ would pay survivors 13% to 52% less than the runs did. `summarise_year` refuses arrays whose rate differs | Yes, if survivor pay is held at the main case's pounds and the implied ρ is reported (0.173 at s = 0.25). Otherwise see below |
| **Pay factor 0.9** and **JSA awards** | No JSA is read from existing runs. The `tax` runs carry JSA in taxable income for up to six months, as they already do for jobs found after the first year (engine.md): at most 26 × £75.65 × 20% = £393 of tax per person a year, and nothing for those under the personal allowance | Yes |

Nothing else depends on who is displaced: the baseline, the dividend factors and the run types are the same.

### Simulations needed for 2027-28 to 2029-30, both ends (κ 0.3 and κ 1, ρ 0.15)

One year of one array set is 142 state runs (71 at each of two dividend factors) plus a baseline, about 32 seconds each.

| Design | New simulations | Time |
|---|---|---|
| **Proposed first step.** Survivor pay held at the main case's pounds, so ρ floats (0.173 at s = 0.25); every share, both pooling rules, both spell variants, both ends | **0** | minutes of scoring |
| ρ 0.15 exactly, κ 1 end: interpolate between the two existing sets | **0** (new, untested interpolation code) | minutes of scoring |
| ρ 0.15 exactly, κ 0.3 end ("Optional A"): one new set at ρκ = 0.02, which brackets every share up to 1 (needed: 0.039, 0.033, 0.022 at s = 0.25, 0.5, 1) | 142 × 3 = **426** (the three baselines can be copied) | 3.8 hours |
| Optional B. Bring the s = 1 row under the G2 limit: add the pair masks for ranks 1 and 3 and ranks 2 and 3 (gap 0.64% in 2029-30) to both sets, all three years so the series has no break | 2 × 7 × 2 × 2 = 56 a year a set; **336** | 3.0 hours |
| Optional C. Another pay factor on entry (for example no penalty, or 0.8): new `re`, `tax3`, `tax6`, `tax9` runs for five masks and two modes | 80 a year a set; **480** per factor | 4.3 hours |
| Not proposed. Arrays at the exact uplift rate of each share | 142 × 3 × 2 = 852 **per share value** | 7.6 hours each |

Why the κ 1 end needs no runs for exact ρ: the rates it needs (0.0040, 0.0034, 0.0022 in 2029-30) lie between
the rates of the two sets (0.0014 and 0.0046), in every year. At the κ 0.3 end they lie below the lower set, and
extrapolating is ruled out in the spirit of G6. The interpolation between sets assumes outcomes are linear in
survivor pay over that range. It is new code and is not tested; Optional A would give a third set and so a direct
test of it.

Size of the "survivor pay held" convention at s = 0.25 in 2029-30, estimated from the main table (the government
keeps about 47% of gross survivor pay, and loses corporation tax on it): survivors are paid £0.22bn more than ρ 0.15
would give when AI costs 70%, and £0.74bn more when AI is free. The net cost is understated by about £0.06bn and
£0.19bn. At s = 0.5 double these.

### How it would be scored

1. Load `engine.npz`; build `youth.reallocate(cohorts, ..., share, pool)`; build `TwoChannelEngine` with the saved rank,
   the main-case dynamics and `NoJSA(dynamics)`.
2. Solve ρ with `youth.rho_holding_survivor_pay` so the account's uplift rate equals the runs'. Compute the account
   at that ρ: the dividend factor and the corporation tax then reflect the lower saving.
3. Score exactly as `summarise_year` does (interpolation at the dividend factor, bootstrap standard errors and
   cost split from `year_diagnostics.py`, 2027-28 prices). `summarise_year` needed three changes, now made
   (12 December 2026); the main rows reproduce exactly after them:
   - it builds its own `CohortEngine` from the saved cohorts, so it must accept an engine;
   - before it compares uplift rates it compares array-family names, `uplift_family(closure, kappa, rho)`. A floated
     ρ of 0.173 gives `uc-rk0.0518`, not the arrays' `uc-rk0.045`, and it raises. With an engine builder and closure
     (c), any `uc-` family is accepted and the rate the runs paid is checked instead, to 1e-12;
   - it reported the coverage saved with the main case, so G2 would pass at any share. It now reports the scoring
     engine's coverage.
4. Score a second row with the non-hire channel left on JSA. The difference between the two rows is the effect of
   the state; the difference between that row and the main case is the effect of age and pay alone.

### Checks registered before scoring

To be copied into GATES.md by item B's owner before the first row is scored.

| Check | Rule | Known now? |
|---|---|---|
| I1 conservation | Head count displaced equals the path's quota in every year to 1e-9; nobody above probability 1; cumulative probabilities monotone | Passes on the saved arrays (`youth.check`) and in tests |
| I2 identity | s = 0 through the two-channel engine reproduces every main row of `dynamics_results/run_path/long_run/results.json` to 1e-9 | Unit-tested on fakes; on real arrays at scoring |
| I3 arrays | The account's uplift rate equals the runs' (existing error in `summarise_year`); dividend factor inside the run factors (G6); coverage gap under 1% (G2); household weights sum to one (U1); every run read is on disk | Passes for s ≤ 0.5. **s = 1 fails G2 in 2028-29 and 2029-30** |
| I4 never adds | Contributory JSA paid falls by exactly the non-hire share of first-year JSA months; the two steps in point 4 above sum to the total | Unit-tested |
| I5 calibration (not a test) | At the central share the fall in employment of the more exposed 57% of 16-24s by 2029-30 is recorded beside the US figures | 10.8% against about 9% in levels and 16% as a relative gap, both rescaled to 36 months. True by construction: the share was chosen for it |
| I6 direction (recorded, not pass or fail) | Job-loss line lower than the main case; corporation tax line lower by the fall in pay displaced; poverty rise not larger | At scoring. A result against these is recorded and diagnosed; no setting is changed (LONG_RUN.md rule) |

### What would be reported against the 2027-2029 results

The main case does not change. Item I adds rows beside it, as LONG_RUN.md does for its other settings:

- for each year and both ends of κ: s = 0.25, 0.5 and 1, with the net cost in 2027-28 prices and its standard
  error, the split into job loss, survivor pay, dividends and corporation tax, both poverty measures with standard
  errors and without the most influential household, and the unemployed and inactive stocks;
- the difference from the main row, with the bootstrap standard error of the difference (same households, so paired);
- beside each row: the young share of the displaced, the fall in young employment, the ρ that holds survivor pay, the
  coverage gap, and the split into "who" and "state" from point 4;
- at κ 1, the same rows at ρ 0.15 exactly, by interpolation;
- one row with 16-24 hazards for the non-hire channel, at the central share.

## 6. Decisions

The author decided on 12 December 2026: decision 3, a central share of 0.25 with 0, 0.5 and 1 shown; decision 4,
score first with survivor pay held, no new runs, and buy the 426 runs only if the rows are to be published; and
publication of the survey counts rounded to the nearest 10,000, with the two smallest cells left out. The rest
stand as recommended until reviewed.


| # | Decision | Recommended | Alternative |
|---|---|---|---|
| 1 | Who stands in for the entrant not hired | Baseline private employees aged 16-24 | Build entrants from the non-employed: a new baseline, new arrays for everything, no comparison with existing rows |
| 2 | Where the quota is moved from | One pool for the economy: every young person's risk scales by the same multiple | Within occupation group: keeps the occupation mix, removes up to 73% of young managers by 2029 at s = 0.5. Free to show beside |
| 3 | Central share | 0.25, with 0, 0.5 and 1 shown | PLAN.md's 0, 0.5, 1 with 0.5 central: it matches the US relative gap and about doubles the US fall in levels |
| 4 | Survivor pay, and so whether ρ stays at 0.15 | First score with survivor pay held (ρ floats to 0.173 at the central share): 0 runs. Add ρ 0.15 exactly at κ 1 by interpolation: 0 runs. Buy the 426 runs for κ 0.3 only if the first rows are to be published | Buy the 426 runs now; they also test the interpolation |
| 5 | The s = 1 row, which fails G2 after 2027-28 | Show it as a stress row with the gap printed (1.47% in 2029-30), and its ρ of 0.311 printed, outside the headline | Optional B, 336 runs; or drop the row |
| 6 | Spells for a job not filled | Main-case spells, so the row differs from a layoff in JSA only; 16-24 hazards as one row beside | 16-24 hazards as the default: 12% fewer unemployed at s = 0.5 |
| 7 | Pay on entry | Keep the 0.9 in the arrays | Optional C, 480 runs per alternative |
| 8 | Age range | 16-24 as in the issue | 22-24, closer to the US evidence; free to show beside |
| 9 | Registering I1 to I6 in GATES.md; letting `summarise_year` take an engine, check the uplift rate instead of the array-family name, and report the engine's coverage | Done 12 December 2026 | Score from a separate script that copies `summarise_year` (risk of drift) |
| 10 | Klein Teeselink's and Hosseini-Lichtinger's own tables | Read both papers before the write-up; until then the figures above stay marked unverified | Cite only Brynjolfsson, Chandar and Chen and Humlum and Vestergaard |

## 7. Limits

- Nobody enters and nobody ages. A 24-year-old is 24 in every year, and the entrants of 2029 are drawn from the
  same people as those of 2027. By 2036-37 the central share has removed about 23% of young employment
  (10 × 0.66% × 3.5); the design is for 2027-2029 and later years need the cap and a second look.
- A job not filled is scored as a job lost. Someone never hired may stay in education, which the model sees only
  as a year without pay.
- The young who stand in have the pay and households of young people in work now, and the bias runs both ways.
  Entrants are probably paid less, which overstates the tax lost and the corporation tax gain together, so the sign
  on net cost depends on κ; the non-hire channel is about 15% of pay displaced at s = 0.25. Stand-ins have left
  home, rent or have children more often than entrants, so the benefit cost is probably overstated. Poverty can go
  either way: stand-ins who left home overstate the rise, entrants from poorer households understate it.
- No contributory JSA is right for a true first job, but some entrants have a record from earlier jobs, so the
  effect of the state is an upper bound. The saved `tax3/6/9` runs keep JSA in taxable income for the non-hire
  channel, which overstates the saving from no JSA by at most 20% of the JSA of those re-employed within the year.
- Rates built into the arrays: the model's 2027-28 under-25 Universal Credit allowance is £353.17 against GOV.UK's
  proposed £353.87 (immaterial), and it holds JSA flat at £75.65 and £95.55 against proposed 2027-28 rates of £78.30
  and £98.90, about 3.5% low in 2027-28 and more later.
- The share is a choice. The evidence for an age gradient is descriptive, from the United States, and contested.
- The occupation groups in `youth_ex_ante.py` are recovered from the cohort probabilities, because `engine.npz`
  does not store them. The scoring should read the group from the person table when pooling within groups.
- Second-order households keep the higher-ranked member when two are displaced (`collapse`), and the rank is the
  main case's, so in such households the young member is the one more often dropped. The coverage gap bounds it.

## 8. Results (12 December 2026, no new simulations)

Scored by `analysis/dynamics/youth_score.py`; full rows in `dynamics_results/run_path/youth/`. 2027-28 prices; a
minus sign is a gain to the government. Survivor pay is held at the main case's rate, so ρ floats (0.172 at
s = 0.25, 0.203 at 0.5, 0.31 at 1). I1 (quota) and I2 (s = 0 reproduces the main rows to 1e-9) pass in every year.

| 2029-30 | s = 0 (main) | **s = 0.25** | s = 0.5 | s = 1 (stress, fails G2) |
|---|---|---|---|---|
| Net cost, AI costs 70% of wages saved, £bn | 1.70 | **1.30** | 0.91 | 0.13 |
| Net cost, AI costs nothing, £bn | −5.50 | **−5.10** | −4.70 | −3.89 |
| BHC poverty, AI costs 70%, points | +0.152 | **+0.139** | +0.125 | +0.099 |
| Coverage gap (G2 limit 1%) | 0.25% | 0.49% | 0.78% | 1.47% |

- I6 direction holds: lower cost of job loss, smaller corporation tax gain, smaller poverty rise.
- No contributory JSA for the non-hire channel is worth only about £0.02bn a year at s = 0.25 (with JSA: 1.32 and
  −5.09). Most of the effect is who loses the job, not the benefit rules.
- 16-24 hazards for the non-hire channel lower the cost by a further £0.03-0.04bn.
- At κ 1 these rows hold survivor pay, not ρ 0.15; scoring ρ 0.15 exactly needs interpolation between the two array
  sets (not done). At κ 0.3 it needs the 426 runs, which wait until the rows are to be published.
