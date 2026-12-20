# Firm-side, fiscal and exposure assumptions of the dynamics extension: literature check

Date: 2026-12-09. Scope: read-only review of `docs/dynamics/{PLAN,GATES,engine,closure}.md`, `uk_ai_study/dynamics/closure.py`, `docs/dynamics/indices.md` (read from commit `b10d7f2` on the item A branch; it is not on `dynamics-wiring`), and `dynamics_results/run_path/pilot_2027/README.md`, at worktree `agent-a7a26ca0f67feefaf`, branch `dynamics-wiring`. Nothing in the repo was edited.

Source tags:
- **[read]**: the figure was read in the primary text, with the version and page given.
- **[abstract]**: read in the publisher's or authors' abstract only.
- **[secondary]**: from a search summary or a third party, not checked in the primary text.
- **[unverified]**: recalled and not checked. These figures should not go into the paper until checked.

Citation counts:
- They are OpenAlex `cited_by_count`, retrieved on 2026-12-09.
- One Google Scholar fetch was attempted and was redirected to Google's bot check, so Scholar counts were not retrieved. Scholar counts are usually higher.
- OpenAlex counts are also higher than the Crossref counts in `indices.md`. For example, Felten et al. (2021) has 1,041 in OpenAlex against 562 in Crossref, and Eloundou et al. 2,791 against 977.

---

## 0. Summary table

| # | Assumption | Our value | Literature range | Verdict | Suggested value / sensitivity |
|---|---|---|---|---|---|
| 1a | Corporation tax on the extra profit | 25% | Main rate 25% above £250k profit; £77.5bn of £87.9bn of 2024-25 CT liabilities was charged at the main rate (HMRC) | **Aligned** | Keep 25%. Optional: 19% small-profits sensitivity. |
| 1b | Payout of post-tax profit | 0.5 | Constructed ONS PNFC average 0.36–0.82, median 0.63 (repo). Under dividend smoothing (Lintner 1956), the year-one marginal payout of a windfall is below the target payout. | **Defensible; needs citation and sensitivity** | Keep 0.5 as the long-run value. Run 0.36 and 0.63, plus a lagged-payout sensitivity in years 1–2. |
| 1c | UK-household share `s` of the payout | 0.5 | ONS 2024: rest of world 58.8%, individuals 11.6%, pension funds 1.6%, insurers 1.2% of quoted shares | **Misaligned as a central value** (it is the top of the plausible range) | Central 0.25 [choice]. Range 0.1–0.5, with 0.5 labelled the owner-managed upper bound. |
| 1d | Profit share `phi` (no AI input costs) | 1 | No direct estimate of the cost of AI that replaces a worker was found. Robot "expert reports put cost savings at about 30% of labor costs" (Acemoglu 2025, p. 15). By that analogy, the substitute costs about 70% of the replaced pay. Acemoglu's 27% for AI is a productivity gain on tasks still done by workers, not a substitution cost. | **Misaligned** (phi = 1 is a corner) | Net cost-saving share κ = 0.3 [choice, robot analogy], range 0.15–1. |
| 1e | Workers' share of corporation tax (memo) | 0 (memo 0.49) | 0.30–0.51: FPS 2018 "about one-half"; SSZ 2016 30–35%; ADM 2012 49c per $1 | **Aligned as a memo** | Keep it outside the sum. Cite FPS and SSZ beside ADM. |
| 2 | Survivor pay uplift | Round 4: 2.6% of the survivor wage bill at 7% displacement. In £, this is a constant **0.24–0.26 of cumulative displaced labour cost**. Closure (b): λ = 0.42–0.54 of current-year saving, which is **0.24 → 0.06–0.08** of cumulative cost by year 10 | Rent-sharing: £0.29 per £1 of surplus (KPWZ 2019; 0.48–0.61 for stayers); elasticity to value added 0.05–0.15 (CCHK 2018); UK 0.26 (1983–99) falling to 0.09 (2000–16) (BBM 2024). AI-specific: 3–7% of productivity gains reach earnings (Humlum & Vestergaard 2025). | **Depends on κ.** At κ = 1, round 4's 0.24–0.26 matches only the top estimate (KPWZ's IV figure, 0.29). At κ = 0.3 it implies workers get about 0.85 of the net rent, above every estimate. Closure (b)'s pass-through decays to 0.08 of gross by year 10, which is inside the range for either κ; its earlier years are inside only at κ = 1. (b) has the right form on the wrong base. | U_t = ρ · κ · S^a_t, with ρ = **0.15** of net rent (range 0.05–0.30). Gross pass-through ρκ = 0.045 at κ = 0.3, or 0.15 at κ = 1. In elasticity terms, ρ ≈ ε × W/VA, so ε 0.05–0.15 maps to ρ 0.03–0.09. |
| 3a | Price pass-through π | 0 | Cost increases: about 75% to consumers (Harasztosi & Lindner 2019); full pass-through to grocery prices (Renkin et al. 2022). Automation lowers prices (Aghion et al. 2020; Graetz & Michaels 2018). Cost decreases pass through more slowly (Peltzman 2000). | **Misaligned as central** (0 is a corner that maximises profit) | Central π = 0.3 of the net rent, phased from 0 in year 1 to 0.3 by year 5. Sensitivity 0 and 0.75. |
| 3b | Non-profit leakage (1 − phi) | 0 | As 1d | **Misaligned** | As 1d. |
| 4 | Exposure index used as the displacement allocation key | C-AIOE (Felten × Pizzinelli θ), plus 5 alternatives | Every index measures exposure, not displacement. The empirical link from exposure to job loss is weak in aggregate and appears only for automating uses or for young workers. | **Defensible as an allocation ranking, not as a probability; needs that wording** | Keep the min-shift allocation. State the distinction. Add an automation-weighted sensitivity when feasible. **Fix the paper's "DfE SOC2020" wording: DfE used SOC 2010.** |
| 5 | Macro feedback | none | MPC 0.64 out of negative shocks against 0.14 out of positive shocks (Bunn et al. 2018). OBR tax multiplier about 0.3 in year 0 [secondary]. | Out of scope | Footnote only (section 5). |

