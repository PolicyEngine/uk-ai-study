#!/usr/bin/env python3
"""Mechanically emit paper/values_generated.tex from canonical results files.

Part of the R2-1 fix: headline numbers in the manuscript were hand-transcribed
from results/ JSON/CSV files, so a rebuild could silently desynchronise prose
and artifacts. This script derives every headline value from the canonical
results files and writes them as LaTeX \\newcommand macros. The .tex sections
can then migrate to \\input{values_generated} macros (and, later, fully
generated tables) instead of literals; this script does not edit the .tex
prose itself.

Usage:  python analysis/emit_tex_values.py   ->  paper/values_generated.tex

If a source file or key is missing, a source is INCOMPLETE (a checkpoint or
grid with fewer cells than the design, e.g. 40 of the 132 appendix grid
cells), or a source is STALE (its rows carry another certified data build,
or another code fingerprint than the script that writes it), the macro is
emitted as a visible placeholder (\\GENPENDING, a boxed "pending" that works
in text and math; whole table-row macros get \\GENPENDINGROW) with a
comment naming the source and reason. The paper therefore always builds,
and every pending value is visible on the page. ``--strict`` exits non-zero
if anything is pending (use it for the final build).

Signed twins. Prose that welds a sign or a direction onto a number ("+X",
"loses X") is wrong when the number changes sign. Every macro in SIGNED_TWINS
also gets a twin with "Signed" inserted before its unit suffix (for example
\\genIndexGiniMinPp -> \\genIndexGiniMinSignedPp), formatted with an
explicit sign for math mode. Twins of loss-framed macros (which negate a
change so that a loss prints as a positive number) carry the signed change
itself: negative is a loss.

Macros emitted (grouped by source):

  central preset, seed 0 (results/central.json,
      results/wage_margin_{central,pss}.json):
    \\genCentralCostBn \\genCentralPovBhcPp \\genCentralPovAhcPp
    \\genCentralGiniChangePp \\genBaselineGini \\genCentralDisplacedM
    \\genWageMarginCentralCostBn \\genWageMarginPssCostBn
    \\genWageMarginPssGiniChangePp

  central 50-draw Monte Carlo (results/robustness/central_monte_carlo.json):
    \\genCentralMcCostMeanBn \\genCentralMcCostSdBn \\genCentralMcCostMinBn
    \\genCentralMcCostMaxBn \\genCentralMcPovBhcMeanPp \\genCentralMcPovBhcSdPp
    \\genCentralMcGiniMeanPp \\genCentralMcGiniSdPp

  incidence-family Monte Carlo (results/robustness/incidence_monte_carlo.json):
    \\genInc<Family>CostMeanBn \\genInc<Family>CostSdBn
    \\genInc<Family>PovBhcMeanPp \\genInc<Family>GiniMeanPp
    for <Family> in Exposure, Junior, Uniform; plus
    \\genIncFamilyCostMeanMinBn \\genIncFamilyCostMeanMaxBn
    \\genIncFamilyPovBhcMeanMinPp \\genIncFamilyPovBhcMeanMaxPp
    \\genIncFamilyGiniMeanMinPp \\genIncFamilyGiniMeanMaxPp

  seed-0 incidence families (results/incidence/summary_five.csv):
    \\genSeedZero<Family>CostBn \\genSeedZero<Family>PovBhcPp
    \\genSeedZero<Family>GiniPp   (same three families)

  second point of the duration break-even
      (results/robustness/duration_takeup_sensitivity.json):
    \\genDurSixMoCostMeanBn

  policy reforms, seed 0 (results/policy/summary.csv and R1 exposure JSON):
    \\genRoneCostBn \\genRoneCostPerPpAhcBn \\genRtwoCostBn
    \\genRtwoCostPerPpAhcBn \\genRthreeCostBn \\genRthreeCostPerPpAhcBn
    \\genRoneTopThreeDecileSharePct \\genRtwoBottomFiveDecileSharePct
    \\genRthreeBottomFiveDecileSharePct

  policy Monte Carlo (results/robustness/policy_monte_carlo.json):
    \\genRoneMcCostMeanBn \\genRoneMcCostSdBn \\genRoneMcPovBhcMeanPp
    \\genRoneMcPovBhcSdPp \\genRtwoMcCostMeanBn \\genRtwoMcCostSdBn
    \\genRtwoMcPovBhcMeanPp \\genRtwoMcPovBhcSdPp \\genRthreeMcCostMeanBn
    \\genRthreeMcCostSdBn \\genRthreeMcPovBhcMeanPp \\genRthreeMcPovBhcSdPp

  caseloads (results/caseloads/central.json):
    \\genCaseloadNetNewUcBenunitsK \\genCaseloadNewUcPersonsK
    \\genCaseloadUcSpendChangeBn

  adjustment margin (results/robustness/mixed_wage_adjustment.json):
    \\genMixedWageCutCostBn \\genMixedDisplacementCostBn
    \\genMixedWageCutPovBhcPp \\genMixedDisplacementPovBhcPp
    \\genMixedWageCutGiniPp \\genMixedDisplacementGiniPp

  scenario grid (results/jr16/grid.csv):
    \\genGridCells \\genGridGiniMinPp \\genGridGiniMaxPp

  index sensitivity (results/robustness/index_sensitivity_full.json):
    \\genIndexCostMinBn \\genIndexCostMaxBn \\genIndexGiniMinPp
    \\genIndexGiniMaxPp \\genIndexPovBhcMinPp \\genIndexPovBhcMaxPp

  dividend recycling (results/tax_composition/recycling_case.json):
    \\genRecyclingDividendsBn \\genRecyclingGiniChangePp
    (fields re-read on rebuild; robust to the pending x(1-CT) change)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
OUT = ROOT / "paper" / "values_generated.tex"

#: the displacement rules the paper reports. results/ also holds the
#: "compression" and "klein_top_loaded" rules, whose multipliers have no
#: source; they stay on file as a record and are not emitted.
FAMILY_MACRO = {
    "exposure": "Exposure",
    "junior": "Junior",
    "uniform": "Uniform",
}
REFORM_MACRO = {
    "R1_wage_insurance": "Rone",
    "R2_uc_circuit_breaker": "Rtwo",
    "R3_cap_suspension_taper_cut": "Rthree",
}

lines: list[str] = []
missing: list[str] = []
emitted: set[str] = set()

# ---------------------------------------------------------------------------
# Completeness and staleness guards
# ---------------------------------------------------------------------------
sys.path.insert(0, str(ROOT))
from uk_ai_study.data import PERIOD as MODEL_PERIOD  # noqa: E402
from uk_ai_study.checkpoint import (  # noqa: E402
    certified_data_build_id,
    code_fingerprint,
    read_stamped_csv,
)


class Pending(Exception):
    """A source exists but is incomplete or stale."""


def _keys(*cols):
    return lambda d: len(set(map(tuple, d[list(cols)].itertuples(index=False))))


#: rel -> (expected count, counter, producing script). The counter returns the
#: number of distinct design cells/draws present; checkpoint CSVs are also
#: checked against the producing script's code fingerprint.
EXPECTED_CSV = {
    "jr16/grid.csv": (66, _keys("unemployment_pct", "wage_pct"), "replicate_jr16.py"),
    "appendix/grid_deciles_capital.csv": (
        132, _keys("unemployment_pct", "wage_pct", "capital_shock"), "appendix.py"),
    "appendix/decomposition_ci.csv": (10, _keys("decile"), None),
    # 30 rows, and only from the full 20-draw design
    "appendix/decile_ranking_sensitivity.csv": (
        30, lambda d: _keys("ranking", "decile")(d) if (d["draws"] == 20).all() else -1, None),
    "robustness/incidence_draws_five.csv": (250, _keys("seed", "family"), "monte_carlo_families.py"),
    "robustness/policy_draws.csv": (250, _keys("seed", "reform", "family"), "monte_carlo_families.py"),
    "robustness/central_cost_components_draws.csv": (50, _keys("seed"), "monte_carlo_families.py"),
    "robustness/duration_takeup_draws.csv": (40, _keys("variant", "seed"), "sensitivity_duration_takeup.py"),
    "robustness/duration_reform_draws.csv": (5, _keys("seed"), "sensitivity_duration_reforms.py"),
    "robustness/measured_wage_tier_draws.csv": (60, _keys("variant", "seed"), "sensitivity_wage_tier.py"),
    # 20 x (central, displacement, wage) + capital + 3 scaled runs x (20 + capital)
    "robustness/dividend_coverage_draws.csv": (124, _keys("run", "seed"), "sensitivity_dividend_coverage.py"),
    "tax_composition/composition_sims.csv": (10, _keys("unemployment_pct"), "tax_composition.py"),
    # the five families plus the two compound wage-axis variants
    "incidence/summary_five.csv": (7, _keys("family"), None),
    # runs 15 and 16 (13 Nov 2026): 20 draws; 8 capital variants x 20 draws
    "next_runs/obr_benchmark_draws.csv": (20, _keys("seed"), "next_runs.py"),
    "next_runs/capital_variants_draws.csv": (160, _keys("variant", "seed"), "next_runs.py"),
    # UC take-up = 1 and new-style JSA: (disp_only seed 0 + obr and central
    # seeds 0-19) x (takeup1, jsa)
    "takeup/takeup_draws.csv": (82, _keys("scenario", "variant", "seed"), "displaced_takeup_runs.py"),
    # wage-cut household run: (table3, cut_only) x seeds 0-19; its own
    # fingerprint (package + script + next_runs.py) is checked in emit_wage_cut
    "wage_cut/wage_cut_draws.csv": (40, _keys("variant", "seed"), None),
}
#: summaries that are only valid with their (complete, current) checkpoint
REQUIRES = {
    "robustness/incidence_monte_carlo.json": ["robustness/incidence_draws_five.csv"],
    "robustness/central_monte_carlo.json": ["robustness/incidence_draws_five.csv"],
    "robustness/policy_monte_carlo.json": ["robustness/policy_draws.csv"],
    "robustness/central_cost_decomposition.json": ["robustness/central_cost_components_draws.csv"],
    "robustness/duration_takeup_sensitivity.json": ["robustness/duration_takeup_draws.csv",
                                                   "robustness/incidence_draws_five.csv"],
    "robustness/duration_reform_ranking.json": ["robustness/duration_reform_draws.csv"],
    "robustness/measured_wage_tier_sensitivity.json": ["robustness/measured_wage_tier_draws.csv"],
    "robustness/dividend_coverage.json": ["robustness/dividend_coverage_draws.csv"],
    "tax_composition/composition_grid.csv": ["tax_composition/composition_sims.csv"],
    "tax_composition/recycling_case.json": ["tax_composition/composition_sims.csv"],
    # runs 15 and 16: summaries valid only with their complete, current draws
    "next_runs/obr_benchmark.json": ["next_runs/obr_benchmark_draws.csv"],
    "next_runs/obr_household_deciles.csv": ["next_runs/obr_benchmark_draws.csv"],
    "next_runs/capital_variants.json": ["next_runs/capital_variants_draws.csv"],
    "takeup/takeup_runs.json": ["takeup/takeup_draws.csv"],
}
_checked: dict[str, str | None] = {}


def _build_id() -> str:
    return certified_data_build_id()


def _check_build_id(rel: str, value) -> None:
    if value is not None and str(value) != _build_id():
        raise Pending(f"{rel} is from data build {value}, current is {_build_id()}")


def validate(rel: str) -> None:
    """Raise Pending/FileNotFoundError unless ``rel`` is complete and current."""
    if rel in _checked:
        if _checked[rel]:
            raise Pending(_checked[rel])
        return
    try:
        for dep in REQUIRES.get(rel, []):
            validate(dep)
        path = R / rel
        if rel.endswith(".csv"):
            d = read_stamped_csv(path)
            if "certified_data_build_id" in d.columns:
                for v in set(d["certified_data_build_id"]):
                    _check_build_id(rel, v)
            if rel in EXPECTED_CSV:
                n, count, script = EXPECTED_CSV[rel]
                have = count(d)
                if have != n or len(d) != n:
                    raise Pending(f"{rel} is incomplete: {have} of {n} cells ({len(d)} rows)")
                if script is not None:
                    want = code_fingerprint(ROOT / "analysis" / script)
                    got = set(d.get("code_fingerprint", pd.Series(["(none)"])).astype(str))
                    if got != {want}:
                        raise Pending(f"{rel} was written by other code ({sorted(got)}, "
                                      f"current {script} is {want})")
        else:
            d = json.loads(path.read_text())
            if isinstance(d, dict):
                _check_build_id(rel, d.get("certified_data_build_id"))
                _check_build_id(rel, (d.get("_metadata") or {}).get("certified_data_build_id"))
        _checked[rel] = None
    except Pending as exc:
        _checked[rel] = str(exc)
        raise


def jload(rel: str) -> dict:
    validate(rel)
    return json.loads((R / rel).read_text())


#: twin name -> sign multiplier (-1 for loss-framed macros that negate a
#: change). See the module docstring.
SIGNED_TWINS = {
    # "+X" welds
    "genIndexGiniMinPp": 1, "genIndexGiniMaxPp": 1, "genIndexPovBhcMinPp": 1,
    "genIndexPovBhcMaxPp": 1, "genCentralMcPovBhcMeanPp": 1, "genCentralMcGiniMeanPp": 1,
    "genCentralMcPovAhcMeanPp": 1, "genCentralMcRelPovBhcMeanPp": 1,
    "genDivCentralGiniMeanPp": 1, "genDivSpiGiniMeanPp": 1, "genDivCentralPovBhcMeanPp": 1,
    "genDivSpiPovBhcMeanPp": 1, 
    "genGridGiniMinPp": 1, "genGridGiniMaxPp": 1, "genIncFamilyGiniMeanMinPp": 1,
    "genIncFamilyGiniMeanMaxPp": 1, "genIncFamilyPovBhcMeanMinPp": 1,
    "genIncFamilyPovBhcMeanMaxPp": 1, "genRecyclingGiniChangePp": 1,
    "genCentralGiniChangePp": 1, "genCentralPovAhcPp": 1,
    "genDecompMarketWorstPct": 1, "genDecompBenWorstPct": 1, "genDecompTaxWorstPct": 1,
    "genDecompDispWorstPct": 1, "genWageGainDOnePct": 1, "genWageGainDTenPct": 1,
    "genWageGainMinPct": 1, "genWageGainMaxPct": 1,
    # costs that can turn into gains
    "genCentralMcCostMeanBn": 1, "genIncFamilyCostMeanMinBn": 1, "genIncFamilyCostMeanMaxBn": 1,
    "genCompPhiOneBn": -1, "genCompPhiZeroBn": -1, "genCompPhiOneGapBn": -1,
    # loss-framed (negated) macros: twin = the signed change
    "genDecompCiMaxLossPct": -1, "genGridRevLossBn": -1, "genGridRevLossPct": -1,
    "genGridSevenZeroLossBn": -1, "genGridSevenZeroLossPct": -1, "genGridSevenThreeLossBn": -1,
    "genAppGridHarshDOnePct": -1, "genAppGridHarshDTenPct": -1,
    "genBSevenAiDTenPct": -1, "genBSevenUniDTenPct": -1,
    "genMixedNetEmpZeroPct": -1, "genMixedNetEmpOnePct": -1, "genRoneMcPovBhcAvertedPp": -1,
}
for _fam in FAMILY_MACRO.values():
    for _k in ("CostMeanBn", "PovBhcMeanPp", "PovAhcMeanPp", "GiniMeanPp"):
        SIGNED_TWINS[f"genInc{_fam}{_k}"] = 1
for _ref in ("Rone", "Rtwo", "Rthree"):
    SIGNED_TWINS[f"gen{_ref}McPovBhcMeanPp"] = 1
_UNIT = re.compile(r"(Pp|Pct|Bn|M|K|Gbp)$")


def twin_name(name: str) -> str:
    m_ = _UNIT.search(name)
    return name[: m_.start()] + "Signed" + m_.group(1) if m_ else name + "Signed"


def signed_fmt(fmt: str) -> str:
    m_ = re.fullmatch(r"\{:(,?)\.(\d)f\}", fmt)
    if not m_:
        return SIGNED2
    return "{:+" + m_.group(1) + "." + m_.group(2) + "f}"


#: macros that stand for whole table rows (placeholder must end the row)
TABLE_ROW_MACROS = {
    "genIndexRows", "genIncidenceRows", "genWageMarginRows",
    "genMixedRows", "genSurvivorRows", "genJobLossRows", "genPolicyRows",
    "genFactorRows", "genIndexAdjRows", "genPresetMcRows", "genPolicyMcRows", "genCapVariantRows",
    "genObrLineRows", "genObrDecileRows", "genWcMarginRows", "genIndexDrawsRows",
    "genEvStepRows", "genEvSensRows", "genEvOccRows", "genBaselineValidationRows",
}


def _placeholder(name: str) -> str:
    return "\\GENPENDINGROW" if name in TABLE_ROW_MACROS else "\\GENPENDING"


_NUMBER = re.compile(r"[+-]?\d[\d,]*(\.\d+)?")
#: name -> numeric value of every macro whose text is a plain number
values: dict[str, float] = {}


def abs_name(name: str) -> str:
    """Magnitude twin: "Signed" -> "Abs", else "Abs" before the unit suffix."""
    if "Signed" in name:
        return name.replace("Signed", "Abs")
    m_ = _UNIT.search(name)
    return name[: m_.start()] + "Abs" + m_.group(1) if m_ else name + "Abs"


def _line(name: str, text: str) -> None:
    # a value that rounds to zero prints without a sign ("-0.0" -> "0.0")
    if re.fullmatch(r"[+-]0(\.0+)?", text):
        text = text[1:]
    emitted.add(name)
    lines.append(f"\\newcommand{{\\{name}}}{{{text}}}")
    if _NUMBER.fullmatch(text):
        values[name] = float(text.replace(",", ""))
        # Magnitude twin for every signed or negative number, so prose can
        # state the direction in words ("raises the cost by \genXAbsBn")
        # instead of welding a sign onto a pound figure. DIRECTIONS below
        # guards the words against a sign change.
        if text[0] in "+-":
            an = abs_name(name)
            if an not in emitted:
                emitted.add(an)
                lines.append(f"\\newcommand{{\\{an}}}{{{text.lstrip('+-')}}}")


#: Macros whose sign the prose states in words (with the Abs twin): +1 means
#: the text says the value is positive (a cost, a rise), -1 negative (a gain,
#: a fall). A sign change fails the emit, so the words are re-checked.
DIRECTIONS = {
    # channel split, 20 paired draws (Section 4.1, abstract, intro)
    "genChannelMcDispCostSignedBn": 1, "genChannelMcWageCostSignedBn": -1,
    "genChannelMcCapitalCostSignedBn": -1, "genChannelMcInteractionCostSignedBn": 1,
    "genChannelMcExclCapitalCostSignedBn": 1, "genChannelMcSumCostSignedBn": 1,
    "genChannelMcCentralCostSignedBn": 1,
    # central cost by component, 50 draws
    "genCostTotalSignedBn": 1, "genCostIncomeTaxSignedBn": -1, "genCostDividendTaxSignedBn": -1,
    "genCostSavingsTaxSignedBn": -1, "genCostOtherIncomeTaxSignedBn": 1,
    "genCostEmployeeNiSignedBn": 1, "genCostEmployerNiSignedBn": 1, "genCostUcSignedBn": 1,
    "genCostChildcareSignedBn": -1, "genCostExclEmployerNiSignedBn": -1,
    "genCostNarrowCashSignedBn": -1, "genCostBasisGapSignedBn": 1,
    # paired incidence differences
    "genPairUniExpCostMean": -1,
    "genPairJunExpCostMean": -1,
    # second point of the duration break-even: a net gain
    "genDurSixMoCostMeanBn": -1,
    # index sensitivity, grid, tax composition, dividend coverage
    # genIndexDsitDiffBn / genIndexEloundouDiffBn: single-draw differences, not quoted in the text; sign not fixed
    "genGridRevSevenZeroBn": -1, "genGridRevSevenZeroPct": -1, "genGridRevSevenThreeBn": 1,
    "genCompPhiZeroSignedBn": -1, "genCompPhiOneSignedBn": -1,
    "genCompPhiOneGapSignedBn": -1, "genCompPhiZeroGovSignedBn": -1,
    "genDivDiffCostBn": 1, "genCovDivUniformDiffCostSignedBn": 1,
    "genCovDivBandedDiffCostSignedBn": 1, "genCovSavUniformDiffCostSignedBn": 1,
    # closed factor-income account: gain at phi=1, s=1; cost at phi=0 and at phi=1, s=0
    "genFaClosedPhiOneShareOneSignedBn": -1, "genFaClosedPhiZeroSignedBn": 1,
    "genFaClosedPhiOneShareZeroSignedBn": 1,
    "genBeCapitalPp": 1,
    # wage cuts alone lower the Gini (the cuts are graded to exposure)
    "genWcCutOnlyGiniMeanSignedPp": -1,
    # gender: household income falls for both sexes
    "genGenderFemaleIncomePct": -1, "genGenderMaleIncomePct": -1,
}


#: (larger, smaller): orderings the prose states. The abstract, the
#: introduction and the conclusions say the Exchequer absorbs more of each
#: pound lost through wage cuts than through job loss, on the government
#: balance and on the household basis, including with full UC take-up and
#: new-style JSA for the displaced; a run that overturns that fails the emit.
ORDERINGS = (
    ("genAbsCutGovPct", "genAbsJobGovPct"),
    ("genAbsCutGovPct", "genAbsJobGovDrawsPct"),
    ("genAbsCutGovPct", "genAbsJobGovTakeupPct"),
    ("genAbsCutGovPct", "genAbsJobGovJsaPct"),
    ("genAbsCutHhPct", "genAbsJobHhPct"),
    ("genAbsCutHhPct", "genAbsJobHhTakeupPct"),
    ("genAbsCutHhPct", "genAbsJobHhJsaPct"),
    # the margin comparison: wage cuts cost more and raise poverty less
    ("genWcWageCostMeanBn", "genWcJobCostMeanBn"),
    ("genWcJobPovBhcMeanPp", "genWcWagePovBhcMeanPp"),
)


def check_directions() -> None:
    for big, small in ORDERINGS:
        if big in values and small in values and not values[big] > values[small]:
            missing.append(f"{big} > {small} (ORDERING: {values[big]} vs {values[small]} contradicts the text)")
    for name, sign in DIRECTIONS.items():
        if name not in values:
            if name in emitted:
                continue  # pending: already reported
            missing.append(f"{name} (DIRECTION: macro not emitted)")
        elif values[name] * sign <= 0:
            missing.append(f"{name} (DIRECTION: value {values[name]} contradicts the "
                           f"{'positive' if sign > 0 else 'negative'} direction the text states)")


def define_used_but_missing() -> None:
    """Define every \\gen macro the paper uses but no emit call produced.

    The usual case is a magnitude twin ("...AbsBn") whose base value came out
    unsigned (positive, or rounding to zero), so _line made no twin: it is
    defined from the base value. Anything else gets a visible placeholder, so
    the PDF still builds and shows "pending" instead of stopping on an
    undefined control sequence.
    """
    used = set()
    for tex in (ROOT / "paper").rglob("*.tex"):
        if tex.name != OUT.name:
            used |= set(re.findall(r"\\(gen[A-Za-z]+)", tex.read_text()))
    twin_of = {abs_name(n): n for n in values}
    for name in sorted(used - emitted):
        base = twin_of.get(name)
        if base is not None:
            text = next(ln for ln in lines if ln.startswith(f"\\newcommand{{\\{base}}}"))
            val = text[len(f"\\newcommand{{\\{base}}}{{"):-1].lstrip("+-")
            emitted.add(name)
            lines.append(f"\\newcommand{{\\{name}}}{{{val}}}")
        else:
            missing.append(f"{name} (used in paper/, never emitted: MISSING)")
            emitted.add(name)
            lines.append(f"\\newcommand{{\\{name}}}{{{_placeholder(name)}}} % MISSING: used in paper/, never emitted")


def emit(name: str, value, fmt: str = "{:.1f}", source: str = ""):
    """Emit one macro; on any failure emit a visible placeholder."""
    if name in emitted:  # first definition wins (twins can pre-empt a name)
        return
    try:
        if callable(value):
            value = value()
        if not isinstance(value, str) and not np.isfinite(float(value)):
            raise Pending(f"non-finite value {value}")
        text = fmt.format(value) if not isinstance(value, str) else value
        _line(name, text)
        if name in SIGNED_TWINS and not isinstance(value, str):
            tw = twin_name(name)
            if tw not in emitted:
                _line(tw, signed_fmt(fmt).format(SIGNED_TWINS[name] * float(value)))
    except Exception as exc:  # noqa: BLE001 — every miss must surface, not abort
        kind = "PENDING" if isinstance(exc, Pending) else "MISSING"
        reason = str(exc).replace("\n", " ").replace(str(ROOT) + "/", "")
        missing.append(f"{name} ({source or 'unknown source'}: {kind} {reason})")
        names = [name] + ([twin_name(name)] if name in SIGNED_TWINS else [])
        for n in names:
            if n in emitted:
                continue
            emitted.add(n)
            lines.append(f"\\newcommand{{\\{n}}}{{{_placeholder(n)}}}"
                         f" % {kind}: {source} -> {reason}")

# ---------------------------------------------------------------------------
# Extended macros (Microcosm revision): every number the paper states, so the
# prose and tables are generated from results/ rather than transcribed.
# Signed values are emitted with an explicit sign ("+1.81", "-0.44") and are
# meant to be typeset in math mode ($\gen...$).
# ---------------------------------------------------------------------------
SIGNED2 = "{:+.2f}"
SIGNED1 = "{:+.1f}"


def csv(rel: str) -> pd.DataFrame:
    validate(rel)
    return read_stamped_csv(R / rel)


def row_tex(cells) -> str:
    return " & ".join(cells) + r" \\"


def m(x: float, fmt: str) -> str:
    """Number for a table cell, typeset in math mode so minus signs render."""
    return "$" + fmt.format(x) + "$"


def emit_extended() -> None:
    # --- central preset, seed 0 ---------------------------------------------
    for rel, P in [("central.json", "Central")]:
        emit(f"gen{P}DisplacedTwoM", lambda rel=rel: jload(rel)["displaced_weighted"] / 1e6, "{:.2f}", rel)
        emit(f"gen{P}PovBhcSignedPp", lambda rel=rel: jload(rel)["poverty_rate_change_bhc"] * 100, SIGNED2, rel)
        emit(f"gen{P}PovAhcSignedPp", lambda rel=rel: jload(rel)["poverty_rate_change_ahc"] * 100, SIGNED2, rel)
        emit(f"gen{P}GiniSignedPp",
             lambda rel=rel: (jload(rel)["gini_shocked"] - jload(rel)["gini_baseline"]) * 100, SIGNED2, rel)
        emit(f"gen{P}CostSignedBn", lambda rel=rel: jload(rel)["exchequer_cost"] / 1e9, SIGNED1, rel)
    # --- age bands ---------------------------------------------------------
    for rel, P in [("central.json", "Central"), ("central_youth_tilted.json", "Youth")]:
        for band, B in [("16-24", "Young"), ("35-44", "Prime"), ("55-64", "Older")]:
            emit(f"genAge{P}{B}SharePct",
                 lambda rel=rel, band=band: jload(rel)["age_band_displacement_share"][band] * 100,
                 "{:.1f}", rel)
        # the largest displaced age band, named in the text rather than assumed
        emit(f"genAge{P}LargestBand",
             lambda rel=rel: max(jload(rel)["age_band_displacement_share"].items(),
                                 key=lambda kv: kv[1])[0].replace("-+", " and over").replace("-", "--"),
             "{}", rel)
        emit(f"genAge{P}LargestSharePct",
             lambda rel=rel: max(jload(rel)["age_band_displacement_share"].values()) * 100, "{:.1f}", rel)

    # --- channel profiles (50-draw means) ---------------------------------
    t = "jr16/fig4_1_transition_by_decile.csv"
    emit("genTransDOnePct", lambda: csv(t).set_index("decile").loc[1, "share_transitioning"] * 100, "{:.2f}", t)
    emit("genTransDTenPct", lambda: csv(t).set_index("decile").loc[10, "share_transitioning"] * 100, "{:.2f}", t)
    emit("genTransMonotone",
         lambda: "strictly monotone" if csv(t)["share_transitioning"].is_monotonic_increasing else "not monotone",
         "{}", t)
    wg = "jr16/fig4_2_wage_gain_by_decile.csv"
    emit("genWageGainDOnePct", lambda: csv(wg).set_index("decile").loc[1, "pct_change_employment_income"] * 100, "{:.2f}", wg)
    emit("genWageGainDTenPct", lambda: csv(wg).set_index("decile").loc[10, "pct_change_employment_income"] * 100, "{:.2f}", wg)
    emit("genWageGainMinPct", lambda: csv(wg)["pct_change_employment_income"].min() * 100, "{:.2f}", wg)
    emit("genWageGainMaxPct", lambda: csv(wg)["pct_change_employment_income"].max() * 100, "{:.2f}", wg)
    cp = "jr16/fig4_3_capital_by_decile.csv"
    emit("genCapTopSharePct", lambda: csv(cp).set_index("decile").loc[10, "share_of_all_capital_income"] * 100, "{:.1f}", cp)
    emit("genCapTopTwoSharePct",
         lambda: csv(cp).set_index("decile").loc[[9, 10], "share_of_all_capital_income"].sum() * 100, "{:.1f}", cp)
    emit("genCapBottomSharePct", lambda: csv(cp).set_index("decile").loc[1, "share_of_all_capital_income"] * 100, "{:.1f}", cp)
    emit("genCapTopBn", lambda: csv(cp).set_index("decile").loc[10, "aggregate_capital_income"] / 1e9, "{:.1f}", cp)
    emit("genCapTotalBn", lambda: csv(cp)["aggregate_capital_income"].sum() / 1e9, "{:.0f}", cp)

    # --- household mediation (seed-0 decomposition; 20-draw means) ---------
    dc = "jr16/fig4_4_decomposition.csv"
    for d, D in [(1, "One"), (5, "Five"), (10, "Ten")]:
        for col, C in [("market_income", "Market"), ("disposable_income", "Disp"),
                       ("benefits", "Ben"), ("tax_and_contributions", "Tax")]:
            emit(f"genDecomp{C}D{D}Pct",
                 lambda d=d, col=col: csv(dc).set_index("decile").loc[d, col] * 100, "{:.1f}", dc)
            emit(f"genDecomp{C}D{D}SignedPct",
                 lambda d=d, col=col: csv(dc).set_index("decile").loc[d, col] * 100, SIGNED1, dc)
    def worst_decile():
        d = csv(dc).set_index("decile")
        return int(d["disposable_income"].idxmin())
    emit("genDecompWorstDecile", worst_decile, "{:d}", dc)
    for col, C in [("market_income", "Market"), ("disposable_income", "Disp"),
                   ("benefits", "Ben"), ("tax_and_contributions", "Tax")]:
        emit(f"genDecomp{C}WorstPct",
             lambda col=col: csv(dc).set_index("decile").loc[worst_decile(), col] * 100, "{:.1f}", dc)
    emit("genDecompAbsorbedWorstPct",
         lambda: 100 * (1 - csv(dc).set_index("decile").loc[worst_decile(), "disposable_income"]
                        / csv(dc).set_index("decile").loc[worst_decile(), "market_income"]), "{:.0f}", dc)
    emit("genDecompResidualMaxPct", lambda: csv(dc)["residual"].abs().max() * 100, "{:.1f}", dc)
    # share of the market loss offset by benefits and taxes alone (the
    # AbsorbedWorst figure above also counts the HBAI residual items)
    emit("genDecompAbsorbedTbWorstPct",
         lambda: 100 * (csv(dc).set_index("decile").loc[worst_decile(), "benefits"]
                        + csv(dc).set_index("decile").loc[worst_decile(), "tax_and_contributions"])
         / -csv(dc).set_index("decile").loc[worst_decile(), "market_income"], "{:.0f}", dc)
    emit("genDecompAbsorbedDTenPct",
         lambda: 100 * (1 - csv(dc).set_index("decile").loc[10, "disposable_income"]
                        / csv(dc).set_index("decile").loc[10, "market_income"]), "{:.0f}", dc)
    ci = "appendix/decomposition_ci.csv"
    emit("genDecompCiDOnePct", lambda: -csv(ci).set_index("decile").loc[1, "disposable_change_pct"], "{:.2f}", ci)
    emit("genDecompCiDTenPct", lambda: -csv(ci).set_index("decile").loc[10, "disposable_change_pct"], "{:.2f}", ci)
    emit("genDecompCiMaxLossPct", lambda: -csv(ci)["disposable_change_pct"].min(), "{:.2f}", ci)
    emit("genDecompCiDOneSignedPct", lambda: csv(ci).set_index("decile").loc[1, "disposable_change_pct"], SIGNED2, ci)
    emit("genDecompCiDTenSignedPct", lambda: csv(ci).set_index("decile").loc[10, "disposable_change_pct"], SIGNED2, ci)
    emit("genDecompCiDTenLoPct", lambda: csv(ci).set_index("decile").loc[10, "ci_low"], SIGNED2, ci)
    emit("genDecompCiDTenHiPct", lambda: csv(ci).set_index("decile").loc[10, "ci_high"], SIGNED2, ci)
    emit("genDecompCiDOneLoPct", lambda: csv(ci).set_index("decile").loc[1, "ci_low"], SIGNED2, ci)
    emit("genDecompCiDOneHiPct", lambda: csv(ci).set_index("decile").loc[1, "ci_high"], SIGNED2, ci)
    emit("genDecompCiMaxLossDecile",
         lambda: int(csv(ci).set_index("decile")["disposable_change_pct"].idxmin()), "{:d}", ci)

    # --- central Monte Carlo: relative line and AHC ------------------------
    mc = "robustness/central_monte_carlo.json"
    emit("genCentralMcRelPovBhcMeanPp", lambda: jload(mc)["relative_poverty_change_bhc_pp"]["mean"], "{:.2f}", mc)
    emit("genCentralMcRelPovBhcSdPp", lambda: jload(mc)["relative_poverty_change_bhc_pp"]["sd"], "{:.2f}", mc)
    emit("genCentralMcPovAhcMeanPp", lambda: jload(mc)["poverty_change_ahc_pp"]["mean"], "{:.2f}", mc)
    emit("genCentralMcPovAhcSdPp", lambda: jload(mc)["poverty_change_ahc_pp"]["sd"], "{:.2f}", mc)
    def central_displaced(agg):
        d = csv("robustness/incidence_draws_five.csv")
        return agg(d[d.family == "exposure"]["displaced_weighted_m"])
    emit("genCentralMcDisplacedMinM", lambda: central_displaced(min), "{:.2f}", "robustness/incidence_draws_five.csv")
    emit("genCentralMcDisplacedMaxM", lambda: central_displaced(max), "{:.2f}", "robustness/incidence_draws_five.csv")
    emit("genCentralMcDisplacedMeanM", lambda: float(np.mean(list(
        csv("robustness/incidence_draws_five.csv").query("family == 'exposure'")["displaced_weighted_m"]))),
        "{:.2f}", "robustness/incidence_draws_five.csv")
    emit("genCentralMcCostCv", lambda: 100 * jload(mc)["exchequer_cost_bn"]["sd"]
         / jload(mc)["exchequer_cost_bn"]["mean"], "{:.0f}", mc)
    emit("genCentralMcCostHalfBn", lambda: jload(mc)["exchequer_cost_bn"]["mean"] / 2, "{:.1f}", mc)
    # central exposure-family mean on the seeds the duration/take-up stage uses
    def dur_central():
        d = csv("robustness/incidence_draws_five.csv")
        n = int(jload("robustness/duration_takeup_sensitivity.json")["n_draws"])
        return float(d[(d.family == "exposure") & (d.seed < n)]["exchequer_cost_bn"].mean())
    emit("genDurCentralCostMeanBn", dur_central, "{:.1f}", "robustness/duration_takeup_sensitivity.json")
    emit("genDurCentralCostHalfBn", lambda: dur_central() / 2, "{:.1f}",
         "robustness/duration_takeup_sensitivity.json")

    # --- poverty decomposition --------------------------------------------
    pd_ = "robustness/poverty_decomposition.json"
    emit("genPovNetPp", lambda: jload(pd_)["net_poverty_change_pp"], "{:.2f}", pd_)
    emit("genPovInflowM", lambda: jload(pd_)["gross_inflow_persons"] / 1e6, "{:.2f}", pd_)
    emit("genPovInflowPp", lambda: jload(pd_)["gross_inflow_pp"], "{:.2f}", pd_)
    emit("genPovOutflowM", lambda: jload(pd_)["gross_outflow_persons"] / 1e6, "{:.2f}", pd_)
    emit("genPovOutflowPp", lambda: jload(pd_)["gross_outflow_pp"], "{:.2f}", pd_)
    emit("genPovInDisplacedHhPct", lambda: 100 * jload(pd_)["newly_poor_share_in_displaced_worker_household"], "{:.0f}", pd_)
    emit("genPovTopDecilePct",
         lambda: 100 * jload(pd_)["newly_poor_decile_shares_baseline_equiv_income"]["10"], "{:.0f}", pd_)
    emit("genPovEntrantRatio", lambda: jload(pd_)["newly_poor_median_baseline_income_to_line_ratio"], "{:.2f}", pd_)
    emit("genPovEntrantShortfallPct", lambda: jload(pd_)["newly_poor_median_postshock_shortfall_pct_of_line"], "{:.0f}", pd_)
    emit("genPovSoleEarnerPct",
         lambda: 100 * (1 - jload(pd_)["newly_poor_share_displaced_hh_with_other_earner"]), "{:.0f}", pd_)
    emit("genPovBaselineBhcPct", lambda: 100 * jload(pd_)["poverty_rate_bhc_baseline"], "{:.1f}", pd_)
    # baseline relative BHC poverty (60% of the contemporary median); the
    # baseline is the same in every draw (review of PR #18, M3)
    cmc = "robustness/central_monte_carlo.json"
    emit("genPovBaselineRelBhcPct", lambda: 100 * jload(cmc)["baseline_relative_poverty_bhc_rate"],
         "{:.1f}", cmc)

    # --- model year (review of PR #18, M7): one PERIOD for code and text ----
    def model_year() -> int:
        for rel in (pd_, "robustness/dividend_coverage.json"):
            if int(jload(rel)["period"]) != MODEL_PERIOD:
                raise Pending(f"{rel} was run for {jload(rel)['period']}, PERIOD is {MODEL_PERIOD}")
        return MODEL_PERIOD

    emit("genModelYear", lambda: str(model_year()), source="uk_ai_study/data.py PERIOD")
    emit("genModelFiscalYear", lambda: f"{model_year()}--{(model_year() + 1) % 100:02d}",
         source="uk_ai_study/data.py PERIOD (fiscal year from April)")

    # --- index sensitivity -------------------------------------------------
    ix = "robustness/index_sensitivity_full.json"
    emit("genIndexDisplacedMinM",
         lambda: min(v["displaced_weighted_m"] for v in jload(ix)["results"].values()), "{:.2f}", ix)
    emit("genIndexDisplacedMaxM",
         lambda: max(v["displaced_weighted_m"] for v in jload(ix)["results"].values()), "{:.2f}", ix)
    labels = [("c_aioe", "C-AIOE (benchmark)"), ("felten_aioe", "Felten AIOE"),
              ("eloundou_beta", "Eloundou beta"), ("dsit_aioe", "DSIT AIOE"), ("dsit_llm", "DSIT LLM")]

    def index_rows():
        d = jload(ix)["results"]
        return "\n".join(row_tex([
            lab, m(d[k]["exchequer_cost_bn"], "{:.1f}"), m(d[k]["poverty_change_bhc_pp"], SIGNED2),
            m(d[k]["gini_change_pp"], SIGNED2), f"{d[k]['transition_share_decile1_pct']:.2f}",
            f"{d[k]['transition_share_decile10_pct']:.2f}"]) for k, lab in labels)
    emit("genIndexRows", index_rows, "{}", ix)

    def ix_dev():
        d = jload(ix)["results"]
        c = d["c_aioe"]["exchequer_cost_bn"]
        return max((v["exchequer_cost_bn"] / c - 1) * 100 for v in d.values())
    emit("genIndexMaxDevPct", ix_dev, "{:+.1f}", ix)
    emit("genIndexEloundouDiffBn", lambda: jload(ix)["results"]["eloundou_beta"]["exchequer_cost_bn"]
         - jload(ix)["results"]["c_aioe"]["exchequer_cost_bn"], SIGNED1, ix)
    emit("genIndexDsitDiffBn", lambda: jload(ix)["results"]["dsit_aioe"]["exchequer_cost_bn"]
         - jload(ix)["results"]["c_aioe"]["exchequer_cost_bn"], SIGNED1, ix)

    def ix_ratio(agg):
        d = jload(ix)["results"]
        return agg(v["transition_share_decile10_pct"] / v["transition_share_decile1_pct"] for v in d.values())
    emit("genIndexRatioMin", lambda: ix_ratio(min), "{:.1f}", ix)
    emit("genIndexRatioMax", lambda: ix_ratio(max), "{:.1f}", ix)
    emit("genIndexAllSurvive",
         lambda: "yes" if all(v["all_three_survive"] for v in jload(ix)["results"].values()) else "no", "{}", ix)

    # --- incidence families ------------------------------------------------
    imc = "robustness/incidence_monte_carlo.json"
    s5 = "incidence/summary_five.csv"
    fam_labels = [("exposure", "Exposure-proportional"), ("junior", "Junior-concentrated"),
                  ("uniform", "Uniform")]
    for fam, Fam in FAMILY_MACRO.items():
        emit(f"genInc{Fam}PovBhcSdPp", lambda fam=fam: jload(imc)[fam]["poverty_change_bhc_pp"]["sd"], "{:.2f}", imc)
        emit(f"genInc{Fam}PovAhcMeanPp", lambda fam=fam: jload(imc)[fam]["poverty_change_ahc_pp"]["mean"], "{:.2f}", imc)
        emit(f"genInc{Fam}GiniSdPp", lambda fam=fam: jload(imc)[fam]["gini_change_pp"]["sd"], "{:.2f}", imc)

    def incidence_rows():
        d = jload(imc)
        draws = csv("robustness/incidence_draws_five.csv")
        out = []
        for fam, lab in fam_labels:
            f = d[fam]
            out.append(row_tex([
                lab, f"{draws.query('family == @fam')['displaced_weighted_m'].mean():.2f}",
                f"{f['exchequer_cost_bn']['mean']:.1f} $\\pm$ {f['exchequer_cost_bn']['sd']:.1f}",
                f"${f['poverty_change_bhc_pp']['mean']:+.2f}$ $\\pm$ {f['poverty_change_bhc_pp']['sd']:.2f}",
                f"${f['poverty_change_ahc_pp']['mean']:+.2f}$ $\\pm$ {f['poverty_change_ahc_pp']['sd']:.2f}",
                f"${f['gini_change_pp']['mean']:+.2f}$ $\\pm$ {f['gini_change_pp']['sd']:.2f}",
            ]))
        return "\n".join(out)
    emit("genIncidenceRows", incidence_rows, "{}", imc)

    # spans across the three rules, 50-draw means
    def stylised(key, agg):
        d = jload(imc)
        return agg(d[f][key]["mean"] for f in FAMILY_MACRO)
    emit("genIncStylisedPovBhcMeanMinSignedPp", lambda: stylised("poverty_change_bhc_pp", min), SIGNED2, imc)
    emit("genIncStylisedPovBhcMeanMaxSignedPp", lambda: stylised("poverty_change_bhc_pp", max), SIGNED2, imc)
    # mean weighted number displaced per family over the 50 paired draws
    for fam, Fam in FAMILY_MACRO.items():
        emit(f"genInc{Fam}DisplacedMeanM",
             lambda fam=fam: csv("robustness/incidence_draws_five.csv").query("family == @fam")[
                 "displaced_weighted_m"].mean(), "{:.2f}", "robustness/incidence_draws_five.csv")

    def stylised_span():
        d = jload(imc)
        means = [d[f]["exchequer_cost_bn"]["mean"] for f in FAMILY_MACRO]
        return max(means) - min(means)
    emit("genIncStylisedCostSpanBn", stylised_span, "{:.1f}", imc)
    # paired draw-level differences (shared seeds), normal 95% interval
    dr = "robustness/incidence_draws_five.csv"

    def paired(a, b, col):
        d = csv(dr)
        x = d[d.family == a].set_index("seed")[col]
        y = d[d.family == b].set_index("seed")[col]
        diff = (x - y).dropna()
        mean = float(diff.mean())
        half = 1.96 * float(diff.std(ddof=1)) / len(diff) ** 0.5
        return mean, mean - half, mean + half

    for name, a, b, col in [
        ("UniExpPov", "uniform", "exposure", "poverty_change_bhc_pp"),
        ("UniExpCost", "uniform", "exposure", "exchequer_cost_bn"),
        ("JunExpCost", "junior", "exposure", "exchequer_cost_bn"),
        ("JunExpPov", "junior", "exposure", "poverty_change_bhc_pp"),
        ("UniExpGini", "uniform", "exposure", "gini_change_pp"),
    ]:
        for i, S in enumerate(("Mean", "Lo", "Hi")):
            emit(f"genPair{name}{S}", lambda a=a, b=b, col=col, i=i: paired(a, b, col)[i], SIGNED2, dr)
        emit(f"genPair{name}Sig",
             lambda a=a, b=b, col=col: "distinguishable" if (paired(a, b, col)[1] > 0 or paired(a, b, col)[2] < 0)
             else "indistinguishable", "{}", dr)

    # --- wage margin and adjustment-margin tables -------------------------
    for rel, P in [("wage_margin_central.json", "WageMarginCentral"), ("wage_margin_pss.json", "WageMarginPss")]:
        emit(f"gen{P}PovBhcSignedPp", lambda rel=rel: jload(rel)["poverty_rate_change_bhc"] * 100, SIGNED2, rel)
        emit(f"gen{P}PovAhcSignedPp", lambda rel=rel: jload(rel)["poverty_rate_change_ahc"] * 100, SIGNED2, rel)
        emit(f"gen{P}GiniSignedPp",
             lambda rel=rel: (jload(rel)["gini_shocked"] - jload(rel)["gini_baseline"]) * 100, SIGNED2, rel)
    emit("genGrossCutSharePct", lambda: jload("wage_margin_central.json")["gross_cut_share_target"] * 100,
         "{:.2f}", "wage_margin_central.json")
    emit("genGrossCutShareRaw", lambda: jload("wage_margin_central.json")["gross_cut_share_target"],
         "{:.5f}", "wage_margin_central.json")

    def wagemargin_rows():
        out = []
        for rel, lab in [("central.json", "Central displacement"),
                         ("wage_margin_central.json", "Wage margin (C-AIOE gradient)"),
                         ("wage_margin_pss.json", "Wage margin (PSS gradient)")]:
            d = jload(rel)
            out.append(row_tex([
                lab, m(d["exchequer_cost"] / 1e9, "{:.1f}"), m(d["poverty_rate_change_bhc"] * 100, SIGNED2),
                m(d["poverty_rate_change_ahc"] * 100, SIGNED2),
                m((d["gini_shocked"] - d["gini_baseline"]) * 100, SIGNED2)]))
        return "\n".join(out)
    emit("genWageMarginRows", wagemargin_rows, "{}", "wage margin")

    ma = "robustness/mixed_adjustment.csv"
    sw = "robustness/survivor_wage_grid.csv"
    lam_names = [("mixed_lambda_0", "Zero", r"$\lambda=0$"), ("mixed_lambda_0.25", "Quarter", r"$\lambda=.25$"),
                 ("mixed_lambda_0.5", "Half", r"$\lambda=.50$"), ("mixed_lambda_0.75", "ThreeQ", r"$\lambda=.75$"),
                 ("mixed_lambda_1", "One", r"$\lambda=1$")]
    sw_names = [("survivor_wage_-0.050", "MinusFive", r"$-5.0\%$"), ("survivor_wage_-0.026", "MinusTwo", r"$-2.6\%$"),
                ("survivor_wage_+0.000", "Zero", r"$0.0\%$"), ("survivor_wage_+0.026", "PlusTwo", r"$+2.6\%$"),
                ("survivor_wage_+0.050", "PlusFive", r"$+5.0\%$")]

    def adj_rows(rel, names):
        d = csv(rel).set_index("scenario")
        return "\n".join(row_tex([
            lab, f"{d.loc[k, 'displaced_weighted_m']:.2f}", m(d.loc[k, "exchequer_cost_bn"], "{:.1f}"),
            m(d.loc[k, "poverty_change_bhc_pp"], SIGNED2), m(d.loc[k, "gini_change_pp"], SIGNED2)])
            for k, _, lab in names)
    emit("genMixedRows", lambda: adj_rows(ma, lam_names), "{}", ma)
    emit("genSurvivorRows", lambda: adj_rows(sw, sw_names), "{}", sw)
    for rel, names, pre in [(ma, lam_names, "Mixed"), (sw, sw_names, "Survivor")]:
        for k, N, _ in names:
            emit(f"gen{pre}{N}CostBn", lambda rel=rel, k=k: csv(rel).set_index("scenario").loc[k, "exchequer_cost_bn"],
                 "{:.1f}", rel)
            emit(f"gen{pre}{N}PovBhcPp",
                 lambda rel=rel, k=k: csv(rel).set_index("scenario").loc[k, "poverty_change_bhc_pp"], SIGNED2, rel)
            emit(f"gen{pre}{N}GiniPp",
                 lambda rel=rel, k=k: csv(rel).set_index("scenario").loc[k, "gini_change_pp"], SIGNED2, rel)
    emit("genMixedNetEmpZeroPct",
         lambda: -csv(ma).set_index("scenario").loc["mixed_lambda_0", "net_employment_income_change_pct"], "{:.2f}", ma)
    emit("genMixedNetEmpOnePct",
         lambda: -csv(ma).set_index("scenario").loc["mixed_lambda_1", "net_employment_income_change_pct"], "{:.2f}", ma)

    # --- shock-size grid ---------------------------------------------------
    gr = "jr16/grid.csv"

    def cell(u, w, col):
        g = csv(gr)
        return float(g[(g.unemployment_pct == u) & (g.wage_pct == w)][col].iloc[0])
    emit("genGridDispMaxPct", lambda: cell(0, 5, "avg_disposable_income_change_pct"), SIGNED1, gr)
    emit("genGridDispMinPct", lambda: cell(10, 0, "avg_disposable_income_change_pct"), SIGNED1, gr)
    emit("genGridReceiptsBn", lambda: cell(0, 5, "net_revenue_change_bn") * 100
         / cell(0, 5, "net_revenue_change_pct_of_receipts"), "{:.0f}", gr)
    emit("genGridRevGainBn", lambda: cell(0, 5, "net_revenue_change_bn"), "{:.1f}", gr)
    emit("genGridRevGainPct", lambda: cell(0, 5, "net_revenue_change_pct_of_receipts"), "{:.1f}", gr)
    emit("genGridRevLossBn", lambda: -cell(10, 0, "net_revenue_change_bn"), "{:.1f}", gr)
    emit("genGridRevLossPct", lambda: -cell(10, 0, "net_revenue_change_pct_of_receipts"), "{:.1f}", gr)
    emit("genGridSevenZeroLossBn", lambda: -cell(7, 0, "net_revenue_change_bn"), "{:.1f}", gr)
    emit("genGridSevenZeroLossPct", lambda: -cell(7, 0, "net_revenue_change_pct_of_receipts"), "{:.1f}", gr)
    emit("genGridSevenThreeLossBn", lambda: -cell(7, 3, "net_revenue_change_bn"), "{:.1f}", gr)
    # central 7 per cent / 2.6 per cent cell, linearly interpolated between
    # the 2 and 3 per cent wage columns
    emit("genGridCentralCashCostBn",
         lambda: -(cell(7, 2, "net_revenue_change_bn")
                   + 0.6 * (cell(7, 3, "net_revenue_change_bn") - cell(7, 2, "net_revenue_change_bn"))),
         "{:.0f}", gr)
    emit("genGridCentralCashChangeBn",
         lambda: cell(7, 2, "net_revenue_change_bn")
         + 0.6 * (cell(7, 3, "net_revenue_change_bn") - cell(7, 2, "net_revenue_change_bn")),
         SIGNED1, gr)
    for u, w in [(3, 0), (4, 0), (7, 0), (7, 3), (7, 4), (7, 5)]:
        emit(f"genGridDisp{['Zero','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten'][u]}"
             f"{['Zero','One','Two','Three','Four','Five'][w]}Pct",
             lambda u=u, w=w: cell(u, w, "avg_disposable_income_change_pct"), SIGNED2, gr)
        emit(f"genGridRev{['Zero','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten'][u]}"
             f"{['Zero','One','Two','Three','Four','Five'][w]}Bn",
             lambda u=u, w=w: cell(u, w, "net_revenue_change_bn"), SIGNED1, gr)
        emit(f"genGridRev{['Zero','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten'][u]}"
             f"{['Zero','One','Two','Three','Four','Five'][w]}Pct",
             lambda u=u, w=w: cell(u, w, "net_revenue_change_pct_of_receipts"), SIGNED1, gr)
    emit("genGridCapOnlyRevBn", lambda: cell(0, 0, "net_revenue_change_bn"), "{:.1f}", gr)
    emit("genGridCapOnlyDispPct", lambda: cell(0, 0, "avg_disposable_income_change_pct"), SIGNED1, gr)
    emit("genGridGiniPositiveCells", lambda: int((csv(gr)["gini_change_pp"] > 0).sum()), "{:d}", gr)

    def argmin_cell(col):
        g = csv(gr)
        r = g.loc[g[col].idxmin()]
        return f"{int(r.unemployment_pct)} per cent displacement, {int(r.wage_pct)} per cent wage growth"
    emit("genGridGiniMinCell", lambda: argmin_cell("gini_change_pp"), "{}", gr)
    emit("genGridDispZeroLine",
         lambda: cell(7, 3, "avg_disposable_income_change_pct"), SIGNED1, gr)

    gd = "appendix/grid_deciles_capital.csv"

    def gdf(capital):
        g = csv(gd)
        return g[g.capital_shock == capital]
    emit("genAppGridDecileMaxPct",
         lambda: gdf(True)[[f"decile{d}_change_pct" for d in range(1, 11)]].max().max(), SIGNED1, gd)
    emit("genAppGridDecileMinPct",
         lambda: gdf(True)[[f"decile{d}_change_pct" for d in range(1, 11)]].min().min(), SIGNED1, gd)
    emit("genAppGridHarshDOnePct",
         lambda: -float(gdf(True).query("unemployment_pct == 10 and wage_pct == 0")["decile1_change_pct"].iloc[0]),
         "{:.1f}", gd)
    emit("genAppGridHarshDTenPct",
         lambda: -float(gdf(True).query("unemployment_pct == 10 and wage_pct == 0")["decile10_change_pct"].iloc[0]),
         "{:.1f}", gd)
    emit("genAppGridNoCapGiniPositive", lambda: int((gdf(False)["gini_change_pp"] > 1e-9).sum()), "{:d}", gd)
    emit("genAppGridNoCapGiniMaxPp", lambda: gdf(False)["gini_change_pp"].max(), "{:.2f}", gd)
    emit("genAppGridNoCapGiniMinPp", lambda: gdf(False)["gini_change_pp"].min(), SIGNED2, gd)

    # --- appendix descriptives --------------------------------------------
    bd = "appendix/baseline_distributions.csv"
    for col, N in [("b1_market_income_less_capital", "Market"), ("b2_capital_income", "Capital"),
                   ("b3_benefits", "Benefits"), ("b4_tax_and_ni", "TaxNi"), ("b5_disposable_income", "Disposable")]:
        emit(f"genBase{N}Bn", lambda col=col: csv(bd)[col].sum(), "{:,.0f}", bd)
    jl = "appendix/job_loss_by_major_group.csv"

    def jobloss_rows():
        d = csv(jl)
        titles = {1: "Managers, directors and senior officials", 2: "Professional occupations",
                  3: "Associate professional occupations", 4: "Administrative and secretarial occupations",
                  5: "Skilled trades occupations", 6: "Caring, leisure and other service occupations",
                  7: "Sales and customer service occupations", 8: "Process, plant and machine operatives",
                  9: "Elementary occupations"}
        return "\n".join(row_tex([f"{int(r.soc_major_group)} {titles[int(r.soc_major_group)]}",
                                  m(r.c_aioe, "{:.2f}"), f"{r.employment_m:.2f}", f"{r.job_loss_pct:.1f}"])
                         for r in d.itertuples())
    emit("genJobLossRows", jobloss_rows, "{}", jl)
    emit("genJobLossEmployeesM", lambda: csv(jl)["employment_m"].sum(), "{:.1f}", jl)
    b7 = "appendix/b7_uniform_vs_ai_decile.csv"
    emit("genBSevenAiDTenPct", lambda: -csv(b7).set_index("decile").loc[10, "ai_shock_pct"], "{:.1f}", b7)
    emit("genBSevenUniDTenPct", lambda: -csv(b7).set_index("decile").loc[10, "uniform_shock_pct"], "{:.1f}", b7)
    for dec, D in [(8, "Eight"), (9, "Nine")]:
        emit(f"genBSevenAiD{D}SignedPct",
             lambda dec=dec: csv(b7).set_index("decile").loc[dec, "ai_shock_pct"], SIGNED1, b7)
        emit(f"genBSevenUniD{D}SignedPct",
             lambda dec=dec: csv(b7).set_index("decile").loc[dec, "uniform_shock_pct"], SIGNED1, b7)

    # --- gender ------------------------------------------------------------
    ge = "appendix/gender_incidence.json"
    for key, N, fmt, scale in [("female_mean_exposure", "FemaleExposure", "{:.2f}", 1),
                               ("male_mean_exposure", "MaleExposure", "{:.2f}", 1),
                               ("female_displacement_rate_mean", "FemaleRatePct", "{:.1f}", 100),
                               ("male_displacement_rate_mean", "MaleRatePct", "{:.1f}", 100),
                               ("female_share_of_employment", "FemaleEmpSharePct", "{:.1f}", 100),
                               ("female_share_of_displaced_mean", "FemaleDispSharePct", "{:.1f}", 100),
                               ("female_income_change_pct", "FemaleIncomePct", "{:.2f}", 1),
                               ("male_income_change_pct", "MaleIncomePct", "{:.2f}", 1)]:
        emit(f"genGender{N}", lambda key=key, scale=scale: jload(ge)[key] * scale, fmt, ge)

    # --- caseloads ---------------------------------------------------------
    cs = "caseloads/summary.csv"

    def cl(scn, col):
        return float(csv(cs).set_index("scenario").loc[scn, col])
    emit("genCaseloadNewUcBenunitsK", lambda: cl("central", "new_uc_benunits_thousands"), "{:,.0f}", cs)
    emit("genCaseloadExitUcBenunitsK", lambda: cl("central", "exiting_uc_benunits_thousands"), "{:,.0f}", cs)
    emit("genCaseloadNewUcHouseholdsK", lambda: cl("central", "new_uc_households_thousands"), "{:,.0f}", cs)
    emit("genCaseloadUcBaselineBn", lambda: cl("central", "uc_spend_baseline_bn"), "{:.1f}", cs)
    emit("genCaseloadHousingBn", lambda: jload("caseloads/central.json")["uc_housing_element_gross_entitlement_change_bn"],
         "{:.1f}", "caseloads/central.json")
    emit("genCaseloadSharePct", lambda: 100 * cl("central", "uc_spend_change_bn") / 334.0, "{:.1f}", cs)
    for scn, N in [("incidence_junior", "Junior"), ("incidence_uniform", "Uniform")]:
        emit(f"genCaseload{N}NetK", lambda scn=scn: cl(scn, "net_new_uc_benunits_thousands"), "{:,.0f}", cs)
        emit(f"genCaseload{N}SpendBn", lambda scn=scn: cl(scn, "uc_spend_change_bn"), "{:.1f}", cs)

    # --- policy ------------------------------------------------------------
    ps = "policy/summary.csv"
    pol_labels = [("R1_wage_insurance", "R1 Wage insurance"), ("R2_uc_circuit_breaker", r"R2 UC allowance $+20\%$"),
                  ("R3_cap_suspension_taper_cut", r"R3 Cap suspension $+$ taper cut")]

    def policy_rows():
        d = csv(ps)
        d = d[d.family == "exposure"].set_index("reform")
        return "\n".join(row_tex([
            lab, f"{d.loc[k, 'gross_cost_bn']:.1f}", m(d.loc[k, "poverty_change_bhc_pp"], SIGNED2),
            m(d.loc[k, "poverty_change_ahc_pp"], SIGNED2), m(d.loc[k, "gini_change_pp"], SIGNED2),
            f"{d.loc[k, 'cost_per_pp_bhc_bn']:.1f}", f"{d.loc[k, 'cost_per_pp_ahc_bn']:.1f}"])
            for k, lab in pol_labels)
    emit("genPolicyRows", policy_rows, "{}", ps)

    def pol(reform, family, col):
        d = csv(ps)
        return float(d[(d.reform == reform) & (d.family == family)][col].iloc[0])
    emit("genRoneMeanTransferGbp", lambda: pol("R1_wage_insurance", "exposure", "mean_transfer_per_displaced_gbp"),
         "{:,.0f}", ps)
    emit("genRoneDisplacedM", lambda: pol("R1_wage_insurance", "exposure", "displaced_weighted_m"), "{:.2f}", ps)
    emit("genRoneJuniorCostPerPpAhcBn", lambda: pol("R1_wage_insurance", "junior", "cost_per_pp_ahc_bn"), "{:.1f}", ps)
    emit("genRoneUniformCostPerPpAhcBn", lambda: pol("R1_wage_insurance", "uniform", "cost_per_pp_ahc_bn"), "{:.1f}", ps)
    emit("genRoneCostMinFamBn", lambda: min(pol("R1_wage_insurance", f, "gross_cost_bn")
                                            for f in ("exposure", "junior", "uniform")), "{:.1f}", ps)
    emit("genRoneCostMaxFamBn", lambda: max(pol("R1_wage_insurance", f, "gross_cost_bn")
                                            for f in ("exposure", "junior", "uniform")), "{:.1f}", ps)
    emit("genRoneToRtwoPovRatio", lambda: pol("R1_wage_insurance", "exposure", "poverty_change_bhc_pp")
         / pol("R2_uc_circuit_breaker", "exposure", "poverty_change_bhc_pp"), "{:.1f}", ps)
    emit("genRoneToRtwoCostRatio", lambda: pol("R1_wage_insurance", "exposure", "gross_cost_bn")
         / pol("R2_uc_circuit_breaker", "exposure", "gross_cost_bn"), "{:.1f}", ps)
    emit("genRoneToRthreeCostRatio", lambda: pol("R1_wage_insurance", "exposure", "gross_cost_bn")
         / pol("R3_cap_suspension_taper_cut", "exposure", "gross_cost_bn"), "{:.1f}", ps)
    pmc = "robustness/policy_monte_carlo.json"
    emit("genRoneJuniorMcCostMeanBn",
         lambda: jload(pmc)["R1_wage_insurance_junior"]["exchequer_cost_bn"]["mean"], "{:.1f}", pmc)
    emit("genRoneUniformMcCostMeanBn",
         lambda: jload(pmc)["R1_wage_insurance_uniform"]["exchequer_cost_bn"]["mean"], "{:.1f}", pmc)
    # seed 0's rank among the 50 exposure-family draws (1 = smallest)
    _idf = "robustness/incidence_draws_five.csv"

    def seed0_rank(col):
        d = csv(_idf)
        d = d[d["family"] == "exposure"]
        return int((d[col] < d.loc[d["seed"] == 0, col].iloc[0]).sum() + 1)

    for col, N in [("poverty_change_bhc_pp", "PovBhc"), ("poverty_change_ahc_pp", "PovAhc"),
                   ("gini_change_pp", "Gini"), ("exchequer_cost_bn", "Cost")]:
        emit(f"genSeedZeroRank{N}", lambda col=col: seed0_rank(col), "{:d}", _idf)
    emit("genRoneMcPovBhcAvertedPp", lambda: -jload(pmc)["R1_wage_insurance_exposure"]["poverty_change_bhc_pp"]["mean"],
         "{:.2f}", pmc)
    emit("genRoneMcPovBhcAvertedSdPp", lambda: jload(pmc)["R1_wage_insurance_exposure"]["poverty_change_bhc_pp"]["sd"],
         "{:.2f}", pmc)
    dt = "robustness/duration_takeup_sensitivity.json"
    emit("genDurTakeupDraws", lambda: jload(dt)["n_draws"], "{:d}", dt)

    # --- tax composition ---------------------------------------------------
    tc = "tax_composition/composition_grid.csv"

    def comp(phi, col):
        g = csv(tc)
        return float(g[(g.unemployment_pct == 7) & (g.phi == phi)][col].iloc[0])
    emit("genCompWageBillBn", lambda: comp(0.5, "w_lost_bn"), "{:.1f}", tc)
    emit("genCompEffRatePct", lambda: 100 * comp(0.5, "effective_labour_tax_rate"), "{:.1f}", tc)
    emit("genCompLabourTaxBn", lambda: comp(0.5, "labour_tax_lost_bn"), "{:.1f}", tc)
    emit("genCompPhiZeroBn", lambda: -comp(0.5, "microsim_net_revenue_change_bn"), "{:.1f}", tc)
    emit("genCompPhiOneBn", lambda: -comp(1.0, "net_revenue_change_with_ct_bn"), "{:.1f}", tc)
    emit("genCompPhiOneGapBn", lambda: -comp(1.0, "delta_vs_full_labour_taxation_bn"), "{:.1f}", tc)
    rc = "tax_composition/recycling_case.json"
    emit("genRecyclingPovBhcPp", lambda: jload(rc)["recycling_minus_central"]["poverty_bhc_pp"], SIGNED2, rc)
    emit("genRecyclingPovAhcPp", lambda: jload(rc)["recycling_minus_central"]["poverty_ahc_pp"], SIGNED2, rc)

    # --- recession backcast ------------------------------------------------
    rb = "robustness/recession_backcast.json"

    def rbmean(key):
        return float(np.mean([d[key] for d in jload(rb)["draws"]]))
    emit("genBackcastPovBhcPp", lambda: rbmean("poverty_change_bhc_pp"), SIGNED2, rb)
    emit("genBackcastPovAhcPp", lambda: rbmean("poverty_change_ahc_pp"), SIGNED2, rb)
    emit("genBackcastRelPovPp", lambda: rbmean("relative_poverty_change_bhc_pp"), SIGNED2, rb)
    emit("genBackcastGiniPp", lambda: rbmean("gini_change_pp"), SIGNED2, rb)
    emit("genBackcastPerPointPp", lambda: rbmean("poverty_change_bhc_pp") / 2.6, SIGNED2, rb)
    emit("genUniformPerPointPp",
         lambda: jload("robustness/incidence_monte_carlo.json")["uniform"]["poverty_change_bhc_pp"]["mean"] / 7,
         SIGNED2, "robustness/incidence_monte_carlo.json")

    # --- dividend coverage and channel split -------------------------------
    dv = "robustness/dividend_coverage.json"
    emit("genDivMicrocosmBn", lambda: jload(dv)["microcosm_dividends_2026_bn"], "{:.1f}", dv)
    emit("genDivSpiBn", lambda: jload(dv)["spi_dividends_2026_bn"], "{:.1f}", dv)
    emit("genDivRatioPct", lambda: 100 * (jload(dv)["microcosm_to_spi_ratio"] - 1), "{:.0f}", dv)
    emit("genDivRatioAbsPct", lambda: abs(100 * (jload(dv)["microcosm_to_spi_ratio"] - 1)), "{:.0f}", dv)
    emit("genDivRatioDirection",
         lambda: "above" if jload(dv)["microcosm_to_spi_ratio"] >= 1 else "below", "{}", dv)
    emit("genDivHoldersM", lambda: jload(dv)["microcosm_dividend_holders_m"], "{:.1f}", dv)
    emit("genDivScaleFactor", lambda: jload(dv)["scale_factor"], "{:.3f}", dv)
    emit("genDivDraws", lambda: jload(dv)["draws"], "{:d}", dv)
    for run, N in [("central", "Central"), ("spi_scaled", "Spi")]:
        emit(f"genDiv{N}CostMeanBn", lambda run=run: jload(dv)[run]["exchequer_cost_bn"]["mean"], "{:.1f}", dv)
        emit(f"genDiv{N}CostSdBn", lambda run=run: jload(dv)[run]["exchequer_cost_bn"]["sd"], "{:.1f}", dv)
        emit(f"genDiv{N}PovBhcMeanPp", lambda run=run: jload(dv)[run]["poverty_change_bhc_pp"]["mean"], "{:.2f}", dv)
        emit(f"genDiv{N}GiniMeanPp", lambda run=run: jload(dv)[run]["gini_change_pp"]["mean"], "{:.2f}", dv)
    emit("genDivDiffCostBn", lambda: jload(dv)["paired_difference_spi_minus_central"]["exchequer_cost_bn"]["mean"],
         SIGNED1, dv)
    emit("genDivDiffGiniPp", lambda: jload(dv)["paired_difference_spi_minus_central"]["gini_change_pp"]["mean"],
         SIGNED2, dv)
    for ch, N in [("displacement", "Disp"), ("wage", "Wage"), ("capital", "Capital")]:
        emit(f"genChannel{N}CostBn", lambda ch=ch: jload(dv)["channels_seed0"][ch]["exchequer_cost_bn"], SIGNED1, dv)
        emit(f"genChannel{N}GiniPp", lambda ch=ch: jload(dv)["channels_seed0"][ch]["gini_change_pp"], SIGNED2, dv)
        emit(f"genChannel{N}PovBhcPp", lambda ch=ch: jload(dv)["channels_seed0"][ch]["poverty_change_bhc_pp"], SIGNED2, dv)
    emit("genChannelCapitalDivTaxBn", lambda: jload(dv)["channels_seed0"]["capital"]["dividend_tax_change_bn"],
         "{:.1f}", dv)
    emit("genChannelCapitalSpiCostBn", lambda: jload(dv)["capital_channel_seed0_spi_scaled"]["exchequer_cost_bn"],
         SIGNED1, dv)
    emit("genChannelSumCostBn", lambda: jload(dv)["channels_seed0_sum_cost_bn"], "{:.1f}", dv)

    # --- quota realisation (seed-0 figures carry their realised rate) ------
    for rel, P in [("central.json", "Central"), ("central_youth_tilted.json", "Youth")]:
        emit(f"gen{P}RealisedRatePct", lambda rel=rel: 100 * jload(rel)["realised_displacement_rate"],
             "{:.2f}", rel)
        emit(f"gen{P}PrescribedRatePct", lambda rel=rel: 100 * jload(rel)["displacement_rate"],
             "{:.0f}", rel)
    for fam, Fam in FAMILY_MACRO.items():
        emit(f"genSeedZero{Fam}RealisedRatePct",
             lambda fam=fam: 100 * float(csv("incidence/summary_five.csv").set_index("family")
                                         .loc[fam, "realised_displacement_rate"]), "{:.2f}",
             "incidence/summary_five.csv")
    for stat, S in [("mean", "Mean"), ("min", "Min"), ("max", "Max"), ("sd", "Sd")]:
        emit(f"genCentralMcRealisedRate{S}Pct",
             lambda stat=stat: 100 * jload(mc)["realised_displacement_rate"][stat], "{:.2f}", mc)
    def employees_m():
        return jload("central.json")["employees_weighted"] / 1e6
    for rel, names, pre in [(ma, lam_names, "Mixed"), (sw, sw_names, "Survivor")]:
        for k, N, _ in names:
            emit(f"gen{pre}{N}RealisedRatePct",
                 lambda rel=rel, k=k: 100 * csv(rel).set_index("scenario").loc[k, "displaced_weighted_m"]
                 / employees_m(), "{:.2f}", rel)
    for fam, Fam in [("exposure", "Exposure"), ("junior", "Junior"), ("uniform", "Uniform")]:
        emit(f"genRone{Fam}RealisedRatePct",
             lambda fam=fam: 100 * pol("R1_wage_insurance", fam, "displaced_weighted_m") / employees_m(),
             "{:.2f}", ps)
    emit("genChannelSeedZeroRealisedRatePct",
         lambda: 100 * jload(dv)["channels_seed0"]["displacement"]["displaced_weighted_m"] / employees_m(),
         "{:.2f}", dv)
    emit("genGridSevenRealisedRatePct",
         lambda: 100 * float(csv(gr).query("unemployment_pct == 7 and wage_pct == 0")
                             ["realised_displacement_rate"].iloc[0]), "{:.2f}", gr)

    # --- decile-1 ranking sensitivity (20-draw means) ----------------------
    rk = "appendix/decile_ranking_sensitivity.csv"
    rankings = [("hbai", "Hbai"), ("pre_pension", "PrePension"), ("hbai_excl_large_ppc", "Excl")]

    def rank(r, d, col):
        x = csv(rk)
        return float(x[(x.ranking == r) & (x.decile == d)][col].iloc[0])
    for r, R_ in rankings:
        for d, D in [(1, "One"), (2, "Two"), (10, "Ten")]:
            emit(f"genDecileRank{R_}D{D}SignedPct", lambda r=r, d=d: rank(r, d, "disposable_change_pct"),
                 SIGNED2, rk)
            emit(f"genDecileRank{R_}D{D}SignedGbp", lambda r=r, d=d: rank(r, d, "per_capita_change_gbp"),
                 "{:+,.0f}", rk)
        emit(f"genDecileRank{R_}DOneLoPct", lambda r=r: rank(r, 1, "ci_low"), SIGNED2, rk)
        emit(f"genDecileRank{R_}DOneHiPct", lambda r=r: rank(r, 1, "ci_high"), SIGNED2, rk)
    emit("genDecileRankExclHouseholds", lambda: int(csv(rk)["excluded_households_rows"].iloc[0]), "{:,d}", rk)
    emit("genDecileRankExclPersonsK", lambda: 1000 * float(csv(rk)["excluded_persons_m"].iloc[0]), "{:,.0f}", rk)

    def d1_verdict():
        vals = [rank(r, 1, "disposable_change_pct") for r, _ in rankings]
        lows = [rank(r, 1, "ci_low") for r, _ in rankings]
        highs = [rank(r, 1, "ci_high") for r, _ in rankings]
        same_sign = all(v > 0 for v in vals) or all(v < 0 for v in vals)
        separated = all(lo > 0 for lo in lows) or all(hi < 0 for hi in highs)
        if same_sign and separated:
            return "keeps its sign under every ranking"
        return "is not robust to how households are ranked"
    # text macro: what may be said about decile 1 (never "gains" on its own)
    emit("genDecileOneRobustness", d1_verdict, "{}", rk)
    emit("genDecileRankLargePpcFloorGbp", lambda: 10_000, "{:,d}", rk)

    # --- headline cost by component and basis (50-draw means) -------------
    cd = "robustness/central_cost_decomposition.json"
    for key, N in [("total", "Total"), ("income_tax", "IncomeTax"), ("dividend_tax", "DividendTax"),
                   ("savings_tax", "SavingsTax"), ("other_income_tax", "OtherIncomeTax"),
                   ("employee_ni", "EmployeeNi"), ("employer_ni", "EmployerNi"),
                   ("universal_credit", "Uc"), ("childcare", "Childcare"), ("other", "Other"),
                   ("excluding_employer_ni", "ExclEmployerNi"), ("narrow_cash", "NarrowCash"),
                   ("gov_balance_minus_narrow_cash", "BasisGap")]:
        emit(f"genCost{N}SignedBn", lambda key=key: jload(cd)[key]["mean"], SIGNED1, cd)
        emit(f"genCost{N}SdBn", lambda key=key: jload(cd)[key]["sd"], "{:.1f}", cd)
    emit("genCostEmployerNiSharePct",
         lambda: 100 * jload(cd)["employer_ni"]["mean"] / jload(cd)["total"]["mean"], "{:.0f}", cd)

    # --- channel split, 20 paired draws ------------------------------------
    for ch, N in [("displacement", "Disp"), ("wage", "Wage"), ("capital", "Capital")]:
        emit(f"genChannelMc{N}CostSignedBn", lambda ch=ch: jload(dv)["channels"][ch]["exchequer_cost_bn"]["mean"],
             SIGNED1, dv)
        emit(f"genChannelMc{N}PovBhcSignedPp",
             lambda ch=ch: jload(dv)["channels"][ch]["poverty_change_bhc_pp"]["mean"], SIGNED2, dv)
        emit(f"genChannelMc{N}GiniSignedPp",
             lambda ch=ch: jload(dv)["channels"][ch]["gini_change_pp"]["mean"], SIGNED2, dv)
    emit("genChannelMcSumCostSignedBn", lambda: jload(dv)["channels_sum"]["exchequer_cost_bn"], SIGNED2, dv)
    emit("genChannelMcInteractionCostSignedBn",
         lambda: jload(dv)["channels_interaction"]["exchequer_cost_bn"], SIGNED2, dv)
    emit("genChannelMcCentralCostSignedBn", lambda: jload(dv)["central"]["exchequer_cost_bn"]["mean"],
         SIGNED2, dv)
    emit("genChannelMcExclCapitalCostSignedBn",
         lambda: jload(dv)["central"]["exchequer_cost_bn"]["mean"]
         - jload(dv)["channels"]["capital"]["exchequer_cost_bn"]["mean"], SIGNED1, dv)

    # --- capital-income coverage: banded dividends, savings ----------------
    emit("genDivTaxpayerBn", lambda: jload(dv)["microcosm_dividends_taxpayers_2026_bn"], "{:.1f}", dv)
    emit("genDivBelowThresholdBn",
         lambda: jload(dv)["coverage"]["dividend_income"]["microcosm_below_threshold_bn"], "{:.2f}", dv)
    emit("genDivTopBandMicrocosmBn",
         lambda: jload(dv)["scaling"]["div_banded"]["bands"][-1]["microcosm_bn"], "{:.2f}", dv)
    emit("genDivTopBandSpiBn", lambda: jload(dv)["scaling"]["div_banded"]["bands"][-1]["spi_bn"], "{:.2f}", dv)
    emit("genDivTopBandFactor", lambda: jload(dv)["scaling"]["div_banded"]["bands"][-1]["factor"], "{:.2f}", dv)
    emit("genSavMicrocosmBn", lambda: jload(dv)["coverage"]["savings_interest_income"]["microcosm_all_bn"],
         "{:.1f}", dv)
    emit("genSavTaxpayerBn", lambda: jload(dv)["coverage"]["savings_interest_income"]["microcosm_taxpayers_bn"],
         "{:.1f}", dv)
    emit("genSavSpiBn", lambda: jload(dv)["coverage"]["savings_interest_income"]["spi_bn"], "{:.1f}", dv)
    emit("genSavScaleFactor", lambda: jload(dv)["savings_scale_factor"], "{:.3f}", dv)
    for run, N in [("div_uniform", "DivUniform"), ("div_banded", "DivBanded"),
                   ("savings_uniform", "SavUniform")]:
        emit(f"genCov{N}CostMeanBn", lambda run=run: jload(dv)[run]["exchequer_cost_bn"]["mean"], "{:.1f}", dv)
        emit(f"genCov{N}CostSdBn", lambda run=run: jload(dv)[run]["exchequer_cost_bn"]["sd"], "{:.1f}", dv)
        emit(f"genCov{N}PovBhcSignedPp", lambda run=run: jload(dv)[run]["poverty_change_bhc_pp"]["mean"],
             SIGNED2, dv)
        emit(f"genCov{N}GiniSignedPp", lambda run=run: jload(dv)[run]["gini_change_pp"]["mean"], SIGNED2, dv)
        pdk = f"paired_difference_{run}_minus_central"
        emit(f"genCov{N}DiffCostSignedBn", lambda pdk=pdk: jload(dv)[pdk]["exchequer_cost_bn"]["mean"],
             SIGNED1, dv)
        emit(f"genCov{N}DiffGiniSignedPp", lambda pdk=pdk: jload(dv)[pdk]["gini_change_pp"]["mean"],
             SIGNED2, dv)
        emit(f"genCov{N}DiffPovBhcSignedPp", lambda pdk=pdk: jload(dv)[pdk]["poverty_change_bhc_pp"]["mean"],
             SIGNED2, dv)
        emit(f"genCov{N}CapitalCostSignedBn",
             lambda run=run: jload(dv)[f"{run}_channel_capital"]["exchequer_cost_bn"], SIGNED1, dv)

    # --- tax composition: capital-off basis --------------------------------
    emit("genCompPhiZeroGovSignedBn", lambda: comp(0.5, "microsim_gov_balance_change_bn"), SIGNED1, tc)

    # --- data coverage (Microcosm occupation) -------------------------------
    oc = "robustness/occupation_vs_ashe.csv"
    emit("genOccMaxAbsDiffPp", lambda: csv(oc)["diff_pp"].abs().max(), "{:.1f}", oc)
    # simulation year label (uk_ai_study.data.PERIOD = PolicyEngine period)
    from uk_ai_study.data import PERIOD as _P
    emit("genSimTaxYear", f"{_P}--{(_P + 1) % 100:02d}", "{}", "uk_ai_study.data.PERIOD")
    ov = "robustness/occupation_coverage.json"
    emit("genDataHouseholds", lambda: jload(ov)["households_rows"], "{:,d}", ov)
    emit("genDataPersons", lambda: jload(ov)["persons_rows"], "{:,d}", ov)
    emit("genDataPopulationM", lambda: jload(ov)["population_m"], "{:.1f}", ov)
    emit("genDataEmployeesM", lambda: jload(ov)["employees_m"], "{:.1f}", ov)
    emit("genDataSelfEmployedM",
         lambda: jload("next_runs/obr_benchmark.json")["labour_force_components"]["self_employed_m"],
         "{:.1f}", "next_runs/obr_benchmark.json")
    emit("genDataEmployeeRows", lambda: jload(ov)["employees_rows"], "{:,d}", ov)
    emit("genDataEmployeesSocPct", lambda: 100 * jload(ov)["employees_with_major_group_share"], "{:.1f}", ov)
    emit("genDataEmployeeKishN", lambda: jload(ov)["employee_kish_effective_n"], "{:,.0f}", ov)



# ---------------------------------------------------------------------------
# Fiscal Studies revision (13 Nov 2026): break-even values, factor-income
# account, absorption rates, cost per displaced worker, the count-adjusted
# index comparison and the 50-draw tables. Pure arithmetic on existing
# results (analysis/revision_accounting.py); no simulation.
# ---------------------------------------------------------------------------
import revision_accounting as ra  # noqa: E402

#: (phi, UK-household share) cells of the factor-income account table: the
#: limits only, because no source fixes a value in between. At phi = 0 there
#: is no profit, so the share does not matter.
FACTOR_CELLS = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]
FACTOR_TAGS = {(0.0, 0.0): "PhiZero", (1.0, 0.0): "PhiOneShareZero", (1.0, 1.0): "PhiOneShareOne"}
#: the main case's choice for the paid-out share of post-tax profit (no source)
FACTOR_PAYOUT = 0.5


def _seed0_runs():
    return csv("robustness/dividend_coverage_draws.csv").query("seed == 0").set_index("run")


def _factor(phi, share):
    dv = jload("robustness/dividend_coverage.json")
    s0 = _seed0_runs()
    wm = jload("wage_margin_central.json")
    sw = csv("robustness/survivor_wage_grid.csv")
    W = wm["gross_cut_realised"] / 1e9
    S = ra.survivor_gain_bn(sw, W, wm["gross_cut_share_target"])
    cc = csv("robustness/central_cost_components_draws.csv").set_index("seed")
    return ra.factor_account(
        wage_bill_lost_bn=W, survivor_gain_bn=S, employer_ni_net_bn=float(cc.loc[0, "employer_ni"]),
        dividends_bn=dv["coverage"]["dividend_income"]["microcosm_all_bn"],
        interest_bn=dv["coverage"]["savings_interest_income"]["microcosm_all_bn"],
        channel_disp_bn=float(s0.loc["channel_displacement", "exchequer_cost_bn"]),
        channel_wage_bn=float(s0.loc["channel_wage", "exchequer_cost_bn"]),
        channel_capital_bn=float(s0.loc["channel_capital", "exchequer_cost_bn"]),
        central_cost_bn=float(s0.loc["central", "exchequer_cost_bn"]),
        dividend_tax_on_uplift_bn=float(s0.loc["channel_capital", "dividend_tax_change_bn"]),
        phi=phi, payout=FACTOR_PAYOUT, uk_household_share=share)


def emit_revision() -> None:
    dv = "robustness/dividend_coverage.json"
    sw = "robustness/survivor_wage_grid.csv"
    d5 = "robustness/incidence_draws_five.csv"
    mc = "robustness/central_monte_carlo.json"

    # --- Monte Carlo standard errors of the 50-draw means ------------------
    emit("genCentralMcCostSeBn", lambda: jload(mc)["exchequer_cost_bn"]["mcse"], "{:.2f}", mc)
    emit("genCentralMcPovBhcSePp", lambda: jload(mc)["poverty_change_bhc_pp"]["mcse"], "{:.2f}", mc)
    emit("genCentralMcGiniSePp", lambda: jload(mc)["gini_change_pp"]["mcse"], "{:.2f}", mc)
    emit("genCentralMcDrawSdCostBn", lambda: jload(mc)["exchequer_cost_bn"]["sd"], "{:.1f}", mc)

    # --- B9 break-even values ------------------------------------------------
    bw = "robustness/breakeven_wage_draws.json"
    emit("genBeWagePct", lambda: jload(bw)["breakeven_wage_pct"], "{:.1f}", bw)
    emit("genBeWageSeedZeroPct", lambda: ra.breakeven_survivor_wage(csv(sw)), "{:.1f}", sw)

    def be_cap():
        d = jload(dv)
        return ra.breakeven_capital(d["central"]["exchequer_cost_bn"]["mean"],
                                    d["channels"]["capital"]["exchequer_cost_bn"]["mean"])
    emit("genBeCapitalPp", lambda: be_cap()["pp"], "{:.2f}", dv)
    emit("genBeCapitalUpliftPct", lambda: be_cap()["uplift_pct"], "{:.0f}", dv)
    emit("genBeCapitalNoCapCostBn", lambda: be_cap()["cost_without_capital_bn"], "{:.1f}", dv)
    emit("genCapitalScalePct", lambda: 100 * ra.CAPITAL_SCALE, "{:.1f}", "revision_accounting.py")

    def be_dur():
        d = csv(d5)
        full = d[(d.family == "exposure") & (d.seed < 20)]["exchequer_cost_bn"].mean()
        half = jload("robustness/duration_takeup_sensitivity.json")[
            "half_earnings_retention"]["results"]["exchequer_cost_bn"]["mean"]
        return ra.breakeven_duration(full, half)
    emit("genBeDurMonths", lambda: be_dur()["months_out_of_work"], "{:.1f}",
         "robustness/duration_takeup_sensitivity.json")

    # --- B10 factor-income account (seed 0) --------------------------------
    one = lambda k: _factor(1.0, 1.0)[k]  # noqa: E731 (flows that do not vary with phi/share)
    emit("genFaWageBillBn", lambda: one("wage_bill_lost_bn"), "{:.1f}", "wage_margin_central.json")
    emit("genFaSurvivorGainBn", lambda: one("survivor_gain_bn"), "{:.1f}", sw)
    emit("genFaNetLabourBn", lambda: one("net_labour_income_lost_bn"), "{:.1f}", sw)
    emit("genFaCapUpliftBn", lambda: one("capital_uplift_assumed_bn"), "{:.1f}", dv)
    emit("genFaDivUpliftBn", lambda: one("dividend_uplift_assumed_bn"), "{:.1f}", dv)
    emit("genFaIntUpliftBn", lambda: one("interest_uplift_assumed_bn"), "{:.1f}", dv)
    emit("genFaDivTaxRatePct", lambda: 100 * one("dividend_tax_rate"), "{:.0f}", dv)
    emit("genFaEmployerNiBn", lambda: one("employer_ni_net_bn"), "{:.1f}",
         "robustness/central_cost_components_draws.csv")
    emit("genFaPayoutPct", lambda: 100 * FACTOR_PAYOUT, "{:.0f}", "emit_tex_values.py")
    emit("genFaHeadlineSeedZeroBn", lambda: one("headline_cost_bn"), "{:.1f}", dv)
    for phi, share in FACTOR_CELLS:
        tag = FACTOR_TAGS[(phi, share)]
        emit(f"genFaClosed{tag}SignedBn", lambda phi=phi, share=share: _factor(phi, share)["closed_cost_bn"],
             SIGNED1, dv)
    emit("genFaProfitsPhiOneBn", lambda: _factor(1.0, 1.0)["profits_bn"], "{:.1f}", dv)
    emit("genFaCtPhiOneBn", lambda: _factor(1.0, 1.0)["corporation_tax_bn"], "{:.1f}", dv)
    emit("genFaHhDivPhiOneShareOneBn", lambda: _factor(1.0, 1.0)["household_dividends_bn"], "{:.1f}", dv)

    # The closed cost is linear in phi: the phi at which it equals a target
    # (the seed-0 central cost, or zero), by UK-household share.
    def phi_at(target, share):
        c0, c1 = _factor(0.0, share)["closed_cost_bn"], _factor(1.0, share)["closed_cost_bn"]
        return (c0 - target) / (c0 - c1)
    emit("genFaPhiCentralShareOne", lambda: phi_at(one("headline_cost_bn"), 1.0), "{:.2f}", dv)
    emit("genFaPhiZeroShareOne", lambda: phi_at(0.0, 1.0), "{:.2f}", dv)
    # dividend uplift of the central scenario beyond the closed account's maximum
    emit("genFaDivUnfinancedBn", lambda: one("dividend_uplift_assumed_bn") - _factor(1.0, 1.0)["household_dividends_bn"],
         "{:.1f}", dv)

    def factor_rows():
        out = []
        for phi, share in FACTOR_CELLS:
            a = _factor(phi, share)
            out.append(row_tex([
                f"{phi:.0f}", f"{share:.0f}" if phi else "--", f"{a['profits_bn']:.1f}", f"{a['corporation_tax_bn']:.1f}",
                f"{a['household_dividends_bn']:.1f}", f"{a['household_dividend_tax_bn']:.1f}",
                m(a["closed_cost_bn"], "{:.1f}")]))
        return "\n".join(out)
    emit("genFactorRows", factor_rows, "{}", dv)

    # --- B11 absorption and cost per displaced worker -----------------------
    def absorb():
        wm = jload("wage_margin_central.json")
        cg = csv("tax_composition/composition_grid.csv")
        r7 = cg[(cg.unemployment_pct == 7)].iloc[0]
        return ra.absorption_rates(
            wage_bill_lost_bn=wm["gross_cut_realised"] / 1e9,
            disp_gov_balance_bn=-float(r7["microsim_gov_balance_change_bn"]),
            disp_narrow_cash_bn=-float(r7["microsim_net_revenue_change_bn"]),
            survivor_grid=csv(sw), gross_share=wm["gross_cut_share_target"])
    emit("genAbsJobGovPct", lambda: 100 * absorb()["job_loss_gov_balance"], "{:.0f}", sw)
    emit("genAbsJobHhPct", lambda: 100 * absorb()["job_loss_household"], "{:.0f}", sw)
    emit("genAbsWageGovPct", lambda: 100 * absorb()["wage_cut_gov_balance"], "{:.0f}", sw)
    # employer NI on the pay lost through job loss, read from the run (the
    # take-up runs displace the same seed-0 workers; employer NI does not
    # depend on benefit take-up)
    def job_employer_ni():
        d = csv("takeup/takeup_draws.csv")
        rows = d[d.scenario == "disp_only"]
        wage_bill = jload("wage_margin_central.json")["gross_cut_realised"] / 1e9
        if rows.empty or not np.allclose(rows.wage_bill_lost_bn.astype(float), wage_bill, rtol=1e-6):
            raise ValueError("disp_only wage bill differs from the absorption-rate wage bill")
        rates = -rows.employer_ni_change_bn.astype(float) / wage_bill
        if not np.allclose(rates, rates.iloc[0], rtol=1e-9):
            raise ValueError("employer NI differs across the take-up variants")
        return float(rates.iloc[0])
    emit("genAbsJobRestPct", lambda: 100 * job_employer_ni(), "{:.0f}", "takeup/takeup_draws.csv")
    dcd = "robustness/dividend_coverage_draws.csv"
    emit("genCostPerDisplacedGbp", lambda: round(ra.cost_per_displaced(csv(dcd))["mean_gbp"], -2), "{:,.0f}", dcd)
    emit("genCostPerDisplacedSdGbp", lambda: round(ra.cost_per_displaced(csv(dcd))["sd_gbp"], -2), "{:,.0f}", dcd)
    emit("genCostPerDisplacedDraws", lambda: ra.cost_per_displaced(csv(dcd))["draws"], "{:d}", dcd)

    def fam_per_worker(fam):
        d = jload(dv)["channels"]
        other = d["wage"]["exchequer_cost_bn"]["mean"] + d["capital"]["exchequer_cost_bn"]["mean"]
        return float(ra.family_displacement_cost_per_worker(csv(d5), other)[fam])
    for fam, Fam in FAMILY_MACRO.items():
        emit(f"genFamPerWorker{Fam}Gbp", lambda fam=fam: round(fam_per_worker(fam), -2), "{:,.0f}", d5)


    # --- OBR March 2026 benchmark constants (analysis/next_runs.py) ---------
    import next_runs as nr
    src = "next_runs.py (OBR EFO March 2026, Box 2.2 and para 6.18)"
    emit("genObrUnempBasePct", lambda: nr.OBR_UNEMPLOYMENT_BASE_PCT, "{:.1f}", src)
    emit("genObrUnempScenPct", lambda: nr.OBR_UNEMPLOYMENT_SCENARIO_PCT, "{:.1f}", src)
    emit("genObrBorrowingBn", lambda: nr.OBR_BORROWING_BN, "{:.0f}", src)
    emit("genObrReceiptsLostBn", lambda: nr.OBR_RECEIPTS_BN, "{:.0f}", src)
    emit("genObrWelfareAddedBn", lambda: nr.OBR_WELFARE_BN, "{:.0f}", src)
    emit("genObrUnempRisePp", lambda: nr.OBR_UNEMPLOYMENT_RISE_PP, "{:.1f}", src)
    emit("genObrImpliedDisplacedM",
         lambda: nr.OBR_BORROWING_BN * 1e9 / ra.cost_per_displaced(csv(dcd))["mean_gbp"] / 1e6, "{:.2f}", dcd)


    # --- B12 exposure-index comparison adjusted to the mean displaced count --
    ix = "robustness/index_sensitivity_full.json"

    def ix_adj(key, col):
        sl, mu = ra.count_slope(csv(d5), col)
        v = jload(ix)["results"][key]
        return ra.count_adjusted(v[col], v["displaced_weighted_m"], sl, mu)
    emit("genIndexSlopeCostBn", lambda: ra.count_slope(csv(d5), "exchequer_cost_bn")[0], "{:.1f}", d5)

    def slope_resid_sd():
        d = csv(d5)
        d = d[d["family"] == "exposure"]
        x, y = d["displaced_weighted_m"].to_numpy(), d["exchequer_cost_bn"].to_numpy()
        b, a = np.polyfit(x, y, 1)
        return float(np.std(y - (a + b * x), ddof=2))
    emit("genIndexSlopeResidSdBn", slope_resid_sd, "{:.1f}", d5)
    for key, N in [("c_aioe", "Caioe"), ("felten_aioe", "Felten"), ("eloundou_beta", "Eloundou"),
                   ("dsit_aioe", "DsitAioe"), ("dsit_llm", "DsitLlm")]:
        emit(f"genIndexAdj{N}CostBn", lambda key=key: ix_adj(key, "exchequer_cost_bn"), "{:.1f}", ix)
    emit("genIndexAdjCostMinBn", lambda: min(ix_adj(k, "exchequer_cost_bn") for k in jload(ix)["results"]),
         "{:.1f}", ix)
    emit("genIndexAdjCostMaxBn", lambda: max(ix_adj(k, "exchequer_cost_bn") for k in jload(ix)["results"]),
         "{:.1f}", ix)
    labels = [("c_aioe", "C-AIOE (benchmark)"), ("felten_aioe", "Felten AIOE"),
              ("eloundou_beta", "Eloundou beta"), ("dsit_aioe", "DfE all-AI"), ("dsit_llm", "DfE large language models")]

    def index_adj_rows():
        d = jload(ix)["results"]
        return "\n".join(row_tex([
            lab, f"{d[k]['displaced_weighted_m']:.2f}", m(d[k]["exchequer_cost_bn"], "{:.1f}"),
            m(ix_adj(k, "exchequer_cost_bn"), "{:.1f}"),
            m(ix_adj(k, "poverty_change_bhc_pp"), SIGNED2), m(ix_adj(k, "gini_change_pp"), SIGNED2),
            f"{d[k]['transition_share_decile1_pct']:.2f}", f"{d[k]['transition_share_decile10_pct']:.2f}"])
            for k, lab in labels)
    emit("genIndexAdjRows", index_adj_rows, "{}", ix)

    # --- 20-draw exposure-index comparison (dynamics track, PR #46) --------
    # Imported unchanged from branch dynamics-a-index-results; provenance in
    # the file's _metadata. Same data build and tax year as the paper.
    i20 = "robustness/index_runs_20draw_summary.json"
    i20_labels = [("c_aioe", "C-AIOE (benchmark)"), ("felten_aioe", "Felten AIOE"),
                  ("eloundou_beta", "Eloundou beta"), ("dsit_aioe", "DfE all-AI"),
                  ("dsit_llm", "DfE large language models"), ("ilo_genai_2025", "ILO generative AI")]

    def i20d(key):
        return jload(i20)["indices"][f"{key}|min_shift"]

    def i20_rows():
        out = []
        for k, lab in i20_labels:
            v = i20d(k)
            dv = v.get("diff_vs_reference", {}).get("exchequer_cost_bn")
            diff = "--" if dv is None else f"${dv['mean_diff']:+.1f}$ (${dv['t']:+.1f}$)"
            out.append(row_tex([
                lab, f"{v['displaced_weighted_m']['mean']:.2f}",
                f"${v['exchequer_cost_bn']['mean']:.1f}$ ({v['exchequer_cost_bn']['se']:.1f})",
                f"${v['poverty_change_bhc_pp']['mean']:+.2f}$ ({v['poverty_change_bhc_pp']['se']:.2f})",
                f"${v['gini_change_pp']['mean']:+.2f}$ ({v['gini_change_pp']['se']:.2f})",
                f"{v['transition_share_decile1_pct']['mean']:.2f}",
                f"{v['transition_share_decile10_pct']['mean']:.2f}", diff]))
        return "\n".join(out)
    emit("genIndexDrawsRows", i20_rows, "{}", i20)
    emit("genIndexDrawsN", lambda: i20d("c_aioe")["draws"], "{:d}", i20)
    emit("genIndexDrawsLastSeed", lambda: i20d("c_aioe")["draws"] - 1, "{:d}", i20)
    emit("genIndexDrawsCaioeCostSdBn", lambda: i20d("c_aioe")["exchequer_cost_bn"]["sd"], "{:.1f}", i20)
    for key, N in [("c_aioe", "Caioe"), ("felten_aioe", "Felten"), ("eloundou_beta", "Eloundou"),
                   ("dsit_aioe", "DsitAioe"), ("dsit_llm", "DsitLlm"), ("ilo_genai_2025", "Ilo")]:
        emit(f"genIndexDraws{N}CostBn", lambda key=key: i20d(key)["exchequer_cost_bn"]["mean"], "{:.1f}", i20)
    for key, N in [("dsit_aioe", "DsitAioe"), ("ilo_genai_2025", "Ilo")]:
        emit(f"genIndexDraws{N}DiffAbsBn",
             lambda key=key: abs(i20d(key)["diff_vs_reference"]["exchequer_cost_bn"]["mean_diff"]), "{:.1f}", i20)
        emit(f"genIndexDraws{N}DiffT",
             lambda key=key: i20d(key)["diff_vs_reference"]["exchequer_cost_bn"]["t"], SIGNED1, i20)

    def i20_range(metric, agg):
        return agg(i20d(k)[metric]["mean"] for k, _ in i20_labels)
    emit("genIndexDrawsCostMinBn", lambda: i20_range("exchequer_cost_bn", min), "{:.1f}", i20)
    emit("genIndexDrawsCostMaxBn", lambda: i20_range("exchequer_cost_bn", max), "{:.1f}", i20)
    emit("genIndexDrawsPovMinPp", lambda: i20_range("poverty_change_bhc_pp", min), "{:.2f}", i20)
    emit("genIndexDrawsPovMaxPp", lambda: i20_range("poverty_change_bhc_pp", max), "{:.2f}", i20)
    emit("genIndexDrawsGiniMinPp", lambda: i20_range("gini_change_pp", min), "{:.2f}", i20)
    emit("genIndexDrawsGiniMaxPp", lambda: i20_range("gini_change_pp", max), "{:.2f}", i20)

    def i20_all(flag):
        return "yes" if all(i20d(k)["conclusions"][flag] for k, _ in i20_labels) else "no"
    emit("genIndexDrawsAllGiniRise", lambda: i20_all("gini_rises_every_draw"), "{}", i20)
    emit("genIndexDrawsAllTopAboveBottom", lambda: i20_all("decile10_above_decile1_every_draw"), "{}", i20)

    # --- B13 50-draw tables --------------------------------------------------
    def preset_rows_mc():
        c = jload(mc)

        def pm(key, fmt, sd_fmt):
            return m(c[key]["mean"], fmt) + " $\\pm$ " + sd_fmt.format(c[key]["sd"])
        return row_tex([
            f"{c['displaced_weighted_m']['mean']:.2f}",
            pm("exchequer_cost_bn", "{:.1f}", "{:.1f}"),
            pm("poverty_change_bhc_pp", SIGNED2, "{:.2f}"),
            pm("poverty_change_ahc_pp", SIGNED2, "{:.2f}"),
            pm("relative_poverty_change_bhc_pp", SIGNED2, "{:.2f}"),
            pm("gini_change_pp", SIGNED2, "{:.2f}"),
            # public-sector pay bill of the displaced, seeds 0-19
            # (beside the balance, not netted from it)
            f"{_central_paybill()['mean']:.1f}"])
    emit("genPresetMcRows", preset_rows_mc, "{}", mc)

    pdr = "robustness/policy_draws.csv"
    pol_labels = [("R1_wage_insurance", "R1 Wage insurance"), ("R2_uc_circuit_breaker", r"R2 UC allowance $+20\%$"),
                  ("R3_cap_suspension_taper_cut", r"R3 Cap suspension $+$ taper cut")]

    def pol_mc(reform):
        d = csv(pdr)
        d = d[(d.reform == reform) & (d.family == "exposure")]
        cost, pov, gini = d["exchequer_cost_bn"], d["poverty_change_bhc_pp"], d["gini_change_pp"]
        return {"cost": cost.mean(), "cost_sd": cost.std(ddof=1), "pov": pov.mean(), "pov_sd": pov.std(ddof=1),
                "gini": gini.mean(), "per_pp": cost.mean() / -pov.mean(), "n": len(d)}

    def policy_mc_rows():
        out = []
        for k, lab in pol_labels:
            p = pol_mc(k)
            out.append(row_tex([
                lab, f"{p['cost']:.1f} $\\pm$ {p['cost_sd']:.1f}",
                f"${p['pov']:+.2f}$ $\\pm$ {p['pov_sd']:.2f}", m(p["gini"], SIGNED2), f"{p['per_pp']:.1f}"]))
        return "\n".join(out)
    emit("genPolicyMcRows", policy_mc_rows, "{}", pdr)
    for k, N in [("R1_wage_insurance", "Rone"), ("R2_uc_circuit_breaker", "Rtwo"),
                 ("R3_cap_suspension_taper_cut", "Rthree")]:
        emit(f"gen{N}McCostPerPpBhcBn", lambda k=k: pol_mc(k)["per_pp"], "{:.1f}", pdr)
    emit("genRoneToRtwoMcPovRatio", lambda: pol_mc("R1_wage_insurance")["pov"] / pol_mc("R2_uc_circuit_breaker")["pov"],
         "{:.1f}", pdr)
    emit("genRoneToRtwoMcCostRatio",
         lambda: pol_mc("R1_wage_insurance")["cost"] / pol_mc("R2_uc_circuit_breaker")["cost"], "{:.1f}", pdr)



# ---------------------------------------------------------------------------
# Runs 15 and 16 (run 13 Nov 2026; results/next_runs/, stages obr_benchmark
# and capital_variants of rebuild.py).
# ---------------------------------------------------------------------------
#: Reported variants. Run 16 also holds uplifts of 10, 20 and 60 per cent and
#: phi of 0.5 and 0.25, which have no source and are not reported.
CAPITAL_VARIANT_LABELS = [
    ("div_only", r"Dividends only, $+39.8\%$"),
    ("closed_k0375", r"Closed, $\phi=1$, payout 50\%"), ("closed_k075", r"Closed, $\phi=1$, full payout"),
]
CAPITAL_VARIANT_MACRO = {"div_only": "DivOnly", "closed_k0375": "ClosedOne", "closed_k075": "ClosedFullPayout"}


def emit_next_runs() -> None:
    ob = "next_runs/obr_benchmark.json"
    emit("genObrRatePct", lambda: 100 * jload(ob)["displacement_rate"], "{:.2f}", ob)
    for key, N in [("exchequer_cost_bn", "Cost"), ("household_basis_cost_bn", "HhCost"),
                   ("uc_change_bn", "Uc"), ("displaced_weighted_m", "Displaced"),
                   ("poverty_change_bhc_pp", "PovBhc"), ("gini_change_pp", "Gini")]:
        unit = "M" if N == "Displaced" else ("Pp" if N in ("PovBhc", "Gini") else "Bn")
        emit(f"genObr{N}Mean{unit}", lambda key=key: jload(ob)["summary"][key]["mean"],
             "{:.2f}" if unit != "Bn" else "{:.1f}", ob)
        emit(f"genObr{N}Se{unit}", lambda key=key: jload(ob)["summary"][key]["se"], "{:.2f}", ob)
    # the OBR's split: receipts lost (income tax, employee and employer NI)
    # and welfare added. household_benefits also carries childcare support and
    # statutory pay, which fall with employment and are not OBR welfare, so
    # welfare is UC plus the other cash benefits (post_next_runs.obr_lines).
    emit("genObrReceiptsBn", lambda: _obr_lines()["receipts"], "{:.1f}", ob)
    emit("genObrWelfareBn", lambda: _obr_lines()["welfare"], "{:.1f}", ob)
    cv = "next_runs/capital_variants.json"

    def capsum():
        import post_next_runs as pn
        validate(cv)  # complete run 16 only (requires the 160-row draws file)
        return pn.capital_variant_summary(csv("next_runs/capital_variants_draws.csv"))
    # closed variants: cost after corporation tax on phi x (W - S), as in Table 9
    for k, N in CAPITAL_VARIANT_MACRO.items():
        emit(f"genCap{N}CostMeanBn", lambda k=k: capsum()[k]["cost"], SIGNED1, cv)
        emit(f"genCap{N}PovBhcMeanPp", lambda k=k: capsum()[k]["pov"], SIGNED2, cv)
        emit(f"genCap{N}GiniMeanPp", lambda k=k: capsum()[k]["gini"], SIGNED2, cv)

    def cap_rows():
        d = capsum()
        return "\n".join(row_tex([
            lab, f"${d[k]['cost']:.1f}$ $\\pm$ {d[k]['cost_se'] * np.sqrt(d[k]['draws']):.1f}",
            "--" if np.isnan(d[k]["corporation_tax"]) else f"{d[k]['corporation_tax']:.1f}",
            m(d[k]["pov"], SIGNED2), m(d[k]["gini"], SIGNED2),
            f"{d[k]['capital_added']:.1f}"]) for k, lab in CAPITAL_VARIANT_LABELS)
    emit("genCapVariantRows", cap_rows, "{}", cv)


def emit_review() -> None:
    """Shares the referee round asked for, from run 15's decile table."""
    hd = "next_runs/obr_household_deciles.csv"

    def allrow():
        d = csv(hd)
        return d[d["decile"].astype(str) == "all"].iloc[0]
    emit("genObrHhBearPct", lambda: 100 * float(allrow()["net_income_change"]) / float(allrow()["market_change"]),
         "{:.0f}", hd)
    emit("genObrBenefitShareOfAbsorbedPct",
         lambda: 100 * float(allrow()["benefit_change"])
         / (float(allrow()["benefit_change"]) - float(allrow()["tax_change"])), "{:.0f}", hd)


