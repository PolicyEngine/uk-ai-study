# Item F: multi-year benefit take-up

Code: `uk_ai_study/dynamics/takeup.py`. Tests: `tests/dynamics/test_dyn_takeup.py`. Issue #34.

## What it does

`claim_probability(entitlement, months_out, base_flag, *, q, elasticity, ref_entitlement, prior)` returns,
for each displaced benefit unit, the probability that it claims Universal Credit (UC) this year:

- 0 where the unit is not entitled;
- 1 where its baseline `would_claim_uc` flag is True and it is entitled;
- q' where the flag is False and it is entitled (graded by entitlement only in the sensitivity).

Units and conventions for the engine (item B):

- `entitlement` is annual pounds of UC the unit would get if it claimed. Only its sign matters at defaults.
- `months_out` is cumulative months out of work since displacement, on the spell clock. It is not the months
  out in the current calendar year.
- `base_flag` is the baseline flag.
- `prior` is last year's probability for the same units.

`jsa_months(spell_start_month, months_out_this_year)` gives the months of new-style JSA paid in a year.

### Assumptions

- **A nested decision that persists once made.** A claim persists while the unit is entitled
  (`carry_forward`: max(prior, current) where entitled, 0 where not). This is the nested-claimant reading:
  each unit has a fixed latent cost of claiming, so anyone who would claim at a lower q' also claims at a
  higher one. A unit that loses entitlement and regains it makes a fresh decision at the current q'. At
  defaults q' does not change across years, so persistence is the identity, as tested. With the gradient on,
  an entitled non-claimant can still start claiming later if its entitlement rises.
- **For item B: one persistent draw per unit across years.** At defaults, the claim mode is drawn once per
  unit and kept in later years. It is not an independent claim/flag mix each year. This matters for any
  statistic that spans several years.
- **Take-up does not depend on spell length at defaults.** Round 4 scores every spell length, including
  immediate re-employment, under the same claim/flag mode mix (`statesim/results.py`). Claim mode sets
  `would_claim_uc` for every displaced benefit unit, including in the re-employed run.
- **No logistic on baseline flags.** Every source we checked shows the flag is a data-build artefact (next
  section). A model fitted to it would recover the seed, not behaviour.
- **Why r = 0.88 is still usable.** The data build draws flags so that units reporting UC receipt claim. Among
  existing unemployed units, many report receipt, so the flag carries survey information. Among the newly
  displaced, who report no receipt in the baseline, it sits near the seed (r0 = 0.53).

## Verified sources