---

## 1. Where the saved wage bill goes (the closed account)

### 1a. Corporation tax, 25%: aligned

- **HMRC rates.** GOV.UK "Corporation Tax rates and reliefs" [read, 2026-12-09]:
  - main rate 25% for profits above £250,000;
  - small profits rate 19% for profits of £50,000 or less;
  - marginal relief in between;
  - thresholds divided among associated companies.
- **Who pays the main rate.** HMRC *Corporation Tax statistics 2026*, commentary [read through a page summary that quoted the text]:
  - Section 5: "CT chargeable at the 25% main rate increased by 42%, from £54.6 billion to £77.5 billion".
  - Total CT liabilities were £87.9bn in 2024-25, so about 88% of liabilities are charged at the main rate.
  - Main-rate companies are 13% of companies with a CT liability.
  - Section 6: 7,670 companies with liabilities above £1m paid 60% of liabilities.
- **Effective rates.** The OECD Corporate Tax Statistics effective-rate chapter returned HTTP 403, so no UK EATR is cited here.
  - For a marginal profit on labour-saving AI, the statutory 25% is the right marginal rate. The AI inputs are either operating costs, which are fully deductible, or plant, which qualifies for full expensing.
  - A lower effective rate would come only from profit shifting. That is out of scope; state it as a limitation.
- **Verdict.** Aligned.

### 1b. Payout 0.5: defensible, needs citation and sensitivity

- **The repo's range.** It already holds the only primary-data range: the constructed PNFC payout (RVFT − ROAZ)/(FACU − RPLA), 0.36–0.82 over 2015–2025, median 0.63 (`closure.md`, `closure.py`).
- **No published UK payout ratio was found.** Others checked:
  - Bank of England work is old: Lomax (1990), a discussion paper on ICC dividend payments.
  - A fund manager's commentary gives a UK-listed payout ratio that fell from 62% (2019) to 47% (2024), with buybacks rising [secondary; the Janus Henderson page returned 403]. Do not cite it without the primary data.
- **Dividend smoothing.**
  - Lintner (1956, *AER* 46(2), 97–113) is the standard reference: firms move only partially towards a target payout each year [secondary: the model structure was confirmed; the 0.5 target and 0.3 speed of adjustment often attributed to Lintner are **unverified**].
  - Implication: the year-one marginal payout of a profit windfall is below the long-run target, so 0.5 overstates UK-household dividends in years 1–2. Retained profit raises share values, but households do not realise that in the simulation year.
- **Verdict.** Keep 0.5 as the long-run value. Run the median 0.63 and the minimum 0.36, plus a lagged-payout sensitivity (for example payout_t = 0.5 × min(1, (t+1)/3)), labelled a choice.

### 1c. UK-household share `s` = 0.5: misaligned as central

- **ONS ownership.** *Ownership of UK quoted shares: 2024*, Table 8, released 29 January 2026 [read by the item E session; values in `ownership_ons_quoted_2024.csv`]:
  - rest of world 58.8%;
  - other financial institutions 12.4%;
  - individuals 11.6%;
  - unit trusts 8.2%;
  - pension funds 1.6%;
  - insurers 1.2%.
- **Why 0.5 is not a quoted-share figure.** All UK sectors together hold 41.2%. Households reach about 20% of quoted shares even if they own all unit and investment trusts (11.6 + 8.2 + 0.7). Some of the individuals' holdings sit in ISAs, whose dividends are untaxed.
- **The only argument for 0.5 is owner-managed unquoted companies.** But labour-saving AI adoption is likely concentrated in larger firms [unverified; the ONS BICS adoption-by-size tables were not checked], which pushes `s` towards the quoted-share figure.
- **Pension funds.** Direct holdings are small (1.6%). Pension returns are not taxable current income, so the closure is right to exclude them from `s`.
- **Verdict.** Central `s` = 0.25 [choice]: between direct household holdings (0.116) and a ceiling of about 0.2–0.4 once unquoted firms are included. Range 0.1–0.5, with 0.5 labelled "owner-managed upper bound". `closure.md` already treats the sensitivity as one-sided; this recommendation moves the centre.