def _obr_lines() -> dict:
    import post_next_runs as pn
    validate("next_runs/obr_benchmark.json")
    return pn.obr_lines(csv("next_runs/obr_benchmark_draws.csv"))


_CV_DRAWS = "next_runs/capital_variants_draws.csv"


def _complete_variants() -> dict:
    """Run-16 variants with all 20 seeds under the current build and
    next_runs.py fingerprint (run 16 writes variant by variant)."""
    import post_next_runs as pn
    d = read_stamped_csv(R / _CV_DRAWS)
    fp = code_fingerprint(ROOT / "analysis" / "next_runs.py")
    out = {}
    for v in dict.fromkeys(d["variant"].astype(str)):
        try:
            out[v] = pn.complete_variant(d, v, _build_id(), fp)
        except pn.Incomplete:
            pass
    return out


def _variant(name: str):
    import post_next_runs as pn
    try:
        return _complete_variants()[name]
    except KeyError:
        raise Pending(f"{_CV_DRAWS}: variant {name} not complete") from None


def _central_paybill() -> dict:
    import post_next_runs as pn
    v = _complete_variants()
    if not v:
        raise Pending(f"{_CV_DRAWS}: no complete variant")
    return pn.public_paybill(v)


def emit_post() -> None:
    """Macros from analysis/post_next_runs.py (runs 15-16 post-processing)."""
    import post_next_runs as pn
    ob = "next_runs/obr_benchmark.json"
    obd = "next_runs/obr_benchmark_draws.csv"
    L = _obr_lines
    for k, N in [("income_tax", "IncomeTax"), ("ni_employee", "NiEmployee"), ("ni_employer", "NiEmployer"),
                 ("uc", "Uc"), ("other_benefits", "OtherBen"), ("childcare", "Childcare"),
                 ("statutory_pay", "StatPay"), ("total", "Total"), ("household_basis", "HhBasis"),
                 ("paybill", "Paybill"), ("wage_bill", "WageBill")]:
        emit(f"genObrLine{N}Bn", lambda k=k: L()[k], "{:.1f}" if k not in ("uc", "other_benefits", "childcare",
                                                                         "statutory_pay") else "{:.2f}", obd)
    emit("genObrCostPerDisplacedGbp", lambda: round(L()["cost_per_displaced_gbp"], -2), "{:,.0f}", obd)
    emit("genObrUcShareWageBillPct", lambda: 100 * L()["uc"] / L()["wage_bill"], "{:.1f}", obd)
    emit("genObrDraws", lambda: len(csv(obd)), "{:d}", obd)
    emit("genObrLabourForceM", lambda: jload(ob)["labour_force_m"], "{:.1f}", ob)
    emit("genObrUnempRiseMicrocosmPct", lambda: jload(ob)["labour_force_components"]["unemployment_rate_pct"],
         "{:.1f}", ob)

    def obr_line_rows():
        a = L()
        obr = jload(ob)["obr"]

        def r(label, val, comp="", fmt="{:.1f}"):
            return row_tex([label, m(val, fmt), comp])
        return "\n".join([
            r(r"\quad Income tax", a["income_tax"]), r(r"\quad Employee NI", a["ni_employee"]),
            r(r"\quad Employer NI", a["ni_employer"]),
            r(r"Receipts lost", a["receipts"], f"{obr['receipts_bn']:.0f}"),
            r(r"\quad Universal Credit", a["uc"], "", "{:.2f}"),
            r(r"\quad Other cash benefits", a["other_benefits"], "", "{:.2f}"),
            r(r"Welfare added", a["welfare"], f"{obr['welfare_bn']:.0f}", "{:.2f}"),
            r(r"Childcare support", a["childcare"], "--", "{:.2f}"),
            r(r"Statutory sick, maternity and paternity pay", a["statutory_pay"], "--", "{:.2f}"),
            r(r"Debt interest", 0.0, "included", "{:.0f}").replace("$0$", "--"),
            r"\midrule",
            r(r"Change in borrowing", a["cost"], f"{obr['borrowing_bn']:.0f}"),
            r"\midrule",
            r(r"\emph{Memo:} household basis (income tax, employee NI, benefits)", a["household_basis"], "--"),
            r(r"\emph{Memo:} public-sector pay bill of the displaced", a["paybill"], "--"),
        ])
    emit("genObrLineRows", obr_line_rows, "{}", obd)

    # decile stabilisation, run 15 household arrays (20 draws)
    hd = "next_runs/obr_household_deciles.csv"

    def hdec():
        d = csv(hd)
        if set(d["draws"]) != {20}:
            raise Pending(f"{hd}: not 20 draws")
        return d.set_index("decile")

    def obr_decile_rows():
        d = hdec()
        out = []
        for k in [str(i) for i in range(1, 11)] + ["all"]:
            x = d.loc[k]
            lab = "All" if k == "all" else k
            row = row_tex([lab, m(x.market_change, "{:.2f}"), m(x.benefit_change, "{:.2f}"),
                           m(x.tax_change, "{:.2f}"), m(x.net_income_change, "{:.2f}"),
                           f"{100 * x.tax_benefit_share:.0f}", f"{100 * x.stabilisation_net:.0f}"])
            out.append((r"\midrule" + "\n" if k == "all" else "") + row)
        return "\n".join(out)
    emit("genObrDecileRows", obr_decile_rows, "{}", hd)
    emit("genObrStabTbAllPct", lambda: 100 * hdec().loc["all", "tax_benefit_share"], "{:.0f}", hd)
    emit("genObrStabNetAllPct", lambda: 100 * hdec().loc["all", "stabilisation_net"], "{:.0f}", hd)
    emit("genObrStabTbDTenPct", lambda: 100 * hdec().loc["10", "tax_benefit_share"], "{:.0f}", hd)
    emit("genObrStabTbMinPct", lambda: 100 * hdec().loc[[str(i) for i in range(2, 10)], "tax_benefit_share"].min(),
         "{:.0f}", hd)
    emit("genObrStabTbMaxPct", lambda: 100 * hdec().loc[[str(i) for i in range(2, 10)], "tax_benefit_share"].max(),
         "{:.0f}", hd)
    emit("genObrMarketDTenSharePct",
         lambda: 100 * hdec().loc["10", "market_change"] / hdec().loc["all", "market_change"], "{:.0f}", hd)

    # public-sector pay bill of the central displaced (any complete run-16
    # variant: they share the displaced set seed by seed)
    paybill = _central_paybill
    emit("genCentralPaybillMeanBn", lambda: paybill()["mean"], "{:.1f}", _CV_DRAWS)
    emit("genCentralPaybillSdBn", lambda: paybill()["sd"], "{:.1f}", _CV_DRAWS)
    emit("genCentralPaybillDraws", lambda: paybill()["draws"], "{:d}", _CV_DRAWS)

    # UK rules a displaced worker meets (policyengine-uk parameters, 2026-27)
    src = "policyengine-uk parameters"
    uc = "universal_credit"
    emit("genUcSingleOldMonthGbp", lambda: pn.pe_parameter(f"{uc}/standard_allowance/amount.yaml", key="SINGLE_OLD"),
         "{:,.2f}", src)
    emit("genUcCoupleOldMonthGbp", lambda: pn.pe_parameter(f"{uc}/standard_allowance/amount.yaml", key="COUPLE_OLD"),
         "{:,.2f}", src)
    emit("genUcTaperPct", lambda: 100 * pn.pe_parameter(f"{uc}/means_test/reduction_rate.yaml"), "{:.0f}", src)
    emit("genUcWorkAllowanceHousingGbp",
         lambda: pn.pe_parameter(f"{uc}/means_test/work_allowance.yaml", key="with_housing"), "{:,.0f}", src)
    emit("genUcWorkAllowanceNoHousingGbp",
         lambda: pn.pe_parameter(f"{uc}/means_test/work_allowance.yaml", key="without_housing"), "{:,.0f}", src)
    emit("genUcCapitalLimitGbp", lambda: pn.pe_parameter(f"{uc}/means_test/capital/limit.yaml"), "{:,.0f}", src)
    emit("genJsaContribWeekGbp", lambda: pn.pe_parameter("JSA/contrib/amount_over_25.yaml"), "{:.2f}", src)

    # age: share of 16-24 employment in the lowest exposure tertile (baseline)
    am = "robustness/age_exposure_moments.csv"
    emit("genAgeYoungLowTertilePct", lambda: 100 * float(csv(am).query("age_band == '16-24' and exposure_tertile == 1")
                                                          ["share_of_band_employment"].iloc[0]), "{:.0f}", am)
    # OBR Fiscal risks and sustainability (July 2026), Box 4.1
    emit("genObrFrsSubstitutionPct", lambda: 10, "{:d}", "OBR FRS July 2026 Box 4.1")
    emit("genObrFrsComplementPct", lambda: 30, "{:d}", "OBR FRS July 2026 Box 4.1")


