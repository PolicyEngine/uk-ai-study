# Labour-market assumptions of the dynamics extension against the literature

Review date: 9 December 2026. Scope: read-only review of branch `dynamics-wiring` (worktree `agent-a7a26ca0f67feefaf`). Docs read: `docs/dynamics/PLAN.md`, `GATES.md`, `engine.md`, `spells.md`, `uk_ai_study/dynamics/spells.py`, `docs/referee/phase2-calibration.md`. The repo was not edited.

## How sources were checked

Every figure below carries one of four evidence tags:

- **[read]**: I read the figure in the full text. The page or table and the version I read are given.
- **[abstract]**: I read it in the abstract or on an official web page.
- **[secondary]**: it comes from a search-engine summary or press coverage. Verify it before citing.
- **[repo]**: I recomputed it from the committed data or code.

Working-paper versions are flagged because their numbers sometimes differ from the published article.

## Summary table

| # | Assumption | Our value (headline / what the model actually uses) | Literature | Verdict |
|---|---|---|---|---|
| 1 | Unemployment spells from UNEM01 | Hazards 0.206 / 0.192 / 0.068 a month; mean completed spell 5.83 months; mean months out in year 1 4.48; stock shares 59.1 / 17.8 / 12.9 / 10.2 | Upward & Wright: over 40% of the displaced are unemployed at 3 months, under 15% at 12. X02 total U-outflow 49.1% a quarter against 38.4% implied by the fitted hazards (a gap the repo attributes to spurious U↔I churn) | **Aligned** for all unemployed. **Defensible but needs a sensitivity** for displaced workers and a shocked market |
| 2 | Share of U exits going to inactivity | Default 0.253 (derived); raw X02 0.412 | X02 raw 0.37–0.45 in every year 2001–2026 [repo]. Gomes 1996–2007: 18.0 / (27.8 + 18.0) = 0.39 [read]. Flows are biased upward by response error [read]. No UK figure for job losers was found | **Defensible as a range.** In years 1–10 a positive inactive or non-employment share fits Upward & Wright better than s = 0. In year 1 it adds to an overshoot that the model already has (see 3) |
| 3 | Earnings loss after displacement | Year-1 lost pay 0.436 at s = 0, **0.561 at the default s**; flat 10% re-employment penalty | UK first year: pay including zeros −0.367 (PSM), −0.382 (FE). Long run (7–10 years) −0.120 PSM, −0.17 FE; re-employed −0.101 to −0.145 [read]. US/Germany long-run losses 15–25% [read] | **Penalty aligned (UK).** Long-run total loss sits at the **low end** internationally. **Year-1 loss is misaligned (too high):** +19% at s = 0 and +53% at the default, against the UK figure. That is mostly because every displaced worker starts unemployed (no job-to-job moves or notice periods) |
| 4 | Benefits | New-style JSA up to 182 days at £95.55 (25+) [abstract]; q′ = 0.75 mixing weight → about **0.88 effective caseload take-up** among entitled displaced | DWP FYE 2025 UC (or equivalent): 72% caseload, 87% expenditure; singles without children 66%, couples without children 55% [abstract] | **JSA aligned** on duration and rate. **Take-up is high against DWP caseload evidence:** central 0.88 is near the expenditure rate, not the caseload rate. Use DWP 0.72 as a lower sensitivity (already planned) |
| 5 | Labour supply (planned D+G) | OBR Table A1 participation elasticities (men 0.227 → 0.023 by quintile), substitution 0.15 (as coded in policyengine-uk) | Hicksian extensive about 0.25, intensive about 0.3 (Chetty et al., [secondary]); Keane's average Hicks 0.31 [read]; Bargain et al.: married women 0.2–0.6, married men 0.05–0.15 (mean 0.10), extensive dominates [read]. Added-worker effects are small: Halla et al. 2020 [abstract] | **Defensible**, but **the sign of the partner response is a mechanism risk** (see 5) |
| 6 | AI displacement 0.7% of employees a year × 10 = 7% | about 203,000 a year; steady-state stock about +0.3pt unemployment | TBI: 1–3m UK jobs ultimately, peaks 60k–275k a year [secondary]. GS: 6–7% of US workers over about 10 years (range 3–14%) [secondary]. IPPR: 0 / 4.4m / 7.9m [abstract]. Acemoglu: 4.6% of tasks over 10 years [read]. Humlum & Vestergaard: null effects so far [secondary]. LFS redundancies about 3.5–5.3 per 1,000 a quarter [secondary] | **Defensible as a scenario.** It sits **mid-range** (above Acemoglu and TBI's low end, below IPPR central). Label it a scenario, not a forecast; add 3% and 14% cumulative bounds |

## 1. Unemployment spells and re-employment hazards (ONS UNEM01)

**Our values.** The model fits monthly exit hazards of 0.206, 0.192 and 0.068 (0–6, 6–12 and 12+ months) exactly to the 2025 average UNEM01 stock shares 59.1 / 17.8 / 12.9 / 10.2% (<6, 6–12, 12–24, >24 months). I recomputed the shares from `uk_ai_study/dynamics/data/unem01_duration_stocks.csv` (16+, the 12 rolling periods labelled 2025), and they match exactly; the stock is about 1.71m [repo]. The derived figures are:

- Mean completed spell: 5.83 months (GATES.md G5; this is the "5.8 months").
- Mean months unemployed in year 1: 4.48.

So the "year-10 duration shares" equal UNEM01 by construction, and the G3 gate is circular, as GATES.md itself says.

**Evidence.**

- **Displaced workers.** Upward & Wright (2019), *Economica* 86(341), read in the accepted manuscript (White Rose eprint 120329) and GEP WP 2015/10 p.13. After three months "more than 40% of displaced workers classify themselves as unemployed", falling to "less than 15% after 12 months" [read]. The model gives P(unemployed) of about 0.54 at 3 months (exp(−3 × 0.206)) and 0.09–0.12 at 12 months. Both are consistent with those bounds.
- **All unemployed (a gap, not corroboration).**
  - The X02 2025 quarterly hazards are U→E 28.7%, U→I 20.1% and still unemployed 50.9% [repo, recomputed from `x02_unemployment_flows.csv`].
  - The like-for-like comparison is the share of the steady-state stock leaving within a quarter: 38.4% implied by the UNEM01 hazards against X02's 49.1%. That is a gap of about a quarter, which the repo attributes to spurious U↔I churn (`spells.md`).
  - Gomes (2009), BoE WP 367, Chart 1 (printed p.10), gives 27.8% U→E and 18.0% U→I for 1996–2007 [read].
- **Not obtained:** claimant-count duration evidence and Smith (2011, *EJ*). They would be the next independent duration benchmarks.

**Concerns.**

1. **The stock was not in a steady state in 2025.** `spells.md` notes the 16+ stock rose about 21% and the 12+ stock about 50% during 2025. The long-term stock grew faster than the total, so this is not a pure inflow surge, and the direction of the bias is not clear from first principles. Empirically, the latest-12-month window gives slower exit: 4.75 against 4.48 months unemployed in year 1 (`spells.md`). The doc should report that sensitivity next to the caveat.
2. **Population.** UNEM01 covers all unemployed people, including entrants and re-entrants from inactivity, not job losers.
3. **Unsupported claim.** `phase2-calibration.md` says "AI-displaced workers are higher-earning, which in UK evidence goes with shorter spells (Upward and Wright 2019)". I searched the accepted manuscript and found no heterogeneity by pay, skill or education. The authors say sample sizes "limit the extent to which we can reliably estimate the impact of displacement on narrowly defined sub-groups" (manuscript p.4). See the misquotes section.
4. **Cyclicality.** A shock that displaces 7% of employees is a large labour-demand shock.
   - Schmieder, von Wachter & Heining (2023, AER 113(5)), read in IAB DP 20/2022: going from peak to trough of the cycle raises short-term earnings losses from −13% to −25%, "strikingly similar" to Davis & von Wachter's US −18% to −25% (Table 2, Panel A; p.24) [read].
   - The AER abstract says losses are "nearly doubling in size during downturns" and "increase with duration of nonemployment" [secondary, via search].
   - The steady-state hazards ignore this.

**Verdict.** Aligned as a description of 2025 unemployment, and the 6- and 12-month points match Upward & Wright. Defensible but needs a sensitivity for AI-displaced workers.

**Suggested change.**

- Keep `hazard_scale` ×0.5–1. Tie the lower end explicitly to the recession evidence (Schmieder et al. 2023; Davis & von Wachter 2011).
- Report the latest-window sensitivity (4.75 vs 4.48 months) next to the non-steady-state caveat.
- Drop or re-source the "higher-earning means shorter spells" claim.
- Once the licensed LFS panels are available, use the existing `lfs_panels.py` recent-job-loser population (employed at q−1, unemployed at q) in place of all-unemployed UNEM01.

## 2. Share of unemployment exits going to inactivity (0.253 default, 0.412 raw)

**Our values.**

- Raw X02 2025: 20.1 / (28.7 + 20.1) = 0.412 [repo, recomputed].
- Derived default: 1 − 28.7/38.4 = 0.253. This makes the model's job-finding flow equal X02 U→E.

**Evidence.**

- **Long X02 series.** I recomputed the raw share for every year in the committed X02 extract. It lies between 0.37 and 0.45 in every year from 2001 to 2026 (0.385 in 2001, 0.418 in 2008, 0.445 in 2009, 0.399 in 2023, 0.445 in 2024, 0.413 in 2025) [repo]. So 0.41 is not a 2025 artefact.
- **Gomes (2009).** BoE WP 367, Chart 1 (printed p.10), gives 1996–2007 averages of 27.8% U→E and 18.0% U→I, a share of 0.39 [read]. On printed p.8 he warns that response errors "are cumulative and lead to an overestimation of flows… particularly in the flows between unemployment and inactivity" [read]. The repo cites this correctly. Published version: Gomes (2012), *Labour Economics* 19(2) (not opened).
- **Job losers specifically.** Gomes, printed p.17, reports that "involuntary separations" (dismissals, redundancies, end of temporary contracts) make up 40–45% of E→U flows. "Other reasons" (health, family, early retirement) account for over 70% of E→I flows [read]. People who leave work involuntarily therefore mostly enter unemployment and are job-attached. This suggests, without quantifying, that U→I among recent job losers is below the all-unemployed average.
- **Recall-based flows.** Elsby, Smith & Wadsworth (2011), *Oxford Review of Economic Policy* 27(2), read in Warwick WP 962, p.17, use annual-recall LFS flows. They attribute only "perhaps 10 percent of each upswing" in unemployment to the participation margin [read]. That supports reading quarterly U↔I churn as partly spurious or transient.
- **Ten-year states.** Upward & Wright (accepted manuscript, pp.18–19): ten years after job loss the employment gap is about 8pp. It splits into unemployment 2pp, self-employment 3.3pp, ill-health and mortality 0.5pp, and education and family care 2.2pp [read]. Long-run inactivity among the displaced is small but not zero.

**Cross-check against the earnings profile.** This is the most informative check, and unlike G3 it is not circular. I ran `spells.lost_pay_share` read-only and compared it with Upward & Wright's Table 7 (accepted manuscript p.28).

- **Window means on both sides.** Upward & Wright's "<1 year after" row pools first interviews that fall at different points in the year after displacement (footnote 23). Its counterpart is therefore the model's mean over months 0–12, not a point value.
- **Model rows:** the expected share of prior pay lost, averaged over each window.

| Window after displacement | U&W col 1, pay incl. zeros (PSM) | U&W col 4, total labour income | s = 0 | s = 0 + `never_return` 0.05 | s = 0.1 + `never_return` 0.05 | s = 0.253 (default) | s = 0.253 + `never_return` 0.03 | s = 0.412 |
|---|---|---|---|---|---|---|---|---|
| <1 year | −0.367 | −0.346 | 0.436 | 0.464 | 0.511 | 0.561 | 0.574 | 0.641 |
| 1–3 years | −0.230 | −0.217 | 0.141 | 0.184 | 0.226 | 0.257 | 0.279 | 0.339 |
| 3–5 years | −0.179 | −0.181 | 0.108 | 0.153 | 0.170 | 0.162 | 0.187 | 0.207 |
| 5–7 years | −0.172 | −0.156 | 0.102 | 0.146 | 0.154 | 0.125 | 0.151 | 0.148 |
| 7–10 years | −0.120 | −0.116 | 0.100 | 0.145 | 0.147 | 0.108 | 0.135 | 0.118 |

All model columns use the 10% penalty and the all-ages band.

What the table shows:

1. **Year 1 is too high in every configuration.** The overshoot is +19% at s = 0 (0.436 vs 0.367) and +53% at the default (0.561). Because even s = 0 overshoots, the inactive share is not the only cause. The model starts every displaced worker unemployed at lag 0; the BHPS sample includes job-to-job movers and people who work through a notice period.
   - Simple arithmetic: if a share j of the displaced were re-employed at once at 90% of prior pay, year-1 loss would be (1 − j) × L + 0.1j. Matching 0.367 needs j ≈ 0.21 at s = 0 and j ≈ 0.42 at the default.
   - No UK figure for j was verified here; the LFS panels could measure it.
2. **Years 1–10 favour a positive non-employment share.** s = 0 is far too low in years 1–7 (0.10–0.14 against 0.17–0.23). Two configurations track Upward & Wright within about 0.03 from year 1 onward:
   - the default s = 0.253, with or without `never_return` 0.03;
   - s = 0.1 with `never_return` 0.05.
3. **Inference.** In the medium run, the evidence supports some lasting exit from paid employment; Upward & Wright show self-employment, sickness and family care. In year 1, it supports faster first re-employment than the model allows.

Caveats: Upward & Wright cover 1991–2007, and the samples differ (BHPS displaced versus UNEM01 all unemployed).

**Verdict.** Defensible as a range [0, 0.412], and the repo's derivation is transparent. The medium-run Upward & Wright profile is in fact better matched with a positive share than with s = 0. As the year-1 driver, however, the default compounds an overshoot the model already has. It adds about £0.4bn of cost and +0.4pt BHC poverty over round 4 (GATES.md record 4), so the year-1 headline should not rest on it without job-loser evidence.

**Suggested change.**

- Add the profile table above as a non-circular validation gate (the target is Upward & Wright Table 7, within a stated tolerance).
- Add a "immediate re-employment" share j for job-to-job moves and notice periods, measured with `lfs_panels.py` (employed at q−1, redundant, employed at q). Until it is measured, show j = 0 and j ≈ 0.2 as bounds.
- Measure U→I for recent job losers, or for LFS reason "dismissed/made redundant", with the same panels, and use that as the central value.
- Allow `never_return` from year 1, not only in the years 6–10 band. The medium-run fit benefits from it.

## 3. Earnings losses after displacement

**Our values.**

- Year-1 lost pay share 0.436 (s = 0; round 4). The dynamics default gives **0.561**.
- Flat 10% penalty on re-employment pay at every lag (range 0–20%), with no recovery. An optional Upward & Wright Table 7 col 2 profile is available.

**Evidence.**

| Study | Setting | Short run | Long run | Tag |
|---|---|---|---|---|
| Upward & Wright (2019), *Economica* 86(341), 166–200 | UK BHPS 1991–2007 | Pay incl. zeros −0.382 (FE, Table 4), −0.367 (PSM, Table 7); total income −0.330 / −0.310; benefit income offsets only +0.017 | 7–10 years: pay incl. zeros −0.17 (FE, text p.21), −0.120 (PSM); re-employed −0.101 (and −0.106 to −0.145 over the earlier windows); total income −0.105. Re-employed hours barely fall, so the loss is wages (p.25) | [read], accepted manuscript Tables 4, 7; GEP WP 2015/10 |
| Hijzen, Upward & Wright (2010), *JHR* 45(1), 243–269 | UK admin data (NES/ABI) | Closures 18–35% a year over the first five years; mass layoffs 14–25% | Mostly non-employment | [secondary] (JHR abstract via search). Upward & Wright's WP conclusion says the composition differs from their own |
| Jacobson, LaLonde & Sullivan (1993), *AER* 83(4), 685–709 | Pennsylvania, high-tenure workers, distressed firms | — | about 25% a year, still 25% five years on | [secondary] (AER abstract and Chicago Fed EP summary via search) |
| Davis & von Wachter (2011), *BPEA* Fall | US SSA | PV loss 1.4 vs 2.8 years of earnings (low vs high unemployment) | 10–20 years out: 15–20% (recession), about 10% (expansion) | [read by the repo's own review; not re-read here] |
| Lachowska, Mas & Woodbury (2020), *AER* 110(10), 3231–66 | Washington State, Great Recession | about 48% in the first quarter (p.19) | **16% five years on** (p.19); about 45% hours / 55% wages (p.21); hourly wage −10% at once, about −7% permanently (p.23) | [read], **2017 WP version** (Princeton). The published AER abstract says 17% from employer premiums, not the WP's 11%; quote the AER for the decomposition |
| Schmieder, von Wachter & Heining (2023), *AER* 113(5), 1208–54 | Germany IAB, mass layoffs | Year 0 almost 30% (p.20); −13% (peak) to −25% (trough), Table 2 (p.24) | about 15% after 10 years (p.20); wages −8–9% at once, about −6% long run (p.21); about two-thirds of the long-run loss is wages (p.22) | [read], **IAB DP 20/2022 version** |
| Arulampalam (2001), *EJ* 111(475) | UK BHPS men | Re-entry wage penalty about 6% | rising to 14% after three years | repo-verified (abstract); not re-read |

**Reading.**

1. **The 10% penalty on re-employment pay is well supported for the UK.** It sits at Upward & Wright's −0.101 to −0.145 and close to Lachowska et al.'s permanent hourly-wage loss (about 7%) and Schmieder et al.'s (about 6%). Those two US and German studies show part of the gap is hours, which the flat penalty folds in.
2. **The long-run total loss is at the low end.** With re-employment absorbing, the model's 7–10 year loss is about 0.10–0.12. That matches Upward & Wright's PSM −0.120 but is below their FE −0.17, and below the US and German 15–25%. A 20% upper sensitivity is consistent with JLS and Davis & von Wachter's recession estimates.
3. **The year-1 loss is too high.** Against Upward & Wright's first-year −0.367 (PSM) or −0.382 (FE), the model gives 0.436 at s = 0 (+14–19%) and 0.561 at the default (+47–53%). The structural reason is that everyone starts unemployed at lag 0 (§2). Lachowska et al.'s 48% is a single first quarter and Schmieder et al.'s about 30% is year 0 in Germany, so neither supports a 0.56 annual figure.
4. **No recovery** matches Upward & Wright, Lachowska et al. ("recovered sluggishly") and Schmieder et al. ("very gradually").

**Verdict.**

- Penalty: aligned.
- Long-run total loss: defensible, at the low end; keep 0–20%.
- Year-1 loss: misaligned (too high), by about 19% at s = 0 and about 53% at the default.

**Suggested change.**

- Keep the penalty at 10%, range 0–20%. Cite Lachowska et al. (2020) and Schmieder et al. (2023) as corroboration for the persistent wage component.
- Add an explicit "recession-scaled" sensitivity: double the short-run loss and use a 15–20% long-run penalty (Schmieder et al.; Davis & von Wachter), because a 7% displacement is recession-sized.
- Report the profile validation in §2 rather than a single year-1 number.

## 4. Benefits: new-style JSA and UC take-up

**JSA.** GOV.UK (*Jobseeker's Allowance*, accessed 9 December 2026) says New Style JSA is paid "up to 182 days (about 6 months)", at up to £75.65 under 25 and £95.55 for 25 and over [abstract]. That matches the repo's 26 weeks at £95.55. £95.55 is the 25+ rate. I did not check in the frozen `statesim` code whether under-25s get £75.65; that is a check to make.

Two modelling notes:

- GATES.md record 4's "correct treatment" pays JSA only in unemployed months, which is right. New Style JSA needs Class 1 NICs in the relevant tax years, and the inactive get none.
- No official take-up estimate for contributory JSA was found. From GATES.md record 4, the JSA months appear to be paid to every unemployed displaced worker. I did not verify that in code. If it holds, the model assumes full New Style JSA claiming and full NIC eligibility, and that should be stated.

**UC take-up.** DWP, *Income-related benefits: estimates of take-up, FYE 2025* (GB; UC composite is an official statistic in development) [abstract]:

- UC (or equivalent) take-up is 72% by caseload and 87% by expenditure. FYE 2024 was 74% / 87% (not directly comparable).
- Singles with children: 94% / 97%.
- Singles without children: 66% / 82%.
- Couples with children: 60% / 78%.
- Couples without children: 55% / 74%.
- No split by work status is published.

**Our value.** q′ = 0.75 is a **mixing weight**, not a take-up rate. Effective caseload take-up among entitled displaced benefit units is 0.53 + 0.47 × 0.75 ≈ **0.88**, measured as the claim-flag share among entitled existing unemployed in Microcosm (`phase2-calibration.md`).

Against DWP:

- 0.88 is about DWP's **expenditure** take-up (87%) and well above caseload take-up (72%).
- DWP caseload take-up is 55–60% for couples and 66% for singles without children. Whether displaced workers are concentrated in those family types was not checked here. It can be read off the Microcosm displaced set, and if they are, 0.88 is further from the evidence.

Arguments for higher take-up among the newly unemployed: large entitlements, Jobcentre contact through JSA, and Anderson & Meyer's (1997) entitlement gradient (not verified here). Arguments for lower: redundancy pay counted as capital (UC's £6,000/£16,000 limits), partner earnings, and stigma among first-time claimants.

**Verdict.** JSA is aligned. UC take-up is defensible only as a caseload-weighted upper case. The central 0.88 needs an explicit argument for why the displaced exceed DWP's 72%, and the F1 gate (expenditure ≥ caseload take-up) is the right check.

**Suggested change.**

- Report results at caseload take-up 0.72 (DWP), with DWP's family-type values (0.55–0.94) applied to the displaced set's composition as a sensitivity.
- State in the text that q′ = 0.75 implies 0.88 effective take-up.
- Model redundancy pay as UC capital (item H) before choosing the central value; it probably dominates the take-up question for higher earners.

## 5. Labour-supply responses (planned item D+G)

**Planned values.** policyengine-uk's `dynamics/participation.py` uses OBR participation elasticities attributed to OBR Table A1 (*NICs cut: impact on labour supply* note, p.8) [repo: read in the installed package; the OBR PDF itself was blocked]:

- Men: 0.227 / 0.182 / 0.136 / 0.091 / 0.023 by income quintile.
- Single women without children: 0.216 → 0.022.
- Women without children with a working partner: 0.432 → 0.043.
- Lone parents with a youngest child aged 0–2: 1.195 → 0.120.
- A substitution elasticity of 0.15 for childless single adults (package test).

PolicyEngine-UK's docs give intensive substitution elasticities of 0.094–0.439 and income elasticities of −0.185 to 0 [abstract].

**Literature.**

- **Keane (2011)**, *JEL* 49(4), 961–1075: "a simple average of Hicks elasticities across all the studies I examine is 0.31". For males, most economists believe the elasticities are small (abstract, p.961) [read].
- **Chetty, Guren, Manoli & Weber** (2011 AER P&P 101(3), 471–75; 2012 NBER Macro Annual 27). Hicksian (steady-state) elasticities of about 0.25 extensive and about 0.3 intensive (some citations give 0.33). Micro steady-state extensive about 0.26, all below 0.45 [secondary; verify in NBER WP 16729].
- **Bargain, Orsini & Peichl (2014)**, *JHR* 49(3), 723–838, read in IZA DP 6735 (2012) [read]:
  - Own-wage elasticities for married women "lie in a narrow range between .2 and .6" (p.2).
  - Married men "usually ranging between around .05 and .15… the mean hour elasticity is .10" (p.14).
  - "The extensive (participation) margin dominates the intensive (hours) margin". Income elasticities are "extremely small everywhere".
  - The UK is among the low-elasticity countries for married women.
- **Blundell, Bozio & Laroque** (2011 AER P&P; 2013 *Fiscal Studies* 34(1), 1–29). Both margins matter for total-hours changes in the UK, US and France, with large differences by age and sex [secondary]. No elasticity values were verified.
- **Partner responses.** Halla, Schmieder & Weber (2020), *AEJ: Applied* 12(4), 253–87, Austria: wives' labour supply "increases moderately due to extensive margin responses", and wives' earnings recover "a tiny fraction of the household income loss" [secondary] (published abstract via search). Stephens (2002, JOLE), the US added-worker effect, was not verified here.

**Mechanism risk (my inference, not tested in code).** In the UK the added-worker effect works through an income effect, which Bargain et al. find is near zero. Under UC, a partner's job loss also raises the couple's UC award and steepens the effective taper on the other partner's earnings. A model that uses OBR **gain-to-work participation elasticities** would therefore predict partners' participation **falls** after a displacement, the opposite of PLAN.md's expectation that "Partners' participation rises". The OBR tables are elasticities to financial incentives and contain no added-worker channel.

**Verdict.** The magnitudes are defensible: OBR values sit inside the Bargain et al., Chetty et al. and Keane ranges. The direction of the partner response is an unresolved modelling risk.

**Suggested change.**

- Use the OBR elasticities as central, with zero as the lower bound (PLAN.md already does this).
- Treat any added-worker response as a separate, small reduced-form term bounded by Halla et al. (2020): offset under 10% of household earnings loss, as PLAN.md proposes.
- Test that the sign of the partner response is reported rather than assumed.
- Keep the displaced worker's own labour supply out of the elasticity block. Their hours are set by the spell model; PLAN.md already excludes them.

## 6. AI displacement: 0.7% of employees a year for 10 years (7% cumulative)

Three different concepts are kept apart below:

- the **gross annual displacement flow** (our assumption);
- the **cumulative share of workers displaced**;
- the **exposure or task share**, which is not a share of workers.

| Concept | Source | Figure | Tag |
|---|---|---|---|
| Flow: UK baseline redundancies | ONS LFS redundancy rate (RED01, official statistics in development) | about 3.5–5.3 per 1,000 employees a quarter in 2025 (145,000 in Oct–Dec 2025), so roughly 1.5–2% of employees a year | [secondary] |
| Flow: UK AI | Tony Blair Institute (Nov 2024), *The Impact of AI on the Labour Market* | Peaks of 60,000–275,000 jobs a year; 1–3m ultimately displaced; unemployment peak "in the low hundreds of thousands" | [secondary] (Euronews; TBI page rate-limited) |
| Cumulative: US | Goldman Sachs (Aug 2025), Briggs | 6–7% of US workers displaced if AI is widely adopted over about 10 years; range 3–14%; transitional unemployment about +0.5pt | [secondary] (GS page returned 403). A later 9% figure appeared in one press report only and is unverified |
| Cumulative: UK | IPPR (Mar 2024), *Transformed by AI* | 11% of tasks exposed now, 59% in the second wave. First wave: 0 / 545k / 1.5m jobs lost; second wave: 0 / 4.4m / 7.9m (best / central / worst). Timescale not stated beyond "next five years" | [abstract] (IPPR press release) |
| Task share | Acemoglu (2024/2025), "The simple macroeconomics of AI", *Economic Policy* 40(121), 13–58 | 0.23 × 0.200 = **4.6% of tasks** impacted within 10 years (May 2024 WP, pdf p.27); TFP no more than 0.66% over 10 years, possibly below 0.53% | [read], May 2024 WP |
| Exposure | IMF SDN/2024/001 (Cazzaniga et al.) | about 40% of global and about 60% of advanced-economy employment exposed; about half of exposed jobs may be negatively affected | [secondary] |
| Exposure | Eloundou et al. (2023 arXiv; *Science* 2024) | about 80% of US workers have at least 10% of tasks exposed; about 19% have at least 50% | [secondary] (arXiv v2 abstract via search; the *Science* version was not seen) |
| Exposure | OECD Employment Outlook 2023 | Occupations at highest risk of automation are 27% of employment (OECD average; the UK among the lowest) | [secondary] |
| Realised | Brynjolfsson, Chandar & Chen, "Canaries in the coal mine" | 22–25-year-olds in the most exposed occupations: relative employment decline of 13% (Aug 2025, [secondary/recall]), 16% (Jan 2026 draft) and 19% (Aug 2026 revision) [secondary]. Descriptive, not causal; no "widespread, economy-wide job displacement" | [secondary] |
| Realised | Humlum & Vestergaard (2025), "Large language models, small labor market effects", NBER w33777 (retitled "Still waters, rapid currents") | Precise nulls on earnings and hours; rules out effects above 1% (first version) or 2% (later version) two years after ChatGPT | [secondary] |
| Historical | Acemoglu & Restrepo (2020), *JPE* 128(6) | One more robot per thousand workers lowers the employment-to-population ratio by 0.2pp and wages by 0.42% | [secondary] (abstract snippet) |

**Reading.**

- **Flow.** 0.7% × about 29m ≈ 203,000 a year sits inside TBI's annual peak range (60k–275k) but near its top, and is held for 10 years rather than peaking. It adds roughly 35–45% to baseline UK redundancies.
- **Cumulative.** 7% (about 2.0m) is inside TBI's 1–3m ultimate, at Goldman Sachs' 6–7% US baseline, and below IPPR's central 4.4m (about 13%).
- **Tasks.** It is above what Acemoglu's 4.6% of tasks would imply if displacement were proportional to tasks affected. It is far above anything observed so far: Humlum & Vestergaard find nulls, and Brynjolfsson et al. find concentration in young workers' hiring.
- **Mechanism.** The emerging evidence points to reduced hiring of young entrants rather than layoffs of incumbents. Item I (reallocating part of the quota to non-hiring) is the right response.
- **Unemployment.** The model's steady state of about +0.3pt (GATES G5) is close to Goldman Sachs' +0.5pt transitional effect and TBI's "low hundreds of thousands". The OBR scenario's +1.4pt is the outlier, because it maps displacement to an unemployment stock. GATES.md already states this gap.

**Verdict.** Defensible as a central **scenario**: mid-range among credible estimates. It is not a forecast, and current realised evidence is near zero.

**Suggested change.**

- Present 7% as a scenario with bounds of 3% (Goldman Sachs low, TBI low) and 14% (Goldman Sachs high, about IPPR central).
- Keep the front-loaded logistic path.
- Cite TBI's annual-peak range and ONS redundancy rates as the like-for-like flow benchmark.
- Do not cite IMF, OECD or Eloundou exposure shares as displacement rates.

## Misquotes and citation problems found

1. **`phase2-calibration.md`, Upward & Wright summary. Mostly not a misquote; `spells.md` overstates the correction.** The frozen note says "an immediate income loss of nearly 40 per cent and a long-run loss of about 10 per cent, driven mainly by lower pay on re-employment rather than lower employment". The accepted manuscript's own introduction (p.4) says "an immediate loss in income of nearly 40%, and a long-run reduction in income of approximately 10%". The 80% of the long-run loss that comes from post-displacement earnings is "predominantly a fall in wages" (GEP WP introduction, pdf p.5). So the note faithfully paraphrases the authors. The authors' own tables show that the ~40% is earnings including zeros (−0.367/−0.382) and first-year total income is −0.31/−0.33. The only real slip is applying "mainly lower pay" to the short run: in the first year, 60% of the loss is lower employment (FE text p.21: 0.151/0.382 is pay). `spells.md`'s correction bullets are right about the tables but should say the wording comes from the authors' own introduction.
2. **`phase2-calibration.md`: "AI-displaced workers are higher-earning, which in UK evidence goes with shorter spells (Upward and Wright 2019, below)". Unsupported.** Neither the GEP WP nor the accepted manuscript contains a breakdown by pay, skill or education, and the authors say small samples prevent sub-group estimates (manuscript p.4). This sentence underpins the claim that the UNEM01 spells are "conservative", so it needs another source or removal.
3. **Hijzen, Upward & Wright (2010) "per year".** The JHR abstract says "18–35 percent per year"; Upward & Wright's later WP describes the same range as "in the first five years". `spells.md` quotes the abstract correctly. When used, say "per year over the first five years (abstract)".
4. **Lachowska, Mas & Woodbury: version drift.** The 2017 WP says 16% at five years and 11% of the loss from employer premiums; the 2020 AER abstract says employer premiums explain 17%. Cite the AER for the decomposition.
5. **Brynjolfsson, Chandar & Chen.** PLAN.md's "19% (2026 version)" matches the August 2026 revision. Older drafts gave 13% and 16%, so always cite the version date.

## Top three issues

1. **The year-1 earnings loss is too high against UK evidence in every configuration.** It is +19% at s = 0 (0.436 vs Upward & Wright's 0.367) and +53% at the default inactive share (0.561). The main structural cause is that every displaced worker starts unemployed, with no job-to-job moves or notice periods. Matching year 1 would need about 21% (s = 0) to 42% (default) immediately re-employed. In years 1–10, by contrast, a positive non-employment share (default s, or s = 0.1 with `never_return` 0.05) fits Upward & Wright and s = 0 does not. Add an immediate re-employment share, measure it and the job-loser U→I share with the LFS panels, and adopt the Upward & Wright profile as a non-circular gate.
2. **UC take-up for the displaced (effective 0.88) is well above DWP's 72% caseload estimate, and 55–66% for the family types typical of displaced workers.** It needs a stated justification and a central-or-lower 0.72 run. Redundancy pay counting as UC capital (item H) should be wired before choosing the central value.
3. **Spells and penalties are calibrated to a calm 2025 market and all unemployed people, but a 7% displacement is recession-sized.** German and US evidence shows losses nearly double in downturns, and the 2025 stock was rising, which biases fitted spells short. Pair the 7% scenario with a recession-scaled sensitivity (`hazard_scale` 0.5, penalty 15–20%), and frame the 7% path itself as mid-range with 3–14% bounds.

## Sources

- Upward & Wright, accepted manuscript: https://eprints.whiterose.ac.uk/id/eprint/120329/1/Peter.pdf; GEP WP 2015/10: https://nottingham.ac.uk/gep/documents/papers/2015/2015-10.pdf
- Hijzen, Upward & Wright 2010 (abstract): https://econpapers.repec.org/RePEc:uwp:jhriss:v:45:y:2010:i:1:p243-269
- Lachowska, Mas & Woodbury, WP: https://www.princeton.edu/~amas/papers/DWLMW.pdf; AER: https://www.aeaweb.org/doi/10.1257/aer.20180652
- Schmieder, von Wachter & Heining, IAB DP 20/2022: https://doku.iab.de/discussionpapers/2022/dp2022.pdf; AER: https://www.aeaweb.org/doi/10.1257/aer.20200252
- Jacobson, LaLonde & Sullivan 1993: https://econpapers.repec.org/RePEc:aea:aecrev:v:83:y:1993:i:4:p:685-709
- Gomes 2009, BoE WP 367: https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2009/labour-market-flows-facts-from-the-united-kingdom.pdf
- Elsby, Smith & Wadsworth 2011, Warwick WP 962: https://warwick.ac.uk/fac/soc/economics/research/workingpapers/2011/twerp_962.pdf
- GOV.UK JSA: https://www.gov.uk/jobseekers-allowance
- DWP take-up FYE 2025: https://www.gov.uk/government/statistics/income-related-benefits-estimates-of-take-up-financial-year-ending-2025/income-related-benefits-estimates-of-take-up-financial-year-ending-2025
- Keane 2011: https://gattonweb.uky.edu/Faculty/Ziliak/Keane_JEL_2011.pdf
- Bargain, Orsini & Peichl, IZA DP 6735: https://docs.iza.org/dp6735.pdf
- Chetty et al., NBER WP 16729: https://www.nber.org/papers/w16729
- Halla, Schmieder & Weber 2020: https://www.aeaweb.org/doi/10.1257/app.20180671
- Acemoglu, May 2024 WP: https://shapingwork.mit.edu/wp-content/uploads/2024/05/Acemoglu_Macroeconomics-of-AI_May-2024.pdf
- IPPR press release: https://www.ippr.org/media-office/up-to-8-million-uk-jobs-at-risk-from-ai-unless-government-acts-finds-ippr
- TBI (via Euronews): https://www.euronews.com/next/2024/11/08/ai-could-displace-three-million-uk-jobs-but-long-term-losses-are-relatively-modest-report-
- Goldman Sachs: https://www.goldmansachs.com/insights/articles/how-will-ai-affect-the-global-workforce
- IMF SDN/2024/001: https://www.imf.org/en/Publications/staff-discussion-notes/Issues/2024/01/14/Gen-AI-Artificial-Intelligence-and-the-Future-of-Work-542379
- Eloundou et al.: https://arxiv.org/abs/2303.10130
- Brynjolfsson, Chandar & Chen: https://digitaleconomy.stanford.edu/publication/canaries-in-the-coal-mine-six-facts-about-the-recent-employment-effects-of-artificial-intelligence/
- Humlum & Vestergaard: https://bfi.uchicago.edu/working-paper/large-language-models-small-labor-market-effect/ ; https://www.nber.org/papers/w33777
- Acemoglu & Restrepo 2020 (summary): https://news.mit.edu/2020/how-many-jobs-robots-replace-0504
- OECD Employment Outlook 2023: https://www.oecd.org/employment/oecd-employment-outlook-2023_9c86de40-en
- ONS redundancies: https://www.ons.gov.uk/employmentandlabourmarket/peoplenotinwork/redundancies