### 1d and 3b. phi = 1 (no cost of the replacing AI): misaligned

- **Acemoglu (2025).** "The simple macroeconomics of AI", *Economic Policy* 40(121), 13–58; read in the May 2024 MIT working-paper version [read; the page numbers below are PDF page indices, not printed pages]:
  - PDF p. 15: "If the main impact of AI on productivity is via automation, then πL(z)'s are cost savings as capital is substituted for labor. These should not be huge. In the case of robots, expert reports put cost savings at about 30% of labor costs (see Acemoglu and Restrepo, 2020a), though there are reasons to expect that cost savings from AI could be smaller than this".
  - PDF pp. 15–16: Noy & Zhang and Brynjolfsson et al. "suggest numbers in the same ballpark—about 27% of labor costs. Although it is not clear whether these come from extensive-margin automation or task complementarities, this distinction is less important for the productivity effects".
  - PDF p. 5: of exposed tasks, "23% can be profitably performed by AI" (from Svanberg et al. 2024, computer vision).
- **What this does and does not support.**
  - Only the robot figure is a substitution cost saving: replacing labour saves about 30% of its cost, so the capital substitute costs about 70%.
  - The 27% for AI is a productivity gain on tasks that workers still do. It does not measure the cost of AI that replaces a worker.
  - Acemoglu expects AI's cost savings to be "smaller than" robots'. That points to κ at or below 0.3, but it is an analogy, not an estimate.
  - No direct estimate of the cost of AI that replaces a worker was found.
- **What the closure assumes instead.** With phi = 1 the whole saved wage bill becomes rent. Under closure (a) that produces £107bn of profit in year 10 (2036 nominal; `plan_hazard_closures_summary.json`).
  - That is about 40% of 2025 PNFC net operating surplus (£265.5bn, FACU, 2025 nominal). The comparison mixes price years; with nominal growth it would be closer to 30%.
  - Either way, it is implausible for 7% displacement.
- **Recommendation.** Introduce κ, the net cost-saving share of the gross displaced labour cost: central **0.3** [choice, anchored on the robot analogy], range 0.15–1.
  - κ = 1 reproduces today's phi = 1 corner and stays as a bound.
  - The leakage (1 − κ) goes to AI and capital suppliers. A large but unknown part of that is overseas, and some is UK profit; state this.
  - Item 2's verdict depends on κ (section 2.4).
  - Apply κ to the gross saving *before* the survivor uplift. In the current code, phi applies after the uplift to the post-pass-through net saving, which makes leakage a residual, not a cost.

### 1e. Corporation tax incidence on wages (memo): aligned

| Study | Estimate | Tag | OpenAlex cites |
|---|---|---|---|
| Fuest, Peichl & Siegloch (2018), *AER* 108(2), 393–418, doi 10.1257/aer.20130570 | "workers bear about one-half of the total tax burden" | [abstract] | 583 |
| Suárez Serrato & Zidar (2016), *AER* 106(9), 2582–2624, doi 10.1257/aer.20141702 | "firm owners bear roughly 40 percent of the incidence, while workers and landowners bear 30-35 percent and 25-30 percent" | [abstract] | 577 |
| Arulampalam, Devereux & Maffini (2012), *EER* 56(6), 1038–1054 | 49 cents per $1 of tax, long run | [read by the item E session in the IZA working-paper revision] | 284 |

The closure keeps wage shifting as a memo line, which avoids double counting with the survivor uplift. That is correct. The same literature is direct evidence for item 2: **workers bear 30–50% of a change in corporate rents caused by tax.**

---

## 2. Survivor pay uplift: pass-through of firm savings to remaining workers

### 2.1 What the model currently implies, in £ per £

The quantities below are backed out from `dynamics_results/run_path/plan_hazard_closures_summary.json`. U is the survivor uplift, the same under round 4 and (a). S is round 4's current-year saving. S^a is the cumulative displaced labour cost (pay, employer NI and employer pension).

The method uses (b)'s rule: u^b/u = λS/U when the constraint binds, so U = λ·P₄/(r − λ), where P₄ is round-4 profit and r = u^b/u. This reproduces the pilot's U: £3.18bn (2027) and £6.45bn (2028).

| Linear path, default inactive share | 2027 | 2028 | 2029 | 2032 | 2036 |
|---|---|---|---|---|---|
| U (round 4 and (a)), £bn | 3.18 | 6.45 | 9.79 | 20.68 | 33.02 |
| S (round 4), £bn | 6.88 | 10.73 | 13.85 | 21.46 | 27.70 |
| S^a (cumulative), £bn | 12.26 | 25.09 | 38.62 | 84.16 | 140.27 |
| **U/S** (round-4 closure) | 0.46 | 0.60 | 0.71 | 0.96 | **1.19** |
| **U/S^a** (round-4 uplift rule on the (a) base) | 0.26 | 0.257 | 0.254 | 0.246 | **0.235** |
| **U^b/S^a** (closure (b)) | 0.236 | 0.18 | 0.15 | 0.107 | **0.083** |