TAKEUP_DRAWS = "takeup/takeup_draws.csv"
TAKEUP_JSON = "takeup/takeup_runs.json"
TAKEUP_SCENARIOS = {"central": "Central", "obr": "Obr"}
TAKEUP_VARIANTS = {"takeup1": "Takeup", "jsa": "Jsa"}


def _existing_draws(scenario: str) -> pd.DataFrame:
    """The central-assumption draws each take-up scenario pairs with."""
    if scenario == "obr":
        return csv("next_runs/obr_benchmark_draws.csv")
    d = csv("robustness/dividend_coverage_draws.csv")
    return d[d["run"] == "central"]


def emit_takeup() -> None:
    """UC take-up = 1 and new-style JSA beside the central assumption
    (analysis/post_takeup_runs.py; draws from displaced_takeup_runs.py)."""
    import next_runs as nr
    import post_takeup_runs as pt

    tkj = "takeup/takeup_runs.json"
    emit("genJsaLelWeeks", lambda: jload(tkj)["jsa"]["earnings_condition_gbp"]
         / jload(tkj)["jsa"]["lower_earnings_limit_week"], "{:.0f}", tkj)
    ob = "next_runs/obr_benchmark.json"
    obd = "next_runs/obr_benchmark_draws.csv"

    # --- per-head comparison with the OBR, run 15 (available now) ----------
    def ph():
        return pt.obr_per_head(csv(obd), jload(ob)["labour_force_m"], nr.OBR_UNEMPLOYMENT_RISE_PP,
                               nr.OBR_WELFARE_BN)
    emit("genObrWelfarePerUnempGbp", lambda: round(ph()["obr_welfare_per_extra_unemployed_gbp"], -2),
         "{:,.0f}", obd)
    emit("genObrUcPerDisplacedGbp", lambda: round(ph()["uc_per_displaced_gbp"], -1), "{:,.0f}", obd)
    emit("genObrMeanLostEarningsGbp", lambda: round(ph()["mean_lost_earnings_gbp"], -2), "{:,.0f}", obd)
    emit("genObrBenefitsPence", lambda: ph()["benefits_pence"], "{:.1f}", obd)
    emit("genObrCashBenefitsPence", lambda: ph()["cash_benefits_pence"], "{:.1f}", obd)

    # --- Dolls, Fuest and Peichl (2010 NBER WP), Table 3, UK row -----------
    dsrc = "post_takeup_runs.py (Dolls et al. 2010, NBER WP 16275, Table 3)"
    dw = pt.DOLLS_WP_UK_UNEMPLOYMENT
    emit("genDollsUkBenefitsPct", lambda: 100 * dw["benefits"], "{:.1f}", dsrc)
    emit("genDollsUkTotalPct", lambda: 100 * dw["total"], "{:.1f}", dsrc)

    # --- take-up runs (pending until results/takeup/ is complete) ---------
    def tk():
        return csv(TAKEUP_DRAWS)

    def mean(s, v, col):
        try:
            return float(pt.variant_means(tk(), s, v)[col])
        except pt.Incomplete as exc:
            raise Pending(str(exc)) from None

    for s, S in TAKEUP_SCENARIOS.items():
        for v, V in TAKEUP_VARIANTS.items():
            pre = f"genTk{S}{V}"
            emit(f"{pre}CostMeanBn", lambda s=s, v=v: mean(s, v, "exchequer_cost_bn"), "{:.1f}", TAKEUP_DRAWS)
            emit(f"{pre}UcBn", lambda s=s, v=v: mean(s, v, "uc_change_bn"), "{:.2f}", TAKEUP_DRAWS)
            emit(f"{pre}PovBhcMeanPp", lambda s=s, v=v: mean(s, v, "poverty_change_bhc_pp"), "{:.2f}",
                 TAKEUP_DRAWS)
            emit(f"{pre}GiniMeanPp", lambda s=s, v=v: mean(s, v, "gini_change_pp"), "{:.2f}", TAKEUP_DRAWS)
            emit(f"{pre}CashPence", lambda s=s, v=v: mean(s, v, "cash_benefits_pence"), "{:.1f}", TAKEUP_DRAWS)
            emit(f"{pre}CostDiffBn", lambda s=s, v=v: pt.paired_change(
                tk(), s, v, _existing_draws(s), "exchequer_cost_bn"), SIGNED1, TAKEUP_DRAWS)
            emit(f"{pre}PovBhcDiffPp", lambda s=s, v=v: pt.paired_change(
                tk(), s, v, _existing_draws(s), "poverty_change_bhc_pp"), SIGNED2, TAKEUP_DRAWS)
        emit(f"genTk{S}JsaJsaBn", lambda s=s: mean(s, "jsa", "jsa_change_bn"), "{:.2f}", TAKEUP_DRAWS)
    # one-decimal version for the abstract
    emit("genTkCentralJsaPovBhcMeanOneDpPp", lambda: mean("central", "jsa", "poverty_change_bhc_pp"), "{:.1f}",
         TAKEUP_DRAWS)
    emit("genTkObrTakeupUcPerDisplacedGbp", lambda: round(mean("obr", "takeup1", "uc_per_displaced_gbp"), -1),
         "{:,.0f}", TAKEUP_DRAWS)
    emit("genTkObrJsaEligiblePct", lambda: 100 * mean("obr", "jsa", "jsa_eligible_m")
         / mean("obr", "jsa", "displaced_weighted_m"), "{:.0f}", TAKEUP_DRAWS)

    # absorption, seed-0 displacement-only, beside genAbsJob*Pct
    def absv(v, basis):
        wm = jload("wage_margin_central.json")
        try:
            return 100 * pt.absorption_variants(tk(), wm["gross_cut_realised"] / 1e9)[v][basis]
        except pt.Incomplete as exc:
            raise Pending(str(exc)) from None
    for v, V in TAKEUP_VARIANTS.items():
        emit(f"genAbsJobGov{V}Pct", lambda v=v: absv(v, "gov_balance"), "{:.0f}", TAKEUP_DRAWS)
        emit(f"genAbsJobHh{V}Pct", lambda v=v: absv(v, "household"), "{:.0f}", TAKEUP_DRAWS)

    # who the displaced are (run-15 sizing) and the existing unemployed
    def diag(k):
        return 100 * jload(TAKEUP_JSON)["diagnostics"]["obr"][k]
    for k, N in [("flag_true_share", "FlagTrue"), ("flag_true_share_entitled_after", "FlagTrueEntitled"),
                 ("flag_true_share_newly_entitled", "FlagTrueNewly"),
                 ("over_capital_limit_share", "OverCapital"), ("other_earner_share", "OtherEarner"),
                 ("owner_share", "Owner")]:
        emit(f"genTk{N}Pct", lambda k=k: diag(k), "{:.0f}", TAKEUP_JSON)
    emit("genTkUnempFlagEntitledPct",
         lambda: 100 * jload(TAKEUP_JSON)["existing_unemployed"]["flag_true_share_entitled"], "{:.0f}", TAKEUP_JSON)
    emit("genTkUnempUcPerPersonGbp",
         lambda: round(jload(TAKEUP_JSON)["existing_unemployed"]["uc_per_person_gbp"], -2), "{:,.0f}", TAKEUP_JSON)
    emit("genTkJsaTaxWords", lambda: "counts it as taxable income" if jload(TAKEUP_JSON)["jsa"]["taxed_by_model"]
         else "does not tax it", "{}", TAKEUP_JSON)