| Item | Value | Source (verified 8 Dec 2026) |
|---|---|---|
| Round-4 measured take-up r | 0.8808 | [repo] `results/takeup/takeup_runs.json`, `existing_unemployed.flag_true_share_entitled`; `docs/referee/phase2-calibration.md` "Take-up target" |
| Survey-flag take-up of entitled displaced r0 | 0.53 | [repo] `results/takeup/takeup_runs.json` `diagnostics.obr.flag_true_share_entitled_after` = 0.5303 (central run 0.5290); `docs/referee/phase2-calibration.md` |
| q' = (r − r0)/(1 − r0) | 0.746, rounded to 0.75 | [repo] `statesim/engine.py` `TAKEUP_Q`, imported, not retyped |
| `would_claim_uc` is a stochastic input | no formula; default True | [repo] policyengine-uk 2.174.1, `variables/gov/dwp/universal_credit/would_claim_uc.py`: "Generated stochastically in the dataset using take-up rates" |
| UC seed rate 0.55 | 0.55, no cited source | [web] PolicyEngine/policyengine-uk `docs/book/assumptions/takeup-analysis-plan.md` (commit 267e4a6, 24 Nov 2026), "Why this matters". It says the seed is applied to every benefit unit and then anchored on reported receipt. The page also cites 74.9% of entitled benefit units "in 2026" receiving UC against the 55% seed. That figure comes from an external gist run on policyengine-uk 2.53.1, by a method no longer on main, and has not been independently verified |
| DWP caseload take-up, UC (or equivalent), FYE 2025 | 72% | [web] DWP, *Income-related benefits: estimates of take-up, financial year ending 2025*, Section 6, Figure 14, Table UC1. Great Britain, private households. Official Statistics in Development; page updated 28 Oct 2026 |
| DWP expenditure take-up, same | 87% | [web] same release, Section 6, Figure 17, Table UC2 |
| DWP by family type (caseload / expenditure) | singles without children 66% / 82%; couples without children 55% / 74%; singles with children 94% / 97%; couples with children 60% / 78% | [web] same release, Tables UC3 and UC4 |
| Take-up elasticity w.r.t. benefits | 0.46 to 0.78 | [web] Anderson, P. M. and Meyer, B. D. (1994), "Unemployment Insurance Benefits and Takeup Rates", NBER WP 4787, abstract: "The estimates imply elasticities of the takeup rate with respect to benefits of about 0.46 to 0.78." Published as "Unemployment Insurance Takeup Rates and the After-Tax Value of Benefits", *QJE* 112(3), 913–937 (1997). The QJE abstract confirms a strong positive benefit-level effect but gives no number |
| New-style JSA rate | £95.55 (25+), £75.65 (under 25) a week, 2026-27; £92.05 / £72.90 in 2025-26. These are defaults only: item B passes the model's `gov.dwp.JSA.contrib` values for each simulation year to `jsa_weekly_rate`, as round 4 does, so JSA uprates with UC | [web] gov.uk "Proposed benefit and pension rates 2026 to 2027" (updated 16 Feb 2026); gov.uk "Jobseeker's Allowance: what you'll get". Matches policyengine-uk `gov.dwp.JSA.contrib` |
| JSA duration | up to 182 days (26 weeks) | [web] gov.uk "Jobseeker's Allowance: what you'll get" |
| JSA contribution conditions | (1) Class 1 contributions actually paid in one of the last two complete tax years on earnings ≥ 26 × LEL; (2) paid or credited earnings ≥ 50 × LEL in each of those two years | [web] Jobseekers Act 1995 s.2(2)–(3), legislation.gov.uk; gov.uk "Jobseeker's Allowance: eligibility" (claims on or after 3 Jan 2027 use 2024-25 and 2025-26) |
| JSA age | 18 to under State Pension age | [web] gov.uk "Jobseeker's Allowance: eligibility" |
| State Pension age | 66 → 67 between 2026 and 2028; 68 only from 2044–46 | [web] gov.uk "State Pension age timetable" (Pensions Act 2014) |

### Unverified items, or items needing care

- **DWP ranges.** The 72% and 87% ranges are in Figures 14 and 17 and the ODS tables, not in the page text.
  We have not retrieved them. Use the central values only.
- **QJE elasticity.** The 0.46–0.78 range is verified on the NBER working-paper abstract. The published QJE
  table values have not been checked (the article is behind a paywall).
- **The elasticity is an analogy.** It was estimated for US unemployment insurance, a contributory and
  non-means-tested benefit, in the 1980s, which is a different setting from UC. It sets the shape of a
  sensitivity, not a central value.
- **JSA contribution test.** Round 4 (`analysis/displaced_takeup_runs.py` `jsa_eligible`) tests a single
  year of baseline employment income against 50 × LEL. This proxies both statutory conditions with one year
  of data. It overstates eligibility for anyone whose earlier year fell short, and it ignores credits. It is
  kept so that round 4 is reproduced.
- **JSA age cap.** Round 4 uses age < 66. Everyone born on or after 6 March 1961 has a State Pension age of
  67, so most 66-year-olds in 2027-28 are already below it. `jsa_upper_age` therefore returns 67 from 2027-28.
  `round4=True` returns 66, to reproduce round 4. Years from 2044 raise an error, because SPA then rises
  towards 68.
- **JSA after re-displacement.** A second spell needs new contribution years. Item B never re-displaces the
  same worker, so this is not modelled.

## Defaults and ranges

| Setting | q' | Implied take-up among entitled displaced | Use |
|---|---|---|---|
| `round4` (default) | 0.75 | 0.88 | central |
| `dwp_caseload_fye2025` | 0.404 = (0.72 − 0.53)/0.47 | 0.72 | lower sensitivity |
| `flags_only` | 0 | 0.53 | lower bound (round 4 "survey take-up") |
| `full` | 1 | 1.00 | upper bound |
| entitlement gradient | q' × (E/E_ref)^ε, ε ∈ {0.46, 0.78}, capped at 1 | 0.88 at E_ref | sensitivity only; see below |

- JSA is claimed by all eligible displaced workers for the first 182 days of the spell (round 4 assumption).
  It is paid at 26 × the weekly rate when the spell lasts six months or more.
- **Why DWP 72% is a lower sensitivity, not the default.** DWP's figure covers all entitled working-age
  families, including in-work families with small awards. Entitled units with an unemployed adult take up
  more: 88% in the data. Singles without children, the closest DWP group to a displaced single worker,
  take up at 66% by caseload and 82% by expenditure.