At inactive share 0, U^b/S^a falls to 0.078 by 2036. On the logistic path it falls to 0.055–0.057.

**What the table shows.**
- **The round-4 rule.** It phases u_t = 2.6% × C_t/7%, so the uplift grows with cumulative displaced pay. That is the same as passing a **constant 24–26% of the firms' cumulative gross labour-cost saving** to survivors.
- **The round-4 closure.** It goes negative only because it measures the saving as the *displaced workers'* current lost pay, which stops counting a worker once they are re-employed elsewhere. The displacing firm keeps saving that pay; the re-employing firm pays the wage and gets the output. Closure (a)'s base, cumulative displaced labour cost, is the right measure of the *firms'* saving.
- **Closure (b).** It uses a rent-sharing form (uplift = λ × net saving) on the worker-side base S_t. Its implied pass-through therefore falls by a factor of three over ten years. No study supports that decline; it is an artefact of the base.

### 2.2 Where the 2.6% comes from

ESRI report JR16 (Doorley, O'Connor, O'Shea & Tuda, April 2026), read in the PDF [read]. Briggs & Kodnani (2023, Goldman Sachs) was not opened, so the description of their figure below is ESRI's.
- PDF p. 11: Briggs & Kodnani (2023) estimate that "those remaining employed could see a wage increase of 2.6 percentage points (pp)".
- PDF p. 18: "We also use the 2.6 pp growth in annual worker productivity suggested by the authors, which is the median wage change estimate for a number of studies that they survey. This scenario could be considered an upper bound … the wage increase is higher than that estimated by McKinsey (2025) (0.35%)."

So the 2.6% is a **productivity-driven wage gain**, labelled an upper bound by the source. It is not a share of saved wages. Paper A uses it as a scenario input. In the dynamics closure it is booked as a cost against the saving, with no offsetting output from the more productive survivors. That is a second inconsistency.
- **If the uplift is rent sharing,** it should be tied to the firms' net gain.
- **If it is productivity pass-through,** the survivors' extra output should be on the firms' revenue side.

**Plausibility check of 2.6% as pass-through.**
- With the US firm-level pass-through of value added to incumbents' earnings of 0.13 (Lamadon, Mogstad & Setzler 2022, below), a 2.6% wage rise needs about a 20% rise in value added per survivor.
- With Humlum & Vestergaard's 3–7% pass-through it needs far more.
- Both are an order of magnitude above observed AI productivity effects at scale: 2.8% time savings (Humlum & Vestergaard), and at most 0.66% TFP over 10 years (Acemoglu).

### 2.3 Evidence on pass-through to incumbent workers

**Firm rent-sharing (£ of surplus or % of value added):**

| Study | Estimate | Unit | Tag | OpenAlex |
|---|---|---|---|---|
| Kline, Petkova, Williams & Zidar (2019), "Who profits from patents?", *QJE* 134(3), 1343–1404 | "workers capture roughly 30 cents of every dollar of patent-induced surplus" (abstract); IV π = 0.29, weak-IV-robust 90% CI [0.10, 0.57] (PDF p. 47); stayers "roughly 61 cents … elasticity of 0.56", or 48 cents excluding inventors (p. 6); value-added pass-through coefficient 0.23 (p. 49) | £ per £ of surplus | [read] | 484 |
| Card, Cardoso, Heining & Kline (2018), *JOLE* 36(S1), S13–S70 | Studies using matched data find "elasticities in the range of 0.05–0.15" | wage elasticity to value added per worker | [read] | 1,292 |
| Lamadon, Mogstad & Setzler (2022), *AER* 112(1), 169–212 | Firm-level pass-through 0.13 (a 10% permanent value-added rise gives +1.3% incumbent earnings); market-level 0.18; workers' share of rents 49% (a level, not marginal) | elasticity | [read, NSF PAR accepted version, PDF p. 26 and Table 3] | n/a |
| Van Reenen (1996), *QJE* 111(1), 195–226 (UK firms) | Elasticity of average wages to quasi-rents 0.29 (Table III), which is about 0.58 in value-added terms using CCHK's doubling rule | elasticity | [read as quoted by KPWZ p. 49; original not opened] | — |
| Bell, Bukowski & Machin (2024), "The decline in rent sharing", *JOLE* 42(3), 683–716 (UK top-300 listed firms) | Whole sample 0.15; long-run elasticity falls "from 0.26 between 1983 and 1999 to 0.09 from 2000 to 2016" | elasticity to value added | [read, LSE accepted version PDF p. 4 (introduction) and PDF p. 22 (0.264, column 5)] | — |

**AI- and automation-specific evidence:**