WAGE_CUT_DRAWS = "wage_cut/wage_cut_draws.csv"


def emit_wage_cut() -> None:
    """The wage-cut household run (analysis/wage_cut_household.py; post-
    processing in analysis/post_wage_cut.py): the margin comparison over 20
    paired draws and the absorption of a wage cut on both bases."""
    import post_wage_cut as pw
    dcd = "robustness/dividend_coverage_draws.csv"

    def wd():
        d = csv(WAGE_CUT_DRAWS)
        import wage_cut_household as wc
        got = set(d["code_fingerprint"].astype(str))
        if got != {wc.fingerprint()}:
            raise Pending(f"{WAGE_CUT_DRAWS} was written by other code ({sorted(got)}, current {wc.fingerprint()})")
        return d

    def guard(f):
        try:
            return f()
        except pw.Incomplete as exc:
            raise Pending(str(exc)) from None

    def mc():
        return guard(lambda: pw.margin_comparison(wd(), csv(dcd)))

    def cut():
        return guard(lambda: pw.cut_absorption(wd()))

    def job():
        return guard(lambda: pw.job_absorption(wd(), csv(dcd)))

    emit("genWcDraws", lambda: mc()["draws"], "{:d}", WAGE_CUT_DRAWS)
    emit("genWcGrossCutSharePct", lambda: mc()["gross_cut_share_pct"], "{:.2f}", WAGE_CUT_DRAWS)
    for key, N, fmt, dfmt in [("cost", "Cost", "{:.1f}", "{:.1f}"), ("pov_bhc", "PovBhc", "{:.2f}", "{:.2f}"),
                              ("pov_ahc", "PovAhc", "{:.2f}", "{:.2f}"), ("gini", "Gini", "{:.2f}", "{:.2f}")]:
        unit = "Bn" if key == "cost" else "Pp"
        emit(f"genWcJob{N}Mean{unit}", lambda key=key: mc()[key]["job"], fmt, dcd)
        emit(f"genWcWage{N}Mean{unit}", lambda key=key: mc()[key]["wage"], fmt, WAGE_CUT_DRAWS)
        # magnitude of the paired difference (wage cuts minus job loss)
        emit(f"genWcPair{N}DiffAbs{unit}", lambda key=key: abs(mc()[key]["diff"]), dfmt, WAGE_CUT_DRAWS)
        emit(f"genWcPair{N}DiffSe{unit}", lambda key=key: mc()[key]["diff_se"], "{:.2f}", WAGE_CUT_DRAWS)
    # one-decimal versions for the abstract
    emit("genWcJobPovBhcMeanOneDpPp", lambda: mc()["pov_bhc"]["job"], "{:.1f}", dcd)
    emit("genWcWagePovBhcMeanOneDpPp", lambda: mc()["pov_bhc"]["wage"], "{:.1f}", WAGE_CUT_DRAWS)
    emit("genWcPairCostDiffMinBn", lambda: mc()["cost"]["diff_min"], "{:.1f}", WAGE_CUT_DRAWS)
    emit("genWcPairPovBhcDiffSmallestAbsPp", lambda: abs(mc()["pov_bhc"]["diff_max"]), "{:.2f}", WAGE_CUT_DRAWS)
    emit("genWcWageRelPovBhcMeanSignedPp", lambda: mc()["relative_pov_bhc_wage"], SIGNED2, WAGE_CUT_DRAWS)

    def rows():
        d = mc()
        pss = jload("wage_margin_pss.json")
        out = []
        for lab, k in [(f"Job loss (benchmark), {d['draws']} draws", "job"),
                       (f"Wage cuts, C-AIOE gradient, {d['draws']} draws", "wage")]:
            out.append(row_tex([
                lab, f"${d['cost'][k]:.1f}$ $\\pm$ {d['cost'][k + '_se'] * np.sqrt(d['draws']):.1f}",
                m(d["pov_bhc"][k], SIGNED2), m(d["pov_ahc"][k], SIGNED2), m(d["gini"][k], SIGNED2)]))
        out.append(row_tex([
            "Wage cuts, PSS gradient, seed 0", f"{pss['exchequer_cost'] / 1e9:.1f}",
            m(pss["poverty_rate_change_bhc"] * 100, SIGNED2), m(pss["poverty_rate_change_ahc"] * 100, SIGNED2),
            m((pss["gini_shocked"] - pss["gini_baseline"]) * 100, SIGNED2)]))
        return "\n".join(out)
    emit("genWcMarginRows", rows, "{}", WAGE_CUT_DRAWS)

    # wage cuts alone (no uplift, no capital shock): poverty and the Gini
    def cut_mean(col):
        return guard(lambda: float(pw.variant_rows(wd(), "cut_only")[col].mean()))
    emit("genWcCutOnlyPovBhcMeanPp", lambda: cut_mean("poverty_change_bhc_pp"), "{:.2f}", WAGE_CUT_DRAWS)
    emit("genWcCutOnlyGiniMeanSignedPp", lambda: cut_mean("gini_change_pp"), SIGNED2, WAGE_CUT_DRAWS)
    # two-decimal twins so the paired difference adds up in the text
    emit("genWcJobCostMeanTwoDpBn", lambda: mc()["cost"]["job"], "{:.2f}", dcd)
    emit("genWcWageCostMeanTwoDpBn", lambda: mc()["cost"]["wage"], "{:.2f}", WAGE_CUT_DRAWS)
    emit("genWcPairCostDiffTwoDpBn", lambda: mc()["cost"]["diff"], "{:.2f}", WAGE_CUT_DRAWS)
    # pence of each pound of earnings lost through wage cuts alone that
    # reaches household disposable income (1 - stabilisation coefficient)
    emit("genWcCutOnlyHhBearPct",
         lambda: 100 * cut_mean("net_income_change_bn") / cut_mean("market_income_change_bn"), "{:.0f}",
         WAGE_CUT_DRAWS)
    # absorption: pence of cost per pound of earnings removed, wage cuts alone
    emit("genAbsCutGovPct", lambda: 100 * cut()["gov_balance"], "{:.0f}", WAGE_CUT_DRAWS)
    emit("genAbsCutHhPct", lambda: 100 * cut()["household"], "{:.0f}", WAGE_CUT_DRAWS)
    emit("genAbsCutErNiPct", lambda: 100 * cut()["employer_ni"], "{:.0f}", WAGE_CUT_DRAWS)
    emit("genAbsCutGrossBn", lambda: cut()["gross_cut_bn"], "{:.1f}", WAGE_CUT_DRAWS)
    emit("genAbsCutUcBn", lambda: cut()["uc_bn"], "{:.1f}", WAGE_CUT_DRAWS)
    # job loss on the government balance over the same 20 seeds
    emit("genAbsJobGovDrawsPct", lambda: 100 * job()["gov_balance"], "{:.0f}", dcd)
    emit("genAbsJobGovDrawsMinPct", lambda: 100 * job()["gov_balance_min"], "{:.0f}", dcd)
    emit("genAbsJobGovDrawsMaxPct", lambda: 100 * job()["gov_balance_max"], "{:.0f}", dcd)