- **The DWP setting.** Label it "displaced units take up at the all-entitled-families rate". The
  singles-without-children rate (66%, q' ≈ 0.28) is not a named setting: the displaced are not all singles
  without children, and `flags_only` already bounds below. Optionally, item B can report a DWP rate weighted
  by the displaced units' family-type mix, as a reported line, not a setting.
- **The gradient sensitivity.**
  - **Where ε applies.** ε applies to q' of unflagged units, not to the overall rate r. Anderson and Meyer's
    elasticity is of the overall take-up rate. At E_ref, this form implies an elasticity of r of
    ε × q'(1 − r0)/r ≈ 0.40 × ε, that is 0.18 to 0.31. That is below the cited 0.46–0.78. This is
    tested, but it holds only at E_ref: in the pilot about half the units sit at the cap of 1, so the sensitivity
    as a whole is not milder than the literature.
  - **Why this form.** Fable 5.2 ruled for the direct form. Applying ε to r and converting through r0 floors
    many unflagged units at q' = 0 and saturates others at 1. It also pulls mean q' to about 0.55–0.63. A
    constant elasticity estimated near 50% take-up does not extrapolate to a base of 0.88.
  - **E_ref.** Solved each year so that the weighted mean q' of unflagged entitled displaced units equals q'
    (0.75). The number of claims then stays the same and the larger awards are claimed first (Fable 5.2
    ruling, 11 December 2026). Read it as a bound on who claims, not as a test of the elasticity. A fixed nominal E_ref would drift q' upward as awards uprate.
  - **What changed.** E_ref was the weighted mean entitlement. This file said mean q' would then fall slightly
    below 0.75. In the pilot it fell to 0.52–0.61, because entitlements are skewed.
- **Requirements on item B for take-up that does not depend on `months_out`.** This assumption drives
  later-year UC cost. The s = 0 group (25.4% of spell weight) and every re-employed cohort claim in work at
  88% for as long as they stay entitled. Item B must:
  - report, by year, the claimant stock and UC cost from cohorts at lag ≥ 1;
  - report the same for units with `months_out` = 0;
  - run a labelled sensitivity in which `months_out` = 0 units keep their survey flag (pass `q=0` for those
    units).

## Sanity checks

1. **Round 4 is reproduced.** `q_from_rates(0.8808, 0.53)` = 0.746, which rounds to `TAKEUP_Q`. For an
   unflagged unit, `mix_change(p, Δclaim, Δflag)` equals `takeup_mix(...) − base_flag`. `jsa_months(0, s)`
   = min(s, 6), as in `benefit_mix`.
2. **Bounded and monotone.** p ∈ [0, 1] and p is non-decreasing in entitlement for every q' ∈ {0, 0.40,
   0.75, 1} and ε ∈ {0, 0.46, 0.78, 2}.
3. **Persistence.** With falling entitlement and ε = 0.78, p never falls while a unit stays entitled. It drops
   to 0 when entitlement ends and restarts fresh when entitlement returns. At defaults it is the identity.
4. **JSA counts per spell.** A spell that starts four months before a year end gets four months in year 1
   and two in year 2. A spell already longer than six months gets none.
5. **Expenditure versus caseload take-up.** DWP reports 87% by expenditure against 72% by caseload, so
   larger entitlements are claimed more often.
   - The tests show expenditure take-up above caseload take-up only when the gradient is on. At flat q'
     the two are equal among unflagged units, by construction.
   - At defaults, any gap in the run comes from how baseline flags correlate with entitlement in Microcosm.
     The check therefore belongs to the remote run: item B should report caseload and expenditure take-up
     among entitled displaced units (`caseload_takeup`, `expenditure_takeup`) and confirm that expenditure
     ≥ caseload.
   - Gate text for item B to register in `docs/dynamics/GATES.md`:

     > **F1, take-up by expenditure is at least take-up by caseload.** The gate runs at default settings in
     > every horizon year. Among entitled displaced benefit units (UC entitlement above 0 if claimed), compute
     > `expenditure_takeup(p, entitlement, weight)` and `caseload_takeup(p, entitlement, weight)`.
     >
     > - **Pass** if expenditure minus caseload is at least −0.005.
     > - **On failure**, hold the results. Report the correlation between baseline flags and entitlement by
     >   year, and the take-up by entitlement quintile. Do not tune q' or the flags to pass.
     > - **The target is the inequality only, not DWP's 15-point gap.** That gap partly reflects small in-work
     >   awards.