| Study | Estimate | Tag | OpenAlex |
|---|---|---|---|
| Humlum & Vestergaard (2025), "Large language models, small labor market effects", BFI WP 2025-56 / NBER w33777 | Precise zeros on earnings and hours: CIs rule out effects above 1% (pooled) and 2% (dynamic). "only 3–7% of workers' productivity gains are passed through to higher earnings" (PDF pp. 5–6). Average time savings 2.8% | [read] | 166 (SSRN) |
| Brynjolfsson, Li & Raymond (2025), *QJE* 140(2), 889–942 | +14% issues resolved per hour; +34% for novices | [secondary] | 2,888 |
| Noy & Zhang (2023), *Science* 381(6654) | Time −40%, quality +18% | [secondary] | 4,288 |
| Dell'Acqua et al. (2023 WP; *Organization Science* 2026) | 12.2% more tasks, 25.1% faster, >40% quality (WP); about 30% quality (published) | [secondary] | 1,778 |
| Acemoglu, Autor, Hazell & Restrepo (2022), *JOLE* 40(S1) | AI-exposed establishments cut non-AI hiring; aggregate employment and wage effects "too small to be detectable" | [secondary] | — |
| Aghion, Antonin, Bunel & Jaravel (2020), OFCE WP 01/2020 | Automation elasticities: employment 0.28, profits 0.78, prices −0.05, sales 0.37. The 2023 INSEE version says wages are unchanged [secondary for 2023] | [read, abstract p. 3] | — |
| Acemoglu & Restrepo (2020), *JPE* 128(6) | One more robot per thousand workers: employment-to-population −0.2pp, wages −0.42% | [secondary] | — |
| Acemoglu & Restrepo (2022), *Econometrica* 90(5) | 50–70% of 1980–2016 US wage-structure changes are due to automation displacement | [secondary] | 1,345 |
| Acemoglu & Restrepo (2019), *JEP* 33(2) | Displacement vs reinstatement framework | [secondary] | 4,460 |

The task-based theory (Acemoglu & Restrepo 2018 *AER*, 2019 *JEP*) says survivor wages rise only if the productivity and reinstatement effects outweigh displacement. The robot and AI evidence finds survivor or local wage effects of about zero or negative in the short run. The uplift therefore should not be large, and its sign is uncertain. Concentrating it on high-θ occupations matches KPWZ's finding that gains go to the top half and to incumbents.

### 2.4 Recommended elasticity and closure

**Units.**
- ρ is the £ share of the firms' *net* rent that is passed to survivors.
- The literature reports either a £-per-£ figure, or an elasticity ε of pay to value added per worker. The elasticity converts as ρ ≈ ε × (W/VA). With a UK labour share of value added of about 0.6, ε = 0.05–0.15 (CCHK) gives ρ ≈ 0.03–0.09, and BBM's post-2000 UK figure of 0.09 gives ρ ≈ 0.05.
- KPWZ's instrumented £0.29 per £ corresponds to an elasticity of 0.35–0.47, which they note is above most of the literature (PDF p. 6).
- Corporate-tax incidence on workers (0.30–0.50) also includes general-equilibrium channels, so it is an upper reference.
- Humlum & Vestergaard's 3–7% of productivity gains is the AI-specific low end.