EVIDENCE = "evidence/evidence_results.json"
SOC_TITLES = {1: "Managers, directors and senior officials", 2: "Professional occupations",
              3: "Associate professional occupations", 4: "Administrative and secretarial occupations",
              5: "Skilled trades occupations", 6: "Caring, leisure and other service occupations",
              7: "Sales and customer service occupations", 8: "Process, plant and machine operatives",
              9: "Elementary occupations", -1: "No recorded group"}


def _evidence_settings():
    sys.path.insert(0, str(ROOT))
    from statesim import evidence
    return evidence


#: groups and rows of Table tab:evsens
EVIDENCE_SENS_GROUPS = [
    ("Main case", [("rule_exposure", "Exposure-proportional, all settings as above")]),
    ("Who loses the job", [("rule_junior", "Junior-concentrated"), ("rule_uniform", "Uniform")]),
    ("Public sector", [("public_ratio_1", "Same probability as private"), ("public_ratio_0", "Not displaced")]),
    ("New-style JSA take-up", [(f"jsa_takeup_{x}", f"{y}\\%") for x, y in (("0", 0), ("0.56", 56), ("1", 100))]),
    ("UC take-up of the displaced", [("uc_flags", "Survey flags only"), ("uc_survey_77pct", "77\\% (survey data)"),
                                     ("uc_full", "All entitled claim")]),
    ("Survivors' pay", [("src_occ", "By occupation, net zero, up to 2\\%"),
                        ("src_up2", "$+2$\\%, all private survivors"), ("src_down2", "$-2$\\%, all private survivors")]),
    ("Pay on return to work", [("src_pen145", "14.5\\% lower"), ("src_pen0", "Unchanged")]),
    ("UK households' share of dividends", [("uk_share_0.12", "12\\%"), ("uk_share_0.35", "35\\%")]),
    ("Out-of-work spell", [("stress_12m", "12 months for every displaced worker")]),
    ("Self-employed", [("src_selfemp", "Self-employment income also cut")]),
]


def emit_evidence() -> None:
    """The evidence-based central case (statesim/evidence.py, author's choices
    of 18 and 20 December 2026): state enumeration over households, ONS spells, JSA
    and UC take-up as states, no change in survivors' pay, public sector at half the
    private probability, and a closed account with AI free or costing 70 per cent of the labour cost
    saved."""
    ev = EVIDENCE

    def r(kept="ai_free", row="rule_exposure"):
        return jload(ev)[kept][row]

    for kept, K in [("ai_free", ""), ("ai_costs_70pct", "Ai")]:
        emit(f"genEvCost{K}Bn", lambda kept=kept: r(kept)["cost_bn"], "{:.1f}", ev)
        emit(f"genEvHouseholdSide{K}Bn", lambda kept=kept: r(kept)["household_side_bn"], "{:.1f}", ev)
        for key, N in [("pov_bhc_pp", "PovBhc"), ("pov_ahc_pp", "PovAhc"), ("gini_change_pp", "Gini")]:
            emit(f"genEv{N}{K}Pp", lambda kept=kept, key=key: r(kept)[key], "{:.2f}", ev)
        for key, N in [("corporation_tax", "CorpTax"), ("public_employer_ni", "PublicNi"),
                       ("public_pay_saved", "PublicPay"), ("public_pension_saved", "PublicPension"),
                       ("labour_cost_saved", "LabourSaved"), ("uk_household_payout", "Payout")]:
            emit(f"genEv{N}{K}Bn", lambda kept=kept, key=key: r(kept)["account_bn"][key], "{:.1f}", ev)
        emit(f"genEvDividendRise{K}Pct", lambda kept=kept: 100 * (r(kept)["account_bn"]["dividend_factor"] - 1),
             "{:.1f}", ev)
        emit(f"genEvStressCost{K}Bn", lambda kept=kept: r(kept, "stress_12m")["cost_bn"], "{:.1f}", ev)
        emit(f"genEvStressPovBhc{K}Pp", lambda kept=kept: r(kept, "stress_12m")["pov_bhc_pp"], "{:.2f}", ev)
        emit(f"genEvRuleCostMin{K}Bn", lambda kept=kept: min(r(kept, f"rule_{x}")["cost_bn"]
                                                             for x in FAMILY_MACRO), "{:.1f}", ev)
        emit(f"genEvRuleCostMax{K}Bn", lambda kept=kept: max(r(kept, f"rule_{x}")["cost_bn"]
                                                             for x in FAMILY_MACRO), "{:.1f}", ev)
    emit("genEvAiCostSpanBn", lambda: r("ai_costs_70pct")["cost_bn"] - r()["cost_bn"], "{:.1f}", ev)
    emit("genEvUpProfitFallAiBn", lambda: -r("ai_costs_70pct", "src_up2")["account_bn"]["profit"], "{:.1f}", ev)
    emit("genEvUpCorpTaxFallAiBn", lambda: -r("ai_costs_70pct", "src_up2")["account_bn"]["corporation_tax"], "{:.1f}", ev)
    def _spell_weights():
        from statesim.engine import SPELL_WEIGHTS
        w = [f"{100 * SPELL_WEIGHTS[k]:.0f}" for k in (0, 3, 6, 9, 12)]
        return ", ".join(w[:-1]) + " and " + w[-1]
    emit("genEvSpellWeights", _spell_weights, "{}", ev)
    emit("genEvLostPayPct", lambda: 100 * r()["account_bn"]["lost_pay_share"], "{:.1f}", ev)
    # saving base: part-year lost labour cost; AI bill relative to the full-year cost of the jobs replaced
    emit("genEvLabourFullYearBn",
         lambda: r()["account_bn"]["labour_cost_saved"] / r()["account_bn"]["lost_pay_share"], "{:.1f}", ev)
    emit("genEvAiBillFullYearPct", lambda: 70 * r()["account_bn"]["lost_pay_share"], "{:.0f}", ev)
    # the AI-free cost if the public pay saved is counted in the balance (positive = cost)
    def _after_public():
        v = r()["cost_after_public_pay_saving_bn"]
        if v <= 0:
            raise ValueError("text says the cost stays positive after the public pay saving")
        return v
    emit("genEvCostAfterPublicPayBn", _after_public, "{:.1f}", ev)
    emit("genEvDisplacedM", lambda: r()["expected_displaced_m"], "{:.2f}", ev)
    emit("genEvPublicDisplacedM", lambda: r()["account_bn"]["public_displaced_m"], "{:.2f}", ev)
    emit("genEvCoverageGapPct", lambda: 100 * r()["coverage_gap_m"] / r()["expected_displaced_m"], "{:.1f}", ev)
    emit("genEvKThreeCostBn", lambda: r(row="rule_exposure_K3")["cost_bn"], "{:.1f}", ev)
    for row, N in [("src_occ", "PayOcc"), ("src_pen145", "Penalty"), ("uc_survey_77pct", "UcSurvey"),
                   ("jsa_takeup_0.56", "JsaHigh"), ("public_ratio_1", "PublicSame"), ("public_ratio_0", "PublicNone")]:
        emit(f"genEv{N}CostBn", lambda row=row: r(row=row)["cost_bn"], "{:.1f}", ev)
        emit(f"genEv{N}PovBhcPp", lambda row=row: r(row=row)["pov_bhc_pp"], "{:.2f}", ev)
    emit("genEvJsaTakeupPct", lambda: 100 * _evidence_settings().JSA_TAKEUP, "{:.0f}", ev)
    emit("genEvPenaltyPct", lambda: 100 * _evidence_settings().PENALTY, "{:.1f}", ev)
    emit("genEvUpCostBn", lambda: r(row="src_up2")["cost_bn"], "{:.1f}", ev)
    emit("genEvUpPovBhcPp", lambda: r(row="src_up2")["pov_bhc_pp"], "{:.2f}", ev)
    emit("genEvDownCostBn", lambda: r(row="src_down2")["cost_bn"], "{:.1f}", ev)
    emit("genEvDownPovBhcPp", lambda: r(row="src_down2")["pov_bhc_pp"], "{:.2f}", ev)
    emit("genEvSelfEmpCostBn", lambda: r(row="src_selfemp")["cost_bn"], "{:.1f}", ev)
    emit("genEvSelfEmpPovBhcPp", lambda: r(row="src_selfemp")["pov_bhc_pp"], "{:.2f}", ev)
    emit("genEvSelfEmpRemovedBn", lambda: r(row="src_selfemp")["self_employment_removed_bn"], "{:.1f}", ev)
    emit("genEvSelfEmpCutPct", lambda: 100 * r(row="src_selfemp")["self_employment_cut_share"], "{:.1f}", ev)
    emit("genEvSelfEmpCutM", lambda: r(row="src_selfemp")["self_employed_cut_m"], "{:.1f}", ev)
    emit("genEvKThreePovBhcPp", lambda: r(row="rule_exposure_K3")["pov_bhc_pp"], "{:.2f}", ev)
    # NI by pay period against the model's annual charge (statesim/ni.py)
    nb = "evidence/ni_basis.json"
    emit("genEvNiAnnualCostBn", lambda: jload(nb)["annual"]["ai_free"]["cost_bn"], "{:.1f}", nb)
    emit("genEvNiAnnualCostAiBn", lambda: jload(nb)["annual"]["ai_costs_70pct"]["cost_bn"], "{:.1f}", nb)
    # policy reforms on the main case (statesim/policy.py), up to three displaced per household
    pm = "evidence/policy_main_case.json"

    def pol(ref):
        return jload(pm)["reforms"]["K3"][f"{ref}_exposure"]
    for ref, N in [("R1", "Rone"), ("R2", "Rtwo"), ("R3", "Rthree")]:
        emit(f"genPol{N}CostBn", lambda ref=ref: pol(ref)["cost_bn"], "{:.1f}", pm)
        emit(f"genPol{N}PovBhcAvertedPp", lambda ref=ref: -pol(ref)["pov_bhc_pp"], "{:.2f}", pm)
        emit(f"genPol{N}PerPointBn", lambda ref=ref: pol(ref)["cost_per_point_bhc_bn"], "{:.1f}", pm)
        emit(f"genPol{N}NoLossSharePct", lambda ref=ref: 100 * pol(ref)["cost_to_households_without_job_loss_bn"]
             / pol(ref)["cost_bn"], "{:.0f}", pm)
    emit("genPolRoneTopThreePct", lambda: sum(pol("R1")["decile_share_pct"][str(d)] for d in (8, 9, 10)), "{:.0f}", pm)
    # pay cuts instead of job losses, same expected loss (statesim/wage_cuts.py)
    wc = "evidence/wage_cuts.json"

    def mw(name="main", part="variants"):
        return jload(wc)[part][name]

    def mw_all(f):
        """f over every variant and treatment of the firms' saving."""
        return [f(v[k]) for v in jload(wc)["variants"].values() for k in ("no_profit", "ai_free", "ai_costs_70pct")]
    emit("genMwGrossBn", lambda: mw()["gross_loss_bn"], "{:.1f}", wc)
    emit("genMwMeanCutPct", lambda: mw()["mean_cut_pct"], "{:.1f}", wc)
    emit("genMwLargestCutPct", lambda: mw()["largest_cut_pct"], "{:.1f}", wc)
    emit("genMwReturnPaySharePct", lambda: mw()["loss_from_lower_pay_on_return_pct"], "{:.0f}", wc)
    for side, N in [("job_loss", "Job"), ("pay_cut", "Cut")]:
        for k, K in [("total", "Total"), ("income_tax", "IncomeTax"), ("benefits", "Benefits")]:
            emit(f"genMw{N}{K}Pence", lambda side=side, k=k: mw()["pence"][side][k], "{:.0f}", wc)
        emit(f"genMw{N}FullYearPence", lambda side=side: mw("full_year")["pence"][side]["total"], "{:.0f}", wc)
        for k, K in [("ai_free", ""), ("ai_costs_70pct", "Ai")]:
            emit(f"genMw{N}Cost{K}Bn", lambda side=side, k=k: mw()[k][side]["cost_bn"], "{:.1f}", wc)
            emit(f"genMw{N}PovBhc{K}Pp", lambda side=side, k=k: mw()[k][side]["pov_bhc_pp"], "{:.2f}", wc)
            emit(f"genMw{N}PovAhc{K}Pp", lambda side=side, k=k: mw()[k][side]["pov_ahc_pp"], "{:.2f}", wc)
    emit("genMwJobGiniNoProfitPp", lambda: mw()["no_profit"]["job_loss"]["gini_change_pp"], "{:.2f}", wc)
    emit("genMwJobAnnualNiPence", lambda: mw(part="annual_ni")["pence"]["job_loss"]["total"], "{:.0f}", wc)
    for k, N, f in [("cost_bn", "CostBn", "{:.2f}"), ("pov_bhc_pp", "PovBhcPp", "{:.2f}"), ("pov_ahc_pp", "PovAhcPp", "{:.2f}")]:
        emit(f"genMwDiffSe{N}", lambda k=k: mw()["ai_free"]["difference_se"][k], f, wc)
    def mw_direction():
        """The text says the ordering holds in every variant; fail if it does not."""
        ok = (min(mw_all(lambda x: x["pay_cut"]["cost_bn"] - x["job_loss"]["cost_bn"])) > 0
              and max(mw_all(lambda x: x["pay_cut"]["pov_bhc_pp"] - x["job_loss"]["pov_bhc_pp"])) < 0
              and max(mw_all(lambda x: x["pay_cut"]["pov_ahc_pp"] - x["job_loss"]["pov_ahc_pp"])) < 0
              and min(mw_all(lambda x: x["job_loss"]["gini_change_pp"])) > 0
              and max(mw_all(lambda x: x["pay_cut"]["gini_change_pp"])) < 0)
        for k in ("ai_free", "ai_costs_70pct"):  # the two files must print the same main-case cost
            ok = ok and f"{mw()[k]['job_loss']['cost_bn']:.1f}" == f"{r(k)['cost_bn']:.1f}"
        if not ok:
            raise Pending(f"{wc}: pay cuts no longer cost more, with less poverty and inequality, in every variant, or the job-loss cost differs from {ev}")
        return len(jload(wc)["variants"])
    emit("genMwVariants", lambda: {6: "six"}[mw_direction()], "{}", wc)

    def mw_rows():
        out = []
        for k, head in [("ai_free", "AI free to firms"), ("ai_costs_70pct", "AI costs 70\\% of the saving")]:
            out.append(f"\\multicolumn{{6}}{{l}}{{\\emph{{{head}}}}} \\\\")
            for side, lab in [("job_loss", "Job losses"), ("pay_cut", "Pay cuts")]:
                x = mw()[k][side]
                out.append(row_tex(["\\quad " + lab, m(x["cost_bn"], "{:.1f}"), m(x["pence_per_pound"], "{:.0f}"),
                                    m(x["pov_bhc_pp"], "{:+.2f}"), m(x["pov_ahc_pp"], "{:+.2f}"), m(x["gini_change_pp"], "{:+.2f}")]))
        return "\n".join(out)
    emit("genMwOutcomeRows", mw_rows, "{}", wc)

    def mw_pence_rows():
        return "\n".join(row_tex([lab] + [m(mw()["pence"][side][k], "{:.1f}") for k in
                                           ("income_tax", "employee_ni", "employer_ni", "benefits", "total")])
                         for side, lab in [("job_loss", "Job losses"), ("pay_cut", "Pay cuts")])
    emit("genMwPenceRows", mw_pence_rows, "{}", wc)

    def mw_variant_rows():
        labels = [("main", "Main case"), ("uniform", "Same risk of job loss in every occupation"),
                  ("junior", "Risk tilted towards workers under 25"), ("full_year", "Out of work for the full year"),
                  ("pension_fixed", "Pay cuts leave pension contributions unchanged"),
                  ("uc_claim", "Every family with a pay cut claims the UC it is due")]
        return "\n".join(row_tex([lab] + [m(mw(n)["pence"][s]["total"], "{:.1f}") for s in ("job_loss", "pay_cut")]
                                 + [m(mw(n)["ai_free"][s]["pov_bhc_pp"], "{:+.2f}") for s in ("job_loss", "pay_cut")])
                         for n, lab in labels)
    emit("genMwVariantRows", mw_variant_rows, "{}", wc)
    # the main case by income decile (statesim/deciles.py)
    dc = "evidence/deciles.json"

    def dec(key, sub_=None):
        x = jload(dc)[key]
        return x[sub_] if sub_ else x

    def dec_ok():
        """The text's reading of the table; fail if a rerun changes it."""
        lost, free, ai = dec("employees_losing_job_pct"), dec("net_income_change_pct", "ai_free"), dec("net_income_change_pct", "ai_costs_70pct")
        cut, hit, tot = dec("pay_cut_net_income_change_pct", "ai_free"), dec("net_income_change_if_job_lost_pct"), dec("absorbed_pct", "total")
        rises = all(a > b for a, b in zip(ai[:9], ai[1:10])) and all(a > b for a, b in zip(free[:8], free[1:9]))
        ok = (rises and max(free[7:10]) - min(free[7:10]) < 0.1 and max(hit[:10]) - min(hit[:10]) < 1.0
              and lost[9] == max(lost[:10]) and lost[0] == min(lost[:10])
              and max(abs(a - b) for a, b in zip(free[:10], cut[:10])) < 0.25 and tot[9] == max(tot[:10]) and tot[4] == min(tot[:10])
              and abs(tot[10] - sum(mw()["pence"]["job_loss"][k] for k in ("income_tax", "employee_ni", "benefits"))) < 0.05)
        if not ok:
            raise Pending(f"{dc}: the deciles no longer show what the text says")
        return True

    def dec_v(f):
        return lambda: f() if dec_ok() else None
    for i, N in [(0, "One"), (4, "Five"), (9, "Ten"), (10, "All")]:
        emit(f"genDec{N}LoseJobPct", dec_v(lambda i=i: dec("employees_losing_job_pct")[i]), "{:.1f}", dc)
        emit(f"genDec{N}IncomeFallPct", dec_v(lambda i=i: -dec("net_income_change_pct", "ai_free")[i]), "{:.1f}", dc)
        emit(f"genDec{N}IncomeFallAiPct", dec_v(lambda i=i: -dec("net_income_change_pct", "ai_costs_70pct")[i]), "{:.1f}", dc)
        emit(f"genDec{N}AbsorbedPct", dec_v(lambda i=i: dec("absorbed_pct", "total")[i]), "{:.0f}", dc)
        emit(f"genDec{N}BenefitsPct", dec_v(lambda i=i: dec("absorbed_pct", "household_benefits")[i]), "{:.0f}", dc)
    emit("genMwJobFullYearAbsorbedPct", lambda: sum(mw("full_year")["pence"]["job_loss"][k] for k in ("income_tax", "employee_ni", "benefits")), "{:.0f}", wc)
    emit("genDecAllFallIfJobLostPct", dec_v(lambda: -dec("net_income_change_if_job_lost_pct")[10]), "{:.0f}", dc)
    emit("genDecTenShareFallPct", dec_v(lambda: 100 * dec("net_income_change_bn", "ai_free")[9] / dec("net_income_change_bn", "ai_free")[10]), "{:.0f}", dc)
    emit("genDecTenSharePayPct", dec_v(lambda: 100 * dec("pay_lost_bn")[9] / dec("pay_lost_bn")[10]), "{:.0f}", dc)
    emit("genDecMaxSePp", dec_v(lambda: max(dec("se_pp", "ai_free") + dec("se_pp", "pay_cut_ai_free"))), "{:.2f}", dc)

    # the main case under six exposure indices (statesim/indices.py)
    xi = "evidence/indices.json"

    def idx():
        """The six indices; fail if a rerun changes what the text says about them."""
        d = jload(xi)["measures"]
        free = {k: v["ai_free"] for k, v in d.items()}
        off = max(abs(v[k]["cost_bn"] / d["c_aioe"][k]["cost_bn"] - 1) for v in d.values() for k in ("ai_free", "ai_costs_70pct"))
        ok = (len(d) == 6 and max(free, key=lambda k: free[k]["cost_bn"]) == "dsit_aioe"
              and min(free, key=lambda k: free[k]["cost_bn"]) == "ilo_genai_2025"
              and off < 0.04 and len({f"{v['pov_bhc_pp']:.2f}" for v in free.values()}) == 1
              and all(v["job_loss_rate_decile10_pct"] > v["job_loss_rate_decile1_pct"] for v in d.values())
              and all(v[k]["gini_change_pp"] > 0 for v in d.values() for k in ("ai_free", "ai_costs_70pct")))
        if not ok:
            raise Pending(f"{xi}: the indices no longer show what the text says")
        return d
    for case, C in [("ai_free", ""), ("ai_costs_70pct", "Ai")]:
        for f_, F in [(min, "Min"), (max, "Max")]:
            emit(f"genIdxCost{F}{C}Bn", lambda c=case, f_=f_: f_(v[c]["cost_bn"] for v in idx().values()), "{:.1f}", xi)
    emit("genIdxPovBhcPp", lambda: idx()["c_aioe"]["ai_free"]["pov_bhc_pp"], "{:.2f}", xi)

    def idx_rows():
        labels = [("c_aioe", "C-AIOE (main case)"), ("felten_aioe", "Felten AIOE"), ("eloundou_beta", "Eloundou beta"),
                  ("dsit_aioe", "DfE all-AI"), ("dsit_llm", "DfE large language models"), ("ilo_genai_2025", "ILO generative AI")]
        return "\n".join(row_tex([lab, m(idx()[k]["ai_free"]["cost_bn"], "{:.1f}"), m(idx()[k]["ai_costs_70pct"]["cost_bn"], "{:.1f}"),
                                  m(idx()[k]["ai_free"]["pov_bhc_pp"], "{:+.2f}"), m(idx()[k]["ai_free"]["pov_ahc_pp"], "{:+.2f}"),
                                  m(idx()[k]["ai_free"]["gini_change_pp"], "{:+.2f}"), m(idx()[k]["job_loss_rate_decile1_pct"], "{:.1f}"),
                                  m(idx()[k]["job_loss_rate_decile10_pct"], "{:.1f}")]) for k, lab in labels)
    emit("genIdxRows", idx_rows, "{}", xi)

    for k, N in [("cost_bn", "CostBn"), ("pov_bhc_pp", "PovBhcPp"), ("pov_ahc_pp", "PovAhcPp")]:
        emit(f"genEvSe{N}", lambda k=k: dec("main_case_se")[k], "{:.2f}", dc)

    def dec_rows():
        out = []
        for i in range(11):
            pc = [dec("employees_losing_job_pct")[i], dec("pay_lost_pct_of_net_income")[i], dec("absorbed_pct", "total")[i],
                  dec("net_income_change_pct", "ai_free")[i], dec("net_income_change_pct", "ai_costs_70pct")[i],
                  dec("net_income_change_if_job_lost_pct")[i], dec("pay_cut_net_income_change_pct", "ai_free")[i]]
            f = ["{:.1f}", "{:.1f}", "{:.0f}", "{:+.1f}", "{:+.1f}", "{:+.0f}", "{:+.1f}"]
            out.append(("\\midrule\n" if i == 10 else "") + row_tex([str(i + 1) if i < 10 else "All"] + [m(v, s) for v, s in zip(pc, f)]))
        return "\n".join(out)
    emit("genDecRows", dec_v(dec_rows), "{}", dc)
    # over the rows Table tab:evsens shows, except survivors' pay, pay on
    # return, the self-employed (src_) and the spell-length stress
    def sens_pov():
        d = jload(ev)["ai_free"]
        return [d[k]["pov_bhc_pp"] for _, rows in EVIDENCE_SENS_GROUPS for k, _ in rows
                if not k.startswith(("src_", "stress"))]
    emit("genEvPovBhcMinPp", lambda: min(sens_pov()), "{:.2f}", ev)
    emit("genEvPovBhcMaxPp", lambda: max(sens_pov()), "{:.2f}", ev)
    for k, N in [("initial", "Initial"), ("pay_unchanged", "PayFlat"), ("public_half", "PublicHalf"),
                 ("jsa_21pct", "JsaSourced"), ("uc_72pct", "UcSourced"), ("uk_share_025", "UkShare"),
                 ("pay_on_return", "Penalty")]:
        emit(f"genEvStep{N}CostBn", lambda k=k: jload(ev)["steps"][k]["cost_bn"], "{:.1f}", ev)

    def step_rows():
        labels = [("initial", "First specification: survivors' pay $+2.6$\\%, private sector only, all eligible claim JSA"),
                  ("pay_unchanged", "Survivors' pay unchanged"),
                  ("public_half", "Public employees displaced at half the private rate"),
                  ("jsa_21pct", "New-style JSA take-up 21\\%"),
                  ("uc_72pct", "UC take-up 72\\%"),
                  ("uk_share_025", "A quarter of paid-out profit reaches UK households"),
                  ("pay_on_return", "Pay 10.6\\% lower on return (main case, AI free)"),
                  ("ai_costs_70pct", "AI costs 70\\% of the labour cost saved")]
        st = jload(ev)["steps"]
        return "\n".join(row_tex([lab, m(st[k]["cost_bn"], "{:.1f}"), m(st[k]["pov_bhc_pp"], "{:+.2f}"),
                                   m(st[k]["pov_ahc_pp"], "{:+.2f}"), m(st[k]["gini_change_pp"], "{:+.2f}")])
                          for k, lab in labels)
    emit("genEvStepRows", step_rows, "{}", ev)
    for x, N in [(0.12, "Low"), (0.35, "High")]:
        emit(f"genEvUkShare{N}CostBn", lambda x=x: r(row=f"uk_share_{x:g}")["cost_bn"], "{:.1f}", ev)
        emit(f"genEvUkShare{N}CostAiBn", lambda x=x: r("ai_costs_70pct", f"uk_share_{x:g}")["cost_bn"], "{:.1f}", ev)

    def sens_rows():
        d = jload(ev)
        out = []
        for head, rows in EVIDENCE_SENS_GROUPS:
            out.append(f"\\multicolumn{{5}}{{l}}{{\\emph{{{head}}}}} \\\\")
            for key, lab in rows:
                if key not in d["ai_free"]:
                    raise Pending(f"{ev} has no row {key}")
                a, b = d["ai_free"][key], d["ai_costs_70pct"][key]
                out.append(row_tex(["\\quad " + lab, m(a["cost_bn"], "{:.1f}"), m(b["cost_bn"], "{:.1f}"),
                                    m(a["pov_bhc_pp"], "{:+.2f}"), m(a["pov_ahc_pp"], "{:+.2f}")]))
        return "\n".join(out)
    emit("genEvSensRows", sens_rows, "{}", ev)

    def occ_rows():
        return "\n".join(row_tex([(f"{g['group']} " if g["group"] > 0 else "") + SOC_TITLES[g["group"]],
                                   m(g["job_loss_pct"], "{:.1f}")])
                          for g in sorted(jload(ev)["occupations"], key=lambda g: (g["group"] < 0, g["group"])))
    emit("genEvOccRows", occ_rows, "{}", ev)