**Recommendation.**
- ρ = **0.15** of net rent [choice, between the elasticity-based 0.03–0.09 and KPWZ's 0.29]. Range **0.05–0.30**, with ρ = 0 as an extra sensitivity given the AI nulls.
- The "minor elasticity" the author asked for is the floor ρ = 0.05 (ε ≈ 0.08).
- Gross pass-through is ρκ: 0.045 at κ = 0.3, with a range of 0.015–0.09. At κ = 1 it is 0.15, with a range of 0.05–0.30.

**The verdict depends on κ.**

| | U / S^a (gross) | Implied ρ at κ = 1 | Implied ρ at κ = 0.3 | Inside 0.05–0.30? |
|---|---|---|---|---|
| Round 4 / (a), every year | 0.235–0.26 | 0.24–0.26 | 0.78–0.87 | only at κ = 1, near the top |
| (b), 2027 | 0.236 | 0.24 | 0.79 | only at κ = 1 |
| (b), 2031 | 0.12 | 0.12 | 0.39 | at κ = 1; above at κ = 0.3 |
| (b), 2036 | 0.08 | 0.08 | 0.28 | yes, for either κ |
| Recommended (c) | 0.045 (κ = 0.3) / 0.15 (κ = 1) | 0.15 | 0.15 | yes |

**Recommended closure.** Call it "(c)": (a)'s base, (b)'s form, AI costs netted.

```
S^a_t   = Σ w_i P_i(t) L_i                         # cumulative displaced labour cost (closure a)
R_t     = κ S^a_t                                  # net rent after AI/capital input cost (κ = 0.3; bound 1)
U_t     = ρ R_t   (ρ = 0.15; 0.05–0.30)            # survivor uplift, allocated by θ as now
Price_t = π_t (R_t − U_t)   (π phased 0 → 0.3)     # price pass-through
P_t     = (1 − π_t)(R_t − U_t)                     # taxable profit → CT 25%, payout 0.5, s = 0.25
Leakage = (1 − κ) S^a_t                            # AI/capital suppliers (partly overseas)
```

**Magnitudes on the linear path, default inactive share** (£bn, nominal). The survivor wage bill (×1.15) is about £1,220–1,270bn.

| | 2027 | 2028 | 2036 | 2036 uplift as % of survivor wage bill |
|---|---|---|---|---|
| Round 4 / (a) U | 3.18 | 6.45 | 33.0 | 2.6% |
| (b) U | 2.90 | 4.52 | 11.7 | about 0.9% |
| (c), κ = 0.3, ρ = 0.15 | 0.55 | 1.13 | 6.3 | about 0.5% |
| (c), κ = 1, ρ = 0.15 | 1.84 | 3.76 | 21.0 | about 1.7% |

Profit in 2036 under (c) with π = 0.3:
- at κ = 0.3: 0.7 × (42.1 − 6.3) ≈ £25bn, about 9% of 2025 PNFC net operating surplus (different price years);
- at κ = 1: about £83bn;
- for comparison, (a) gives £107bn and (b) gives £16bn.

**Answer to "round 4's cumulative rule or (b)?"**
- **Round 4's cumulative link is right in form.** Rent sharing should scale with the stock of savings, so the uplift should keep growing with cumulative displaced pay, which answers the open Fable question. But round 4's rate (about 0.25 of gross) is defensible only if AI inputs cost nothing (κ = 1), and even then it sits at the top of the evidence.
- **Closure (b) has the right functional form** (uplift as a share of the net saving) **on the wrong base.** Its implied pass-through falls from 0.24 to 0.06–0.08 of gross for no economic reason. Its later-year levels fall inside the evidence range: from about year 5 at κ = 1, and only by year 10 at κ = 0.3.
- **Among the three pre-registered closures,** (b) is the better-supported central for the later years, and round 4/(a) is the upper bound on the survivor uplift. Disclose (b)'s declining pass-through.
- **Preferred:** pre-register (c) with ρ = 0.15 and κ = 0.3, and report κ = 1 as the bound.
- **(b)'s λ:** if (b) is kept, λ should be computed on the dynamics actually used (0.42), because its job is to pin year-1 U/S under those dynamics. The question is moot under (c).

---

## 3. Price pass-through (currently 0)

| Study | Finding | Tag | OpenAlex |
|---|---|---|---|
| Harasztosi & Lindner (2019), *AER* 109(8), 2693–2727 | "Around 75 percent of the minimum wage increase was paid by consumers and 25 percent by firm owners" | [abstract] | 480 |
| Renkin, Montialoux & Siegenthaler (2022), *REStat* 104(5), 890–908 | Minimum-wage elasticity of grocery prices about 0.02, consistent with full pass-through of the cost increase | [secondary] | — |
| MaCurdy (2015), *JPE* 123(2), 497–545 | Models the 1996 US minimum-wage rise as paid through prices; regressive | [secondary; the full-pass-through assumption is unverified in the text] | — |
| Aghion, Antonin, Bunel & Jaravel (2020) | Automation leads to "higher profits, lower consumer prices"; price elasticity −0.05 against profits 0.78; firms "pass through some of the productivity gains to consumers" | [read, abstract] | — |
| Graetz & Michaels (2018), *REStat* 100(5), 753–768 | Robots raised labour productivity growth by about 0.37pp a year and lowered output prices | [secondary, abstract] | — |
| Peltzman (2000), *JPE* 108(3), 466–502 | Output prices respond faster to cost increases than to decreases, in more than two-thirds of markets | [secondary] | — |
| Weyl & Fabinger (2013), *JPE* | Pass-through depends on competition and demand curvature; it is full under perfect competition with constant marginal cost | [unverified, standard theory] | — |

**Reading the evidence.**
- Pass-through of *cost increases* to consumers is large, 75–100%.
- Automation lowers prices, but most of the gain goes to profits in the short run (Aghion et al.'s elasticities).
- Cost *decreases* pass through more slowly (Peltzman).

π = 0 is therefore an extreme corner: it maximises CT and dividends.

**Recommendation.**
- Central π = 0.3 of the post-uplift net rent, phased 0 → 0.3 over years 1–5. The 0.3 is a choice anchored between the asymmetric-pass-through evidence and the 75% for increases.
- Sensitivity 0 and 0.75. Keep the repo's corner π = 1 only as a bound.
- Price cuts raise all households' real incomes, partly UK and partly overseas buyers. The wave-3 real-income table (PLAN item J) is where this belongs; until then, report the CT and dividend loss that π implies.

---

## 4. Exposure indices

| Index | Source | What it measures | Exposure or displacement? | OpenAlex cites |
|---|---|---|---|---|
| C-AIOE (default) | Felten AIOE × Pizzinelli et al. (2023), "Labor market exposure to AI: cross-country differences and distributional implications", IMF Working Paper, doi 10.5089/9798400254802.001 | AIOE scaled by a complementarity index θ built from O*NET work context and job zones | Exposure adjusted for complementarity; still not a displacement probability | 223 |
| AIOE | Felten, Raj & Seamans (2021), *SMJ* 42(12), 2195–2217 | Links 10 AI applications to 52 O*NET abilities | Exposure; does not separate substitution from complementarity (hence the Pizzinelli θ adjustment in C-AIOE) | 1,041 |
| LM-AIOE | Felten, Raj & Seamans (2023), arXiv 2303.01157 / SSRN 4375268 | AIOE restricted to language modelling | Exposure. DfE's `dsit_llm` is the UK SOC 2010 implementation (indices.md) | 387 |
| GPT β | Eloundou, Manning, Mishkin & Rock (2024), *Science* 384(6702) | Task-level LLM exposure (human and GPT-4 raters); 80% of US workers have ≥10% of tasks exposed, 19% have ≥50% | Exposure. "We do not make predictions about the development or adoption timeline" [abstract] | 2,791 |
| DfE AIOE and LLM | DfE Unit for Future Skills (2023), *The impact of AI on UK jobs and training*, 28 November 2023 | Felten method on UK SOC 2010 with O*NET | Exposure | no DOI |
| ILO refined | Gmyrek et al. (2025), ILO WP 140, doi 10.54394/HETP0387 | GPT-scored and expert-validated ISCO-08 task scores, with gradients. "one in four workers are in an occupation with some GenAI exposure"; 3.3% are in the highest category; "transformation of jobs is the most likely impact" [read, ILO page] | Exposure (gradients flag automation potential) | 272 (2023 WP96: 422) |
| Anthropic Economic Index | Handa et al. (2025), arXiv 2503.04761; Massenkoff & McCrory (2026) `observed_exposure` | Observed Claude usage by task. "57% of usage suggests augmentation" against 43% automation [abstract] | Usage. The 2026 measure weights automated use fully and augmentative use by half, the closest to a displacement-risk proxy | 369 |
| Microsoft "Working with AI" | Tomlinson, Jaffe, Wang, Counts & Suri (2025), arXiv 2507.07935 | AI applicability from 200k Bing Copilot conversations | Applicability; distinguishes "assist" from "perform"; no displacement claim | 165 |

**Is it defensible to use exposure as the displacement allocation?**
- In this model the aggregate rate is a scenario (7%, or 0.7% a year). The index only allocates the quota across major groups (quota ∝ employment × min-shifted C-AIOE). That use, as a *ranking*, is defensible.
- Calling the index a displacement *probability* is not. Every source above disclaims that reading. The empirical exposure-to-employment link is weak:
  - no aggregate effects (Acemoglu, Autor, Hazell & Restrepo 2022);
  - precise nulls in Denmark (Humlum & Vestergaard 2025);
  - effects concentrated among workers aged 22–25 and "in occupations where AI is more likely to automate, rather than augment" (Brynjolfsson, Chandar & Chen 2025, about 13% relative decline; 19% in the August 2026 revision) [secondary].
- **Recommendation.**
  - Describe the index as an "allocation key based on exposure, adjusted for complementarity".
  - The θ adjustment in C-AIOE is the right direction.
  - The best-supported robustness check is an automation-weighted index (Anthropic `observed_exposure`, or the ILO gradient 3–4 share). `indices.md` records it as blocked by the BLS ISCO–SOC crosswalk format.
  - The 20-draw results show poverty and Gini barely move across six indices; cost moves (ILO −£1.7bn, t = −2.9). That is a useful robustness statement.

**DfE SOC version (verified).**
- DfE report, PDF p. 7 [read]: "O*NET data is mapped to the UK using a crosswalk between O*NET occupations and SOC 2010", and "SOC 2010 was used instead of SOC 2020 to align with information on training pathways and due to known issues with SOC 2020".
- The Annex 1 workbook header also reads "ONS SOC 2010 classification" [read].
- Paper A's methodology wording, "the UK SOC2020 mapping published with" DfE (2023), is **wrong**. DfE publishes SOC 2010 scores; the SOC 2020 values are PolicyEngine's own chain (populace#325).
- Suggested text: "DfE (2023) publish AIOE scores on SOC 2010; I map them to SOC 2020 with [crosswalk]."

---

## 5. Macro feedback (footnote only)

- **Consumption response.** Bunn, Le Roux, Reinold & Surico (2018), *JME* 96, 1–15, PDF p. 8 [read]: "The mean MPC across the four waves of the survey was 0.64 for a negative shock, and 0.14 for a positive shock."
  - Displaced workers' income losses are negative shocks with high MPC.
  - Survivor uplifts and UK dividends are positive shocks with low MPC.
  - 58.8% of quoted-share payouts and most AI-input leakage go overseas.
  - So the first-round demand effect is contractionary even when household income nets to zero.
- **Illustrative magnitude.** The OBR's tax and welfare multiplier is about 0.3 in year 0, falling to 0 by year 5 [secondary: the OBR FOI response and the dynamic-scoring paper returned 403]. Each £1bn of net household income loss would cost about £0.3bn of GDP in year 1.
- **Medium term.** Acemoglu (2025, p. 5) puts AI's GDP gain at 0.93–1.16% over 10 years, which bounds the offsetting supply-side effect.
- Both belong in OG-UK (Paper B).

---

## 6. Top three issues

1. **The survivor uplift is high and on an inconsistent base; the verdict depends on the cost of AI inputs (κ).**
   - Round 4 passes a constant 24–26% of the *gross* cumulative labour-cost saving to survivors.
   - The 2.6% comes from a productivity scenario that its source calls an upper bound (ESRI JR16 PDF p. 18).
   - Rent-sharing evidence, converted to £ per £ of net rent: about 0.03–0.09 from elasticities (CCHK 0.05–0.15; BBM UK 0.09 after 2000); 0.29 from KPWZ's IV; AI-specific pass-through of 3–7% (Humlum & Vestergaard). This supports ρ ≈ 0.15 (range 0.05–0.30).
   - Round 4 fits only if AI inputs cost nothing (κ = 1), and then at the top of the range. At κ = 0.3 it implies workers get about 0.85 of the rent.
   - Closure (b) has the right form (a share of the net saving), but its base makes the pass-through decay from 0.24 to 0.08 of gross.
   - Recommended: closure (c), U = ρκS^a, with ρ = 0.15 and κ = 0.3. That is about 0.5% of the survivor wage bill by year 10, against round 4's 2.6%; with the κ = 1 bound it is 1.7%.
2. **phi = 1 and π = 0 make the closure an upper corner.**
   - With no AI input cost and no price pass-through, closure (a)'s year-10 profit is £107bn (2036 nominal), about 30–40% of PNFC net operating surplus.
   - Use κ = 0.3 [a choice, from the robot analogy; no direct AI estimate exists] and π phased to 0.3, with the sensitivities above.
3. **`s` = 0.5 sits at the top of its range, and the paper misstates the DfE SOC version.**
   - Move the central `s` to 0.25 [choice] (ONS: 58.8% overseas, 11.6% individuals).
   - Correct "DfE SOC2020" to SOC 2010 (DfE PDF p. 7).

## 7. Unverified items to check before citing

- Lintner's 0.5 target payout and 0.3 adjustment speed.
- The Janus Henderson payout ratios (62% to 47%).
- MaCurdy's full-pass-through assumption in the text.
- Renkin et al.'s 0.02 elasticity (seminar page only).
- The OBR multiplier values (403).
- The Brynjolfsson et al. 2025, Dell'Acqua and Graetz–Michaels figures (search summaries).
- Van Reenen 1996 Table III (read only as quoted in KPWZ).
- AI adoption concentrated in large UK firms (ONS BICS not checked).
- OECD UK EATR (403).
- Google Scholar counts (not retrievable; OpenAlex used).

## Sources

- KPWZ (2019): https://eml.berkeley.edu/~pkline/papers/KPWZ_QJE_2019.pdf
- Humlum & Vestergaard (2025): https://bfi.uchicago.edu/wp-content/uploads/2025/04/BFI_WP_2025-56-3.pdf ; https://www.nber.org/papers/w33777
- Acemoglu (2024/2025): https://economics.mit.edu/sites/default/files/2024-05/The%20Simple%20Macroeconomics%20of%20AI.pdf
- Card, Cardoso, Heining & Kline (2018): https://eml.berkeley.edu/~pkline/papers/CCHK-JOLE.pdf
- Lamadon, Mogstad & Setzler (2022): https://par.nsf.gov/servlets/purl/10380588
- Bell, Bukowski & Machin (2024): https://researchonline.lse.ac.uk/id/eprint/119448
- Fuest, Peichl & Siegloch (2018): https://www.aeaweb.org/articles?id=10.1257/aer.20130570
- Suárez Serrato & Zidar (2016): https://www.aeaweb.org/articles?id=10.1257/aer.20141702
- Harasztosi & Lindner (2019): https://www.aeaweb.org/articles?id=10.1257/aer.20171445
- Aghion et al. (2020): https://www.ofce.sciences-po.fr/pdf/dtravail/OFCEWP2020-01.pdf
- Graetz & Michaels (2018): https://econpapers.repec.org/RePEc:tpr:restat:v:100:y:2018:i:5:p:753-768
- Peltzman (2000): https://www.journals.uchicago.edu/doi/10.1086/262126
- Renkin et al. (2022): https://ideas.repec.org/a/tpr/restat/v104y2022i5p890-908.html
- ESRI JR16 (2026): https://www.esri.ie/system/files/publications/JR16_0.pdf
- HMRC CT rates: https://www.gov.uk/corporation-tax-rates ; CT statistics 2026: https://www.gov.uk/government/statistics/corporation-tax-statistics-2026/corporation-tax-statistics-commentary-2026
- DfE (2023): https://www.gov.uk/government/publications/the-impact-of-ai-on-uk-jobs-and-training
- ILO WP140: https://www.ilo.org/publications/generative-ai-and-jobs-refined-global-index-occupational-exposure
- Eloundou et al.: https://arxiv.org/abs/2303.10130 ; Handa et al.: https://arxiv.org/abs/2503.04761 ; Tomlinson et al.: https://arxiv.org/abs/2507.07935
- Brynjolfsson, Chandar & Chen: https://digitaleconomy.stanford.edu/publications/canaries-in-the-coal-mine
- Acemoglu, Autor, Hazell & Restrepo (2022): https://www.nber.org/papers/w28257 ; Acemoglu & Restrepo (2020) JPE: https://dspace.mit.edu/handle/1721.1/130324
- Bunn et al. (2018): https://lbsresearch.london.edu/id/eprint/926/1/Consumption_response_JME.pdf
- OpenAlex API: https://api.openalex.org