# ---------------------------------------------------------------------------
# Baseline validation (appendix): model aggregates from
# analysis/baseline_validation.py beside the official benchmarks in
# uk_ai_study/data/baseline_benchmarks.csv.
# ---------------------------------------------------------------------------
BV_JSON = "appendix/baseline_validation.json"
BV_CSV = ROOT / "uk_ai_study" / "data" / "baseline_benchmarks.csv"

#: benchmark URL -> (short source label, bibliography key)
BV_SOURCES = {
    "tablea11principalprojectionuksummary": ("projection", "ons2026npp"),
    "annualmidyearpopulationestimates": ("mid-year estimate", "ons2026pop"),
    "timeseries/mgrn": ("LFS", "ons2026lms"),
    "realtimeinformationstatistics": ("PAYE RTI", "ons2026rti"),
    "economic-and-fiscal-outlook-march-2026": ("EFO", "obr2026"),
    "benefit-expenditure-and-caseload-tables-2026": ("GB", "dwp2026bect"),
    "households-below-average-income": ("HBAI", "dwp2026hbai"),
}

#: table layout: (model key, label, model scale, format, has benchmark)
BV_LINES = [
    ("population_m", "Population (million)", 1, "{:.2f}", True),
    ("employees_m", "Employees (million)", 1, "{:.2f}", True),
    ("employees_with_soc_m", r"\quad with a recorded SOC major group", 1, "{:.2f}", False),
    ("employment_income_bn", r"Employment income (\pounds bn)", 1, "{:,.1f}", True),
    ("income_tax_bn", r"Income tax (\pounds bn)", 1, "{:.1f}", True),
    ("ni_total_bn", r"National Insurance contributions (\pounds bn)", 1, "{:.1f}", True),
    ("ni_employee_bn", r"\quad employee", 1, "{:.1f}", False),
    ("ni_employer_bn", r"\quad employer", 1, "{:.1f}", False),
    ("ni_self_employed_bn", r"\quad self-employed", 1, "{:.1f}", False),
    ("cash_benefits_bn", r"Cash benefits (\pounds bn)", 1, "{:.1f}", True),
    ("universal_credit_bn", r"\quad Universal Credit", 1, "{:.1f}", True),
    ("state_pension_bn", r"\quad State Pension", 1, "{:.1f}", True),
    ("child_benefit_bn", r"\quad Child Benefit", 1, "{:.1f}", True),
    ("housing_benefit_bn", r"\quad Housing Benefit", 1, "{:.1f}", True),
    ("pension_credit_bn", r"\quad Pension Credit", 1, "{:.1f}", True),
    ("absolute_poverty_bhc_rate", r"Absolute poverty, BHC (\% of persons)", 100, "{:.1f}", True),
    ("relative_poverty_bhc_rate", r"Relative poverty, BHC (\% of persons)", 100, "{:.1f}", True),
    ("gini_bhc", r"Gini, equivalised net income BHC (\%)", 100, "{:.1f}", True),
]


def bv_benchmarks(path: Path = BV_CSV) -> pd.DataFrame:
    """The benchmark CSV, checked for its columns and known sources."""
    d = pd.read_csv(path)
    want = ["line", "value", "unit", "year", "source", "url", "note"]
    if list(d.columns) != want:
        raise Pending(f"{path.name}: columns {list(d.columns)}, expected {want}")
    for url in d["url"]:
        bv_source(url)
    return d


def bv_source(url: str) -> tuple[str, str]:
    hits = [v for k, v in BV_SOURCES.items() if k in url]
    if len(hits) != 1:
        raise Pending(f"baseline benchmark URL without one known source: {url}")
    return hits[0]


def bv_year(year: str) -> str:
    """En dash for ranges (2025--26, Jan--Mar), not for "mid-2027"."""
    return re.sub(r"(?<=[0-9n])-(?=[0-9M])", "--", str(year)).replace(" (forecast)", " (f)")


def baseline_validation_rows(model: dict, bench: pd.DataFrame) -> str:
    """Table rows: line, model value, benchmark value, benchmark year/source.

    A line with several benchmarks gets one row per benchmark, the model
    value on the first only; a model-only line prints "--" as benchmark.
    """
    keys = {k for k, *_ in BV_LINES}
    stray = set(bench["line"]) - keys
    if stray:
        raise Pending(f"benchmarks for lines the table does not show: {sorted(stray)}")
    rows = []
    for key, label, scale, fmt, has_bench in BV_LINES:
        val = m(scale * float(model[key]), fmt).replace(",", "{,}")
        b = bench[bench["line"] == key]
        if has_bench and b.empty:
            raise Pending(f"no benchmark for {key}")
        if b.empty:
            rows.append(row_tex([label, val, "--", ""]))
            continue
        for i, (_, r) in enumerate(b.iterrows()):
            src, cite = bv_source(r["url"])
            rows.append(row_tex([label if i == 0 else "", val if i == 0 else "",
                                 m(float(r["value"]), fmt).replace(",", "{,}"),
                                 f"\\citet{{{cite}}}, {src}, {bv_year(r['year'])}"]))
    return "\n".join(rows)


def emit_baseline_validation() -> None:
    bv = BV_JSON
    src = f"{bv} + uk_ai_study/data/baseline_benchmarks.csv"
    emit("genBaselineValidationRows", lambda: baseline_validation_rows(jload(bv), bv_benchmarks()), "{}", src)

    def bench(line, year_prefix):
        d = bv_benchmarks()
        hit = d[(d["line"] == line) & d["year"].astype(str).str.startswith(year_prefix)]
        if len(hit) != 1:
            raise Pending(f"baseline_benchmarks.csv: no single {line} row for {year_prefix}")
        return float(hit["value"].iloc[0])
    emit("genBvEmployeesM", lambda: jload(bv)["employees_m"], "{:.2f}", bv)
    emit("genBvPopulationM", lambda: jload(bv)["population_m"], "{:.2f}", bv)
    emit("genBvLfsEmployeesM", lambda: bench("employees_m", "Jan"), "{:.2f}", src)
    emit("genBvRtiEmployeesM", lambda: bench("employees_m", "March"), "{:.2f}", src)
    emit("genBvProjPopulationM", lambda: bench("population_m", "mid-2027"), "{:.2f}", src)
    emit("genBvEmployeeGapPct",
         lambda: 100 * (1 - jload(bv)["employees_m"] / bench("employees_m", "Jan")), "{:.1f}", src)
    emit("genBvCashBenefitsBn", lambda: jload(bv)["cash_benefits_bn"], "{:.1f}", bv)
    emit("genBvHouseholdBenefitsBn", lambda: jload(bv)["household_benefits_bn"], "{:.0f}", bv)
    emit("genBvRelPovBhcPct", lambda: 100 * jload(bv)["relative_poverty_bhc_rate"], "{:.1f}", bv)
    emit("genBvGiniPct", lambda: 100 * jload(bv)["gini_bhc"], "{:.1f}", bv)


def main() -> None:
    # --- presets -----------------------------------------------------------
    for rel, prefix in [("central.json", "Central")]:
        emit(f"gen{prefix}CostBn",
             lambda rel=rel: jload(rel)["exchequer_cost"] / 1e9, source=rel)
    c = "central.json"
    emit("genCentralPovBhcPp",
         lambda: jload(c)["poverty_rate_change_bhc"] * 100, "{:.2f}", c)
    emit("genCentralPovAhcPp",
         lambda: jload(c)["poverty_rate_change_ahc"] * 100, "{:.2f}", c)
    emit("genCentralGiniChangePp",
         lambda: (jload(c)["gini_shocked"] - jload(c)["gini_baseline"]) * 100,
         "{:.2f}", c)
    emit("genBaselineGini", lambda: jload(c)["gini_baseline"], "{:.3f}", c)
    emit("genCentralDisplacedM",
         lambda: jload(c)["displaced_weighted"] / 1e6, "{:.1f}", c)
    for rel, name in [("wage_margin_central.json", "genWageMarginCentralCostBn"),
                      ("wage_margin_pss.json", "genWageMarginPssCostBn")]:
        emit(name, lambda rel=rel: jload(rel)["exchequer_cost"] / 1e9, source=rel)
    emit("genWageMarginPssGiniChangePp",
         lambda: (jload("wage_margin_pss.json")["gini_shocked"]
                  - jload("wage_margin_pss.json")["gini_baseline"]) * 100,
         "{:.2f}", "wage_margin_pss.json")

    # --- central Monte Carlo ----------------------------------------------
    mc = "robustness/central_monte_carlo.json"
    for stat, suf, fmt in [("mean", "Mean", "{:.1f}"), ("sd", "Sd", "{:.1f}"),
                           ("min", "Min", "{:.1f}"), ("max", "Max", "{:.1f}")]:
        emit(f"genCentralMcCost{suf}Bn",
             lambda stat=stat: jload(mc)["exchequer_cost_bn"][stat], fmt, mc)
    for key, base in [("poverty_change_bhc_pp", "genCentralMcPovBhc"),
                      ("gini_change_pp", "genCentralMcGini")]:
        emit(f"{base}MeanPp", lambda key=key: jload(mc)[key]["mean"], "{:.2f}", mc)
        emit(f"{base}SdPp", lambda key=key: jload(mc)[key]["sd"], "{:.2f}", mc)

    # --- incidence-family Monte Carlo -------------------------------------
    imc = "robustness/incidence_monte_carlo.json"
    for fam, Fam in FAMILY_MACRO.items():
        emit(f"genInc{Fam}CostMeanBn",
             lambda fam=fam: jload(imc)[fam]["exchequer_cost_bn"]["mean"],
             "{:.1f}", imc)
        emit(f"genInc{Fam}CostSdBn",
             lambda fam=fam: jload(imc)[fam]["exchequer_cost_bn"]["sd"],
             "{:.1f}", imc)
        emit(f"genInc{Fam}PovBhcMeanPp",
             lambda fam=fam: jload(imc)[fam]["poverty_change_bhc_pp"]["mean"],
             "{:.2f}", imc)
        emit(f"genInc{Fam}GiniMeanPp",
             lambda fam=fam: jload(imc)[fam]["gini_change_pp"]["mean"],
             "{:.2f}", imc)

    def fam_span(key, agg):
        d = jload(imc)
        return agg(d[f][key]["mean"] for f in FAMILY_MACRO)

    emit("genIncFamilyCostMeanMinBn",
         lambda: fam_span("exchequer_cost_bn", min), "{:.1f}", imc)
    emit("genIncFamilyCostMeanMaxBn",
         lambda: fam_span("exchequer_cost_bn", max), "{:.1f}", imc)
    emit("genIncFamilyPovBhcMeanMinPp",
         lambda: fam_span("poverty_change_bhc_pp", min), "{:.2f}", imc)
    emit("genIncFamilyPovBhcMeanMaxPp",
         lambda: fam_span("poverty_change_bhc_pp", max), "{:.2f}", imc)
    emit("genIncFamilyGiniMeanMinPp",
         lambda: fam_span("gini_change_pp", min), "{:.2f}", imc)
    emit("genIncFamilyGiniMeanMaxPp",
         lambda: fam_span("gini_change_pp", max), "{:.2f}", imc)

    # --- seed-0 incidence families ----------------------------------------
    s5 = "incidence/summary_five.csv"
    def five():
        return csv(s5).set_index("family")
    for fam, Fam in FAMILY_MACRO.items():
        emit(f"genSeedZero{Fam}CostBn",
             lambda fam=fam: float(five().loc[fam, "exchequer_cost_bn"]),
             "{:.1f}", s5)
        emit(f"genSeedZero{Fam}PovBhcPp",
             lambda fam=fam: float(five().loc[fam, "poverty_change_bhc_pp"]),
             "{:.2f}", s5)
        emit(f"genSeedZero{Fam}GiniPp",
             lambda fam=fam: float(five().loc[fam, "gini_change_pp"]),
             "{:.2f}", s5)

    # --- second point of the duration break-even --------------------------
    dt = "robustness/duration_takeup_sensitivity.json"
    emit("genDurSixMoCostMeanBn",
         lambda: jload(dt)["half_earnings_retention"]["results"]["exchequer_cost_bn"]["mean"], "{:.1f}", dt)

    # --- policy reforms, seed 0 -------------------------------------------
    ps = "policy/summary.csv"
    def pol():
        d = csv(ps)
        return d[d["family"] == "exposure"].set_index("reform")
    for reform, Ref in REFORM_MACRO.items():
        emit(f"gen{Ref}CostBn",
             lambda reform=reform: float(pol().loc[reform, "gross_cost_bn"]),
             "{:.1f}", ps)
        emit(f"gen{Ref}CostPerPpAhcBn",
             lambda reform=reform: float(pol().loc[reform, "cost_per_pp_ahc_bn"]),
             "{:.1f}", ps)

    def decile_share(reform, deciles):
        d = jload(f"policy/{reform}_exposure.json")["decile_benefit_share_pct"]
        return sum(d[str(i)] for i in deciles)

    emit("genRoneTopThreeDecileSharePct",
         lambda: decile_share("R1_wage_insurance", range(8, 11)),
         "{:.0f}", "policy/R1_wage_insurance_exposure.json")
    emit("genRtwoBottomFiveDecileSharePct",
         lambda: decile_share("R2_uc_circuit_breaker", range(1, 6)),
         "{:.0f}", "policy/R2_uc_circuit_breaker_exposure.json")
    emit("genRthreeBottomFiveDecileSharePct",
         lambda: decile_share("R3_cap_suspension_taper_cut", range(1, 6)),
         "{:.0f}", "policy/R3_cap_suspension_taper_cut_exposure.json")

    # --- policy Monte Carlo -----------------------------------------------
    pmc = "robustness/policy_monte_carlo.json"
    pmc_keys = {"Rone": "R1_wage_insurance_exposure",
                "Rtwo": "R2_uc_circuit_breaker_exposure",
                "Rthree": "R3_cap_suspension_taper_cut_exposure"}
    for Ref, key in pmc_keys.items():
        emit(f"gen{Ref}McCostMeanBn",
             lambda key=key: jload(pmc)[key]["exchequer_cost_bn"]["mean"],
             "{:.1f}", pmc)
        emit(f"gen{Ref}McCostSdBn",
             lambda key=key: jload(pmc)[key]["exchequer_cost_bn"]["sd"],
             "{:.2f}", pmc)
        emit(f"gen{Ref}McPovBhcMeanPp",
             lambda key=key: jload(pmc)[key]["poverty_change_bhc_pp"]["mean"],
             "{:.2f}", pmc)
        emit(f"gen{Ref}McPovBhcSdPp",
             lambda key=key: jload(pmc)[key]["poverty_change_bhc_pp"]["sd"],
             "{:.2f}", pmc)

    # --- caseloads ---------------------------------------------------------
    cl = "caseloads/central.json"
    emit("genCaseloadNetNewUcBenunitsK",
         lambda: jload(cl)["net_new_uc_benunits_thousands"], "{:.0f}", cl)
    emit("genCaseloadNewUcPersonsK",
         lambda: jload(cl)["new_uc_persons_thousands"], "{:.0f}", cl)
    emit("genCaseloadUcSpendChangeBn",
         lambda: jload(cl)["uc_spend_change_bn"], "{:.1f}", cl)

    # --- adjustment margin -------------------------------------------------
    mw = "robustness/mixed_wage_adjustment.json"

    def mixed(end, key):
        rows = jload(mw)["mixed_adjustment"]
        return rows[0 if end == "wage" else -1][key]

    for end, Pref in [("wage", "genMixedWageCut"), ("disp", "genMixedDisplacement")]:
        emit(f"{Pref}CostBn",
             lambda end=end: mixed(end, "exchequer_cost_bn"), "{:.1f}", mw)
        emit(f"{Pref}PovBhcPp",
             lambda end=end: mixed(end, "poverty_change_bhc_pp"), "{:.2f}", mw)
        emit(f"{Pref}GiniPp",
             lambda end=end: mixed(end, "gini_change_pp"), "{:.2f}", mw)

    # --- scenario grid -----------------------------------------------------
    gr = "jr16/grid.csv"
    emit("genGridCells", lambda: len(csv(gr)), "{:d}", gr)
    emit("genGridGiniMinPp", lambda: float(csv(gr)["gini_change_pp"].min()),
         "{:.2f}", gr)
    emit("genGridGiniMaxPp", lambda: float(csv(gr)["gini_change_pp"].max()),
         "{:.2f}", gr)

    # --- index sensitivity -------------------------------------------------
    ix = "robustness/index_sensitivity_full.json"

    def ix_span(key, agg):
        d = jload(ix)["results"]
        return agg(v[key] for v in d.values())

    emit("genIndexCostMinBn",
         lambda: ix_span("exchequer_cost_bn", min), "{:.1f}", ix)
    emit("genIndexCostMaxBn",
         lambda: ix_span("exchequer_cost_bn", max), "{:.1f}", ix)
    emit("genIndexGiniMinPp",
         lambda: ix_span("gini_change_pp", min), "{:.2f}", ix)
    emit("genIndexGiniMaxPp",
         lambda: ix_span("gini_change_pp", max), "{:.2f}", ix)
    emit("genIndexPovBhcMinPp",
         lambda: ix_span("poverty_change_bhc_pp", min), "{:.2f}", ix)
    emit("genIndexPovBhcMaxPp",
         lambda: ix_span("poverty_change_bhc_pp", max), "{:.2f}", ix)

    # --- dividend recycling -----------------------------------------------
    rc = "tax_composition/recycling_case.json"
    emit("genRecyclingDividendsBn",
         lambda: jload(rc)["recycled_dividends_bn"], "{:.1f}", rc)
    emit("genRecyclingGiniChangePp",
         lambda: jload(rc)["recycling_minus_central"]["gini_pp"], "{:.2f}", rc)

    emit_extended()
    emit_revision()
    emit_next_runs()
    emit_post()
    emit_takeup()
    emit_wage_cut()
    emit_evidence()
    emit_review()
    emit_baseline_validation()
    check_directions()
    define_used_but_missing()

    # --- write -------------------------------------------------------------
    header = [
        "% values_generated.tex — machine-generated by analysis/emit_tex_values.py",
        # no wall-clock timestamp: the file is a pure function of results/
        # and the code, so its hash in results/BUILD_MANIFEST.json can be
        # reproduced and compared by rebuild.py --check
        "% generated from canonical files under results/. DO NOT EDIT BY HAND.",
        f"% certified data build: {_build_id()}",
        f"% {len(missing)} macro(s) pending (source missing, incomplete or stale).",
        "% \\GENPENDING marks a value whose canonical source was missing,",
        "% incomplete or stale at emit time: a boxed 'pending' that builds in",
        "% text and math. \\GENPENDINGROW stands in for a whole table row.",
        "\\providecommand{\\GENPENDING}{\\fbox{\\textbf{\\textcolor{red}{pending}}}}",
        "\\providecommand{\\GENPENDINGROW}{\\multicolumn{2}{l}{\\GENPENDING} \\\\}",
        "\\providecommand{\\GENMISSING}{\\GENPENDING}",
        "",
    ]
    OUT.write_text("\n".join(header + lines) + "\n")
    print(f"wrote {OUT} ({len(emitted)} macros)")
    if missing:
        print(f"WARNING: {len(missing)} macros pending:")
        for m in missing:
            print("  " + m)
        if "--strict" in sys.argv:
            sys.exit(1)


if __name__ == "__main__":
    main()
