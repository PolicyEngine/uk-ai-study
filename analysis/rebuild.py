#!/usr/bin/env python3
"""Attested clean-room rebuild driver for results/ (issue #1, R2-1).

Replaces the ad-hoc regenerate_all.sh sequence with a complete, explicit
manifest/DAG of every tracked file under results/ and the analysis script
that produces it.

Modes
-----
  python analysis/rebuild.py --dry-run     Print the topologically ordered
                                           DAG, per-stage commands, declared
                                           outputs and dependencies. No work.
  python analysis/rebuild.py --check       Verify the current results/ tree
                                           against the manifest and against
                                           results/BUILD_MANIFEST.json: the
                                           per-file hashes of results/ and
                                           the hashes of the presentation
                                           files (paper/values_generated.tex,
                                           paper/main.pdf), plus the code
                                           (analysis/, uk_ai_study/,
                                           statesim/), packaged data
                                           (uk_ai_study/data/*.csv) and lock
                                           files (uv.lock, pyproject.toml)
                                           recorded at attest time
                                           (SCRIPT-/DATA-/LOCK-STALE). Exits non-zero
                                           and lists every missing, empty,
                                           unmapped (tracked-but-not-in-
                                           manifest) and stale file. It also
                                           prints, as a note, the stages
                                           whose current outputs did not
                                           come out of a clean-room build.
  python analysis/rebuild.py               Full clean-room rebuild:
                                           1. `git worktree add --detach` a
                                              pristine checkout of HEAD into
                                              a temp build root;
                                           2. symlink the (untracked) data/
                                              directory into it;
                                           3. run every stage in topological
                                              order with cwd = build root, so
                                              all scripts' relative
                                              Path("results"/...) writes land
                                              in the temp root, never in the
                                              working tree;
                                           4. validate all manifest outputs
                                              exist and are non-empty;
                                           5. atomically publish: one
                                              `rsync -a --delete` of the
                                              built results/ over the repo's
                                              results/ (non-generated files
                                              preserved via copy-in before
                                              publish);
                                           6. write results/BUILD_MANIFEST.json
                                              (git commit, timestamp, per-file
                                              sha256, per-script sha256, seed
                                              policy).
  Options: --stages A B   run only these stages (plus nothing else; deps are
                          NOT auto-added — for debugging),
           --keep-build   keep the temp worktree on failure/success.

Design notes
------------
* Scripts are never edited: every analysis script resolves output paths
  either relative to cwd (Path("results"/...)) or relative to its own file
  (ROOT = parents[1]). Both resolve inside the worktree build root, so the
  clean-room build needs no RESULTS_DIR plumbing and is immune to the
  parallel edits in uk_ai_study/shocks.py, incidence_scenarios.py and
  tax_composition.py: the manifest declares file NAMES and ordering only,
  not file contents, seeds beyond the scripts' own fixed conventions, or
  scenario internals.
* Stage stdout/stderr is teed to results/robustness/sensitivity_run.log in
  the build root (that tracked log file is thereby regenerated too).
* results/RESTAMP_LOG.json records the verified restamp of the draw
  checkpoints (analysis/restamp_checkpoints.py); it is not a stage output,
  so it is declared NON_GENERATED and carried through publish.
* Household arrays of runs 15 and 16 and of the wage-cut run are written
  outside results/ (``../ai-study-household-arrays``,
  ``../ai-study-wage-cut-arrays`` relative to the checkout). In a clean-room
  build "the checkout" is the temporary worktree, so the obr_benchmark stage
  writes them beside it and obr_household_deciles reads them from there.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import shutil
import subprocess
import sys
import tempfile
import time
import os
import platform
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
ATTESTATION = "BUILD_MANIFEST.json"
BUILD_LOG = "robustness/sensitivity_run.log"
IGNORED_RESULT_FILES = {".DS_Store"}

# Tracked files under results/ that no analysis script produces (documentation
# etc.). Preserved verbatim across an atomic publish.
# robustness/index_runs_20draw_summary.json is produced by
# analysis/dynamics/index_runs.py (20 draws per index, about an hour on the
# certified build), run outside the clean room and kept verbatim; provenance
# is in the file's _metadata.
NON_GENERATED = ["RESTAMP_LOG.json", "robustness/index_runs_20draw_summary.json"]

PY = sys.executable or "python3"

# latexmk where installed, otherwise tectonic (both build paper/main.pdf)
LATEX_CMD = (
    ["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error",
     "-cd", "paper/main.tex"]
    if shutil.which("latexmk")
    else ["tectonic", "--keep-logs", "paper/main.tex"]
)

# ---------------------------------------------------------------------------
# Manifest: stage -> command, declared outputs (relative to results/),
# declared data inputs (relative to repo root), and upstream stage deps
# ("after" = stages whose outputs this stage reads or overwrites).
# "resumable": the stage checkpoints its draws/cells (stamped with the
# certified data build and code fingerprint) and accepts --resume; the
# clean-room build never passes it, the stage-by-stage driver may.
# NOTE: the preset list mirrors uk_ai_study.shocks.PRESETS at the time of
# writing; run_all.py iterates PRESETS at runtime, and --check will flag any
# divergence (missing or extra tracked files), so a PRESETS change surfaces
# loudly rather than silently.
# ---------------------------------------------------------------------------
# Certified Microcosm UK 2024-25 build pinned by policyengine[uk] (see
# uk_ai_study/data.py); its sha256 is checked by policyengine.py on load.
#: the certified dataset as policyengine.py materialises it (6.28 and later
#: keep each build under data/releases/<release>/<build id>/)
MICROCOSM_INPUTS = ["data/releases/microcosm-uk-2024-25-national/"
                    "uk-frs-calibration-attempt-20261211T015746Z-e735f9c8/microcosm_uk_2024_25.h5"]

MANIFEST = [
    {
        "stage": "presets",
        "cmd": [PY, "analysis/run_all.py"],
        "outputs": [
            "central.json", "low.json", "high.json",
            "central_youth_tilted.json",
            "central_ripple.json", "central_ripple_low.json",
            "central_ripple_high.json",
            "wage_margin_central.json", "wage_margin_pss.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "jr16_figs",
        "cmd": [PY, "analysis/replicate_jr16.py", "figs"],
        "outputs": [
            "jr16/fig4_1_transition_by_decile.csv",
            "jr16/fig4_2_wage_gain_by_decile.csv",
            "jr16/fig4_3_capital_by_decile.csv",
            "jr16/fig4_4_decomposition.csv",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "jr16_grid",
        "cmd": [PY, "analysis/replicate_jr16.py", "grid"],
        "outputs": ["jr16/grid.csv"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "resumable": True,
    },
    {
        "stage": "incidence",
        "cmd": [PY, "analysis/incidence_scenarios.py"],
        "outputs": [
            "incidence/exposure.json", "incidence/junior.json",
            "incidence/uniform.json", "incidence/compression.json",
            "incidence/uniform_compound.json",
            "incidence/compression_compound.json",
            "incidence/summary.csv",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "measured_incidence",
        "cmd": [PY, "analysis/measured_incidence.py"],
        "outputs": ["incidence/klein_top_loaded.json", "incidence/summary_five.csv"],
        "inputs": MICROCOSM_INPUTS,
        "after": ["incidence"],  # extends the four-family summary to five
    },
    {
        "stage": "appendix_fast",
        "cmd": [PY, "analysis/appendix.py", "fast"],
        "outputs": [
            "appendix/baseline_distributions.csv",
            "appendix/b1_market_income_less_capital.png",
            "appendix/b2_capital_income.png",
            "appendix/b3_benefits.png",
            "appendix/b4_tax_and_ni.png",
            "appendix/b5_disposable_income.png",
            "appendix/exposure_incidence_by_decile.png",
            "appendix/complementarity_incidence_by_decile.png",
            "appendix/job_loss_by_major_group.csv",
            "appendix/b7_uniform_vs_ai_decile.csv",
            "appendix/b7_uniform_vs_ai_decile.png",
            "appendix/b8_alternative_index_decile.csv",
            "appendix/b8_alternative_index_decile.png",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "appendix_decomp",
        "cmd": [PY, "analysis/appendix.py", "decomp"],
        "outputs": ["appendix/decomposition_ci.csv",
                    "appendix/decile_ranking_sensitivity.csv"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "appendix_grids",
        "cmd": [PY, "analysis/appendix.py", "grids"],
        "outputs": ["appendix/grid_deciles_capital.csv"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "resumable": True,
    },
    {
        # one baseline simulation; benchmarks are packaged data
        # (uk_ai_study/data/baseline_benchmarks.csv, hashed via DATA_GLOBS)
        "stage": "baseline_validation",
        "cmd": [PY, "analysis/baseline_validation.py"],
        "outputs": ["appendix/baseline_validation.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "robustness",
        "cmd": [PY, "analysis/robustness.py", "fast"],
        "outputs": [
            "robustness/exposure_sensitivity.json",
            "robustness/uniform_comparator.json",
            "robustness/age_exposure_moments.csv",
            "robustness/occupation_vs_ashe.csv",
            "robustness/occupation_coverage.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
    },
    {
        "stage": "monte_carlo",
        "cmd": [PY, "analysis/monte_carlo_families.py"],
        "outputs": [
            "robustness/incidence_draws_five.csv",
            "robustness/policy_draws.csv",
            "robustness/incidence_monte_carlo.json",
            "robustness/policy_monte_carlo.json",
            "robustness/central_monte_carlo.json",
            "robustness/central_cost_components_draws.csv",
            "robustness/central_cost_decomposition.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
        "resumable": True,
    },
    {
        "stage": "index_sensitivity",
        "cmd": [PY, "analysis/index_sensitivity.py"],
        "outputs": [
            "robustness/index_sensitivity_full.json",
            "robustness/index_sensitivity.png",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
    },
    {
        "stage": "duration_takeup",
        "cmd": [PY, "analysis/sensitivity_duration_takeup.py"],
        "outputs": [
            "robustness/duration_takeup_draws.csv",
            "robustness/duration_takeup_sensitivity.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": ["monte_carlo"],  # reads robustness/incidence_draws_five.csv
        "log": True,
        "resumable": True,
    },
    {
        "stage": "duration_reforms",
        "cmd": [PY, "analysis/sensitivity_duration_reforms.py"],
        "outputs": [
            "robustness/duration_reform_draws.csv",
            "robustness/duration_reform_ranking.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
        "resumable": True,
    },
    {
        "stage": "wage_tier",
        "cmd": [PY, "analysis/sensitivity_wage_tier.py"],
        "outputs": [
            "robustness/measured_wage_tier_draws.csv",
            "robustness/measured_wage_tier_sensitivity.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
        "resumable": True,
    },
    {
        "stage": "mixed_wage_adjustment",
        "cmd": [PY, "analysis/sensitivity_mixed_wage_adjustment.py"],
        "outputs": [
            "robustness/mixed_adjustment.csv",
            "robustness/survivor_wage_grid.csv",
            "robustness/mixed_wage_adjustment.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
    },
    {
        "stage": "dividend_coverage",
        "cmd": [PY, "analysis/sensitivity_dividend_coverage.py"],
        "outputs": [
            "robustness/dividend_coverage_draws.csv",
            "robustness/dividend_coverage.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
        "resumable": True,
    },
    {
        "stage": "paper_scenarios",
        "cmd": [PY, "analysis/paper_scenarios.py"],
        "outputs": [
            "paper_scenarios/brynjolfsson_canaries_2025.json",
            "paper_scenarios/hosseini_lichtinger_2026.json",
            "paper_scenarios/hosseini_lichtinger_2026_adopter_scaled.json",
            "paper_scenarios/klein_teeselink_2025.json",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "policy",
        "cmd": [PY, "analysis/policy_counterfactuals.py"],
        "outputs": [
            "policy/R1_wage_insurance_exposure.json",
            "policy/R1_wage_insurance_junior.json",
            "policy/R1_wage_insurance_uniform.json",
            "policy/R2_uc_circuit_breaker_exposure.json",
            "policy/R3_cap_suspension_taper_cut_exposure.json",
            "policy/summary.csv",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "caseloads",
        "cmd": [PY, "analysis/caseloads.py"],
        "outputs": [
            "caseloads/central.json", "caseloads/low.json", "caseloads/high.json",
            "caseloads/incidence_exposure.json", "caseloads/incidence_junior.json",
            "caseloads/incidence_uniform.json", "caseloads/incidence_compression.json",
            "caseloads/summary.csv", "caseloads/caseloads.png",
        ],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "tax_composition",
        "cmd": [PY, "analysis/tax_composition.py"],
        "outputs": [
            "tax_composition/composition_grid.csv",
            "tax_composition/composition_sims.csv",
            "tax_composition/recycling_case.json",
            "tax_composition/revenue_shortfall_phi.png",
        ],
        "inputs": MICROCOSM_INPUTS,
        # own capital-off simulations; no longer reads results/jr16/grid.csv
        "after": [],
        "resumable": True,
    },
    {
        "stage": "gender",
        "cmd": [PY, "analysis/gender.py"],
        "outputs": ["appendix/gender_incidence.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "poverty_decomposition",
        "cmd": [PY, "analysis/poverty_decomposition.py"],
        "outputs": ["robustness/poverty_decomposition.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "recession_backcast",
        "cmd": [PY, "analysis/recession_backcast.py"],
        "outputs": ["robustness/recession_backcast.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
    },
    {
        "stage": "figures",
        "cmd": [PY, "analysis/figures.py"],
        "outputs": [
            "jr16/fig4_1_transition.png", "jr16/fig4_2_wages.png",
            "jr16/fig4_3_capital.png", "jr16/fig4_4_decomposition.png",
            "jr16/fig4_5_disposable_grid.png", "jr16/fig4_6_exchequer_grid.png",
            "jr16/fig4_7_gini_grid.png",
            "appendix/b9_grid_by_decile.png",
            "appendix/b11_grid_no_capital.png",
            "appendix/decomposition_ci.png",
            "incidence/incidence_families.png",
            "policy/policy_reforms.png",
        ],
        "inputs": [],
        # presentation layer: reads jr16 CSVs, appendix CSVs, incidence JSONs,
        # the 50-draw policy draws and the seed-0 policy JSONs
        # appendix_fast: appendix_restyle() redraws its B.1-B.5, B.7 and B.8
        # PNGs from its CSVs, so it must run after that stage
        "after": ["jr16_figs", "jr16_grid", "appendix_fast", "appendix_decomp",
                  "appendix_grids", "incidence", "measured_incidence",
                  "monte_carlo", "policy"],
    },
    # Runs 15 and 16 (Fiscal Studies revision, run 13 Nov 2026)
    {
        "stage": "obr_benchmark",
        # labour force: Microcosm's own 16+ active population (see next_runs.py)
        "cmd": [PY, "analysis/next_runs.py", "obr"],
        "outputs": ["next_runs/obr_benchmark_draws.csv", "next_runs/obr_benchmark_deciles.csv",
                    "next_runs/obr_benchmark_decile_family.csv", "next_runs/obr_benchmark.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "resumable": True,
    },
    {
        "stage": "capital_variants",
        "cmd": [PY, "analysis/next_runs.py", "capital"],
        "outputs": ["next_runs/capital_variants_draws.csv", "next_runs/capital_variants_deciles.csv",
                    "next_runs/capital_variants_decile_family.csv", "next_runs/capital_variants.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": ["dividend_coverage"],  # pairs with its central draws
        "resumable": True,
    },
    {
        "stage": "obr_household_deciles",
        # no simulation: run 15's household arrays -> flows by decile,
        # cross-checked against obr_benchmark_deciles.csv
        "cmd": [PY, "analysis/post_next_runs.py"],
        "outputs": ["next_runs/obr_household_deciles.csv"],
        "inputs": [],
        "after": ["obr_benchmark"],
    },
    {
        "stage": "takeup",
        "cmd": [PY, "analysis/displaced_takeup_runs.py"],
        "outputs": ["takeup/takeup_draws.csv", "takeup/takeup_deciles.csv",
                    "takeup/takeup_runs.json"],
        "inputs": MICROCOSM_INPUTS,
        # pairs with run 15 and the central dividend-coverage draws; reads
        # the u = 7 wage bill from the tax-composition grid
        "after": ["obr_benchmark", "dividend_coverage", "tax_composition"],
        "log": True,
        "resumable": True,
    },
    {
        "stage": "wage_cut",
        "cmd": [PY, "analysis/wage_cut_household.py"],
        "outputs": ["wage_cut/wage_cut_draws.csv", "wage_cut/wage_cut_deciles.csv",
                    "wage_cut/wage_cut_decile_family.csv", "wage_cut/wage_cut.json"],
        "inputs": MICROCOSM_INPUTS,
        # each draw removes the wage bill of the central draw of the same
        # seed (asserted inside apply_wage_margin_shock); paired with the
        # dividend-coverage central draws in post_wage_cut.py
        "after": [],
        "log": True,
        "resumable": True,
    },
    {
        "stage": "breakeven_wage",
        "cmd": [PY, "analysis/breakeven_wage_draws.py"],
        "outputs": ["robustness/breakeven_wage_draws.csv", "robustness/breakeven_wage_draws.json"],
        "inputs": MICROCOSM_INPUTS,
        # seeds 0-19 of the central preset at +2.6 and +5 per cent survivor
        # wages; the +2.6 rows reproduce the exposure rows of
        # incidence_draws_five.csv
        "after": [],
        "log": True,
        "resumable": False,
    },
    {
        "stage": "evidence",
        # scores the per-state arrays written by `python -m statesim.evidence
        # run ...` (about 980 simulations; arrays outside the repo, see
        # STATESIM_OUT in statesim/run.py)
        "cmd": [PY, "-m", "statesim.evidence", "score", "results/evidence/evidence_results.json"],
        "outputs": ["evidence/evidence_results.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
    },
    {
        "stage": "ni_basis",
        # the main case with NI on annual pay and by pay period, from saved runs
        "cmd": [PY, "-m", "statesim.evidence", "ni-basis", "results/evidence/ni_basis.json"],
        "outputs": ["evidence/ni_basis.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
    },
    {
        "stage": "wage_cuts",
        # scores the arrays of `python -m statesim.wage_cuts run` (20 simulations)
        # against the main-case arrays of statesim.evidence
        "cmd": [PY, "-m", "statesim.wage_cuts", "score", "results/evidence/wage_cuts.json"],
        "outputs": ["evidence/wage_cuts.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
    },
    {
        "stage": "deciles",
        # the same arrays by income decile, checked against wage_cuts.json
        "cmd": [PY, "-m", "statesim.deciles", "results/evidence/deciles.json"],
        "outputs": ["evidence/deciles.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": ["wage_cuts"],
        "log": True,
    },
    {
        "stage": "indices",
        # the main case under six exposure indices, from the evidence arrays
        "cmd": [PY, "-m", "statesim.indices", "results/evidence/indices.json"],
        "outputs": ["evidence/indices.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": ["evidence", "deciles"],
        "log": True,
    },
    {
        "stage": "policy_main_case",
        # scores the per-state arrays written by `python -m statesim.policy run
        # R2|R3` (310 simulations) and the main-case arrays of statesim.evidence
        "cmd": [PY, "-m", "statesim.policy", "score", "results/evidence/policy_main_case.json"],
        "outputs": ["evidence/policy_main_case.json"],
        "inputs": MICROCOSM_INPUTS,
        "after": [],
        "log": True,
    },
    {
        "stage": "tex_values",
        # --strict: a stale or incomplete source fails the build instead of
        # printing \GENPENDING; post_takeup_runs.py and post_wage_cut.py are
        # libraries the emitter imports, not stages
        "cmd": [PY, "analysis/emit_tex_values.py", "--strict"],
        "outputs": [],
        "repo_outputs": ["paper/values_generated.tex"],
        "inputs": [],
        # every stage whose outputs the emitter reads
        "after": [
            "presets", "breakeven_wage", "jr16_figs", "jr16_grid", "incidence",
            "measured_incidence", "appendix_fast", "appendix_decomp",
            "appendix_grids", "robustness", "monte_carlo",
            "index_sensitivity", "duration_takeup", "duration_reforms",
            "wage_tier", "mixed_wage_adjustment", "dividend_coverage",
            "paper_scenarios", "policy", "caseloads", "tax_composition",
            "gender", "poverty_decomposition", "recession_backcast",
            "figures", "obr_benchmark", "capital_variants",
            "obr_household_deciles", "takeup", "wage_cut", "evidence",
            "policy_main_case", "ni_basis", "wage_cuts", "deciles", "indices",
            "baseline_validation",
        ],
    },
    {
        "stage": "paper_pdf",
        "cmd": LATEX_CMD,
        "outputs": [],
        "repo_outputs": ["paper/main.pdf"],
        "inputs": [],
        "after": ["tex_values"],
    },
]


# ---------------------------------------------------------------------------
# DAG utilities
# ---------------------------------------------------------------------------
def topo_order(manifest):
    by_name = {s["stage"]: s for s in manifest}
    order, seen, visiting = [], set(), set()

    def visit(name):
        if name in seen:
            return
        if name in visiting:
            raise SystemExit(f"cycle in manifest at stage {name}")
        visiting.add(name)
        for dep in by_name[name]["after"]:
            visit(dep)
        visiting.discard(name)
        seen.add(name)
        order.append(name)

    for s in manifest:
        visit(s["stage"])
    return [by_name[n] for n in order]


def all_outputs(manifest):
    out = []
    for s in manifest:
        out.extend(s["outputs"])
    dupes = {o for o in out if out.count(o) > 1}
    if dupes:
        raise SystemExit(f"manifest declares duplicate outputs: {sorted(dupes)}")
    return out


def tracked_results_files():
    txt = subprocess.run(
        ["git", "ls-files", "results/"], cwd=ROOT,
        capture_output=True, text=True, check=True,
    ).stdout
    return [line[len("results/"):] for line in txt.splitlines() if line.strip()]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Code and input coverage of the attestation (issue #14, audit item 4a).
# Everything in the checkout that determines the results is hashed at attest
# time and re-checked by --check, one section per kind:
#   script_sha256 : Python code (analysis/, uk_ai_study/, statesim/)
#   data_sha256   : packaged data files the code reads (uk_ai_study/data/)
#   lock_sha256   : the resolved environment (uv.lock, pyproject.toml)
# The private Microcosm dataset is covered separately by "inputs".
# ---------------------------------------------------------------------------
SCRIPT_DIRS = ("analysis", "uk_ai_study", "statesim")
DATA_GLOBS = ("uk_ai_study/data/*.csv",)
LOCK_FILES = ("uv.lock", "pyproject.toml")

#: attestation section -> (failure label prefix, what the section covers)
SOURCE_SECTIONS = {
    "script_sha256": ("SCRIPT", "code"),
    "data_sha256": ("DATA", "packaged data"),
    "lock_sha256": ("LOCK", "lock"),
}


def source_files(root: Path) -> dict[str, list[Path]]:
    """The files each attestation section covers, under checkout ``root``."""
    scripts = sorted(f for d in SCRIPT_DIRS for f in (root / d).glob("*.py"))
    data = sorted(f for g in DATA_GLOBS for f in root.glob(g))
    locks = [root / rel for rel in LOCK_FILES if (root / rel).is_file()]
    return {"script_sha256": scripts, "data_sha256": data, "lock_sha256": locks}


def source_hashes(root: Path) -> dict[str, dict[str, str]]:
    """sha256 of every covered file, keyed by section then repo-relative path."""
    return {
        section: {str(f.relative_to(root)): sha256(f) for f in files}
        for section, files in source_files(root).items()
    }


def check_sources(att: dict, root: Path) -> list[str]:
    """Compare the checkout's code, data and lock files with the attestation.

    A section absent from an older attestation (while the checkout has
    files of that kind) is reported once as NOT-ATTESTED (re-attest to
    record it) rather than per file."""
    problems = []
    current = source_files(root)
    for section, (label, what) in SOURCE_SECTIONS.items():
        attested = att.get(section)
        if not attested:
            if not current[section]:
                continue  # nothing of this kind in the checkout to cover
            problems.append(f"{label}-NOT-ATTESTED  attestation has no {section} section: "
                            f"{what} files are not covered; re-attest or rebuild")
            continue
        for rel, digest in attested.items():
            p = root / rel
            if not p.exists():
                problems.append(f"{label}-DELETED {rel}  (attested {what} file absent)")
            elif sha256(p) != digest:
                problems.append(f"{label}-STALE {rel}  ({what} changed since the attestation; "
                                "re-attest or rebuild)")
        for f in current[section]:
            rel = str(f.relative_to(root))
            if rel not in attested:
                problems.append(f"{label}-UNATTESTED {rel}  (not in attestation)")
    return problems


def portable_cmd(cmd: list[str]) -> list[str]:
    """A stage command as recorded in the attestation: the interpreter by
    name, so no machine-specific (or temporary) path enters the repository."""
    return [Path(c).name if c == PY else c for c in cmd]


def package_versions(names) -> dict[str, str | None]:
    """Installed distribution versions, with explicit nulls for source-only deps."""
    versions = {}
    for name in names:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return versions


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------
def dry_run(manifest):
    ordered = topo_order(manifest)
    outputs = all_outputs(manifest)
    tracked = tracked_results_files()
    generated_tracked = [t for t in tracked
                         if t not in NON_GENERATED
                         and t not in (ATTESTATION, BUILD_LOG)]
    mapped = [t for t in generated_tracked if t in outputs]
    print(f"DAG: {len(ordered)} stages, {len(outputs)} declared outputs")
    print(f"Coverage: {len(mapped)}/{len(generated_tracked)} generated tracked "
          f"files mapped ({len(NON_GENERATED)} declared non-generated: "
          f"{NON_GENERATED}; build log: {BUILD_LOG})")
    for i, s in enumerate(ordered, 1):
        after = f"  after: {', '.join(s['after'])}" if s["after"] else ""
        print(f"\n[{i:2d}] {s['stage']}{after}")
        print(f"     cmd: {' '.join(s['cmd'])}")
        print(f"     inputs: {', '.join(s['inputs']) or '(upstream results only)'}")
        print(f"     outputs ({len(s['outputs'])}): "
              + ", ".join(s["outputs"]))
    unmapped = [t for t in generated_tracked if t not in outputs]
    extra = [o for o in outputs if o not in generated_tracked]
    if unmapped:
        print(f"\nWARNING tracked-but-unmapped: {unmapped}")
    if extra:
        print(f"\nNOTE declared-but-untracked (will become newly tracked): {extra}")


def check(manifest, results_dir: Path = RESULTS, verify_hashes: bool = True) -> int:
    outputs = all_outputs(manifest)
    tracked = tracked_results_files()
    problems, notes = [], []

    for rel in outputs:
        p = results_dir / rel
        if not p.exists():
            problems.append(f"MISSING   {rel}")
        elif p.stat().st_size == 0:
            problems.append(f"EMPTY     {rel}")

    known = set(outputs) | set(NON_GENERATED) | {ATTESTATION, BUILD_LOG}
    for t in tracked:
        if t not in known:
            problems.append(f"UNMAPPED  {t}  (tracked in git, not in manifest)")

    att_path = results_dir / ATTESTATION
    if verify_hashes:
        if not att_path.exists():
            problems.append(f"NO-ATTEST {ATTESTATION} absent — tree is not an "
                            "attested clean-room build")
        else:
            att = json.loads(att_path.read_text())
            for rel, digest in att.get("files", {}).items():
                p = results_dir / rel
                if not p.exists():
                    problems.append(f"DELETED   {rel}  (attested file absent)")
                elif sha256(p) != digest:
                    problems.append(f"STALE     {rel}  (hash != attestation)")
            actual = {
                str(p.relative_to(results_dir))
                for p in results_dir.rglob("*")
                if p.is_file()
                and p.name != ATTESTATION
                and p.name not in IGNORED_RESULT_FILES
            }
            attested = set(att.get("files", {}))
            for rel in sorted(actual - attested):
                problems.append(f"EXTRA     {rel}  (not in attested tree)")
            for rel in outputs:
                if rel not in att.get("files", {}):
                    problems.append(f"UNATTESTED {rel}  (not in attestation)")
            for rel, digest in att.get("inputs", {}).items():
                p = ROOT / rel
                if not p.exists():
                    # the dataset is private and untracked: its absence (CI,
                    # a fresh clone) leaves the input unverified, not stale
                    notes.append(f"input {rel} not present; its attested hash was not verified")
                elif sha256(p) != digest:
                    problems.append(f"INPUT-STALE {rel}  (hash != attestation)")
            # presentation layer: the committed macros and PDF must be the
            # attested ones
            presentation = att.get("presentation_files", {})
            for stage in manifest:
                for rel in stage.get("repo_outputs", []):
                    p = ROOT / rel
                    if rel not in presentation:
                        problems.append(f"UNATTESTED {rel}  (presentation file not in attestation)")
                    elif not p.exists():
                        problems.append(f"MISSING   {rel}  (attested presentation file absent)")
                    elif sha256(p) != presentation[rel]:
                        problems.append(f"STALE     {rel}  (presentation hash != attestation)")
            # the code, packaged data and lock files that produced the
            # attested tree must be the ones in the checkout
            problems.extend(check_sources(att, ROOT))
            if att.get("git_dirty_at_build"):
                problems.append("DIRTY     attestation was written from a checkout with uncommitted "
                                "changes to tracked files")
            outside = att.get("outside_clean_room", {})
            if outside:
                notes.append("attestation lists stages whose current outputs did not come out of a clean-room build "
                             "(hashes attest the committed files, not a rebuild): "
                             + ", ".join(sorted(outside)))

    for n in notes:
        print("NOTE " + n)
    if problems:
        print(f"CHECK FAILED: {len(problems)} problem(s)")
        for p in problems:
            print("  " + p)
        return 1
    print(f"CHECK OK: {len(outputs)} manifest outputs present and non-empty; "
          f"{len(tracked)} tracked files all accounted for"
          + ("; results/ and presentation hashes match the attestation" if verify_hashes else ""))
    return 0


def attest_existing(results_dir: Path, source_root: Path, note: str | None = None,
                    outside_clean_room: dict | None = None) -> None:
    """Attest an already completed, manifest-valid results tree.

    This recovery mode is intentionally validation-heavy: it is for a tree
    whose stages did not all run in one clean-room build (a presentation
    stage repaired in place, or stages run separately and committed). It
    never runs simulations or publishes files itself. ``outside_clean_room``
    maps each stage whose current outputs did not come out of a clean-room
    build to a short
    provenance note; --check prints those stages on every run.
    """
    if check(MANIFEST, results_dir=results_dir, verify_hashes=False):
        raise SystemExit("cannot attest an invalid or incomplete build tree")
    # tracked files other than the attestation itself must be committed, so
    # git_commit and the recorded hashes describe the same code
    dirty = [
        line for line in subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=source_root, capture_output=True, text=True, check=True,
        ).stdout.splitlines()
        if not line.endswith(f"results/{ATTESTATION}")
    ]
    if dirty:
        raise SystemExit("refusing to attest: tracked files have uncommitted changes:\n"
                         + "\n".join(dirty))
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=source_root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    files = {
        str(p.relative_to(results_dir)): sha256(p)
        for p in sorted(results_dir.rglob("*"))
        if p.is_file()
        and p.name != ATTESTATION
        and p.name not in IGNORED_RESULT_FILES
    }
    input_paths = sorted(
        {
            rel
            for stage in topo_order(MANIFEST)
            for rel in stage.get("inputs", [])
            if (source_root / rel).is_file()
        }
    )
    attestation = {
        "git_commit": commit,
        "git_dirty_at_build": bool(dirty),  # refused above, so always False
        "invoking_checkout_dirty_at_start": bool(dirty),
        "started_utc": None,
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "recovery_note": note or (
            "Attested existing results tree without a full clean-room rerun; "
            "see git history for which stages were added or repaired since "
            "the last full attested build."
        ),
        "outside_clean_room": outside_clean_room or {},
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            # name only: the absolute path of a temporary venv is noise
            "executable": Path(PY).name,
        },
        "package_versions": package_versions(
            (
                "uk-ai-study",
                "policyengine",
                "policyengine-uk",
                "policyengine-core",
                "numpy",
                "pandas",
                "matplotlib",
            )
        ),
        "stages": [
            {"stage": s["stage"], "cmd": portable_cmd(s["cmd"])} for s in topo_order(MANIFEST)
        ],
        **source_hashes(source_root),
        "inputs": {rel: sha256(source_root / rel) for rel in input_paths},
        "presentation_files": {
            rel: sha256(source_root / rel)
            for stage in topo_order(MANIFEST)
            for rel in stage.get("repo_outputs", [])
            if (source_root / rel).is_file()
        },
        "seed_policy": (
            "headline single-draw results use seed 0; incidence and policy "
            "Monte Carlo use paired seeds 0..49; other sensitivities declare "
            "their own fixed draw budgets"
        ),
        "non_generated": NON_GENERATED,
        "files": files,
    }
    (results_dir / ATTESTATION).write_text(json.dumps(attestation, indent=2))
    print(f"ATTESTED existing build tree at {results_dir} ({len(files)} files)")


def build(manifest, keep_build=False, only_stages=None):
    ordered = topo_order(manifest)
    if only_stages:
        unknown = set(only_stages) - {s["stage"] for s in ordered}
        if unknown:
            raise SystemExit(f"unknown stages: {sorted(unknown)}")
        ordered = [s for s in ordered if s["stage"] in only_stages]

    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.strip()
    if dirty:
        print("WARNING: working tree is dirty; the clean-room build uses "
              "committed HEAD, not uncommitted edits:\n" + dirty)

    tmp = Path(tempfile.mkdtemp(prefix="uk-ai-rebuild-"))
    wt = tmp / "worktree"
    print(f"build root: {wt}")
    subprocess.run(["git", "worktree", "add", "--detach", str(wt), "HEAD"],
                   cwd=ROOT, check=True)
    ok = False
    try:
        # data/ is untracked (large survey files): share it read-only by symlink
        if (ROOT / "data").exists() and not (wt / "data").exists():
            (wt / "data").symlink_to(ROOT / "data")
        build_env = os.environ.copy()
        build_env["PYTHONPATH"] = str(wt)
        probe = subprocess.run(
            [
                PY,
                "-c",
                "import pathlib, uk_ai_study; "
                "p=pathlib.Path(uk_ai_study.__file__).resolve(); "
                "w=pathlib.Path.cwd().resolve(); "
                "assert p.is_relative_to(w), (p, w); print(p)",
            ],
            cwd=wt,
            env=build_env,
            capture_output=True,
            text=True,
        )
        if probe.returncode:
            raise SystemExit(
                "clean-room import isolation failed:\n"
                + probe.stdout
                + probe.stderr
            )
        print("isolated package import:", probe.stdout.strip())
        # clean-room: build results from EMPTY
        build_results = wt / "results"
        if build_results.exists():
            shutil.rmtree(build_results)
        for sub in ["jr16", "appendix", "robustness", "incidence", "policy",
                    "caseloads", "paper_scenarios", "tax_composition",
                    "next_runs", "takeup", "wage_cut", "evidence"]:
            (build_results / sub).mkdir(parents=True, exist_ok=True)
        # non-generated inputs (e.g. the imported 20-draw index summary) must
        # be present before the emitter stage reads them
        for rel in NON_GENERATED:
            src = RESULTS / rel
            if src.exists():
                dst = build_results / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

        log_path = build_results / BUILD_LOG
        started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        for i, s in enumerate(ordered, 1):
            print(f"\n=== [{i}/{len(ordered)}] {s['stage']}: {' '.join(s['cmd'])}")
            with open(log_path, "a") as log:
                log.write(f"\n=== stage {s['stage']}: {' '.join(s['cmd'])}\n")
                log.flush()
                proc = subprocess.run(s["cmd"], cwd=wt, env=build_env,
                                      stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True)
                log.write(proc.stdout)
            sys.stdout.write(proc.stdout[-2000:])
            if proc.returncode != 0:
                raise SystemExit(f"stage {s['stage']} failed "
                                 f"(rc={proc.returncode}); full log: {log_path}")
            missing = [o for o in s["outputs"]
                       if not (build_results / o).exists()
                       or (build_results / o).stat().st_size == 0]
            if missing:
                raise SystemExit(f"stage {s['stage']} succeeded but declared "
                                 f"outputs missing/empty: {missing}")
            missing_repo = [
                o for o in s.get("repo_outputs", [])
                if not (wt / o).exists() or (wt / o).stat().st_size == 0
            ]
            if missing_repo:
                raise SystemExit(
                    f"stage {s['stage']} succeeded but repo outputs "
                    f"missing/empty: {missing_repo}"
                )

        # full-manifest validation before publish (skip when --stages subset)
        if not only_stages:
            rc = check(manifest, results_dir=build_results, verify_hashes=False)
            if rc != 0:
                raise SystemExit("built tree failed manifest validation; "
                                 "not publishing")

        # carry non-generated documentation files through the publish
        for rel in NON_GENERATED:
            src = RESULTS / rel
            if src.exists():
                dst = build_results / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

        # attestation, written into the build tree so it publishes atomically
        files = {}
        for p in sorted(build_results.rglob("*")):
            if p.is_file() and p.name != ATTESTATION:
                files[str(p.relative_to(build_results))] = sha256(p)
        input_paths = sorted(
            {
                rel
                for stage in ordered
                for rel in stage.get("inputs", [])
                if (wt / rel).is_file()
            }
        )
        attestation = {
            "git_commit": commit,
            # The detached source worktree is constructed from committed HEAD
            # and import-isolation is asserted before any stage runs. Dirt in
            # the invoking checkout cannot enter the build and is recorded
            # separately for auditability.
            "git_dirty_at_build": False,
            "invoking_checkout_dirty_at_start": bool(dirty),
            "started_utc": started,
            "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "python": {
                "version": platform.python_version(),
                "implementation": platform.python_implementation(),
                "executable": Path(PY).name,
            },
            "package_versions": package_versions(
                (
                    "uk-ai-study",
                    "policyengine-uk",
                    "policyengine-core",
                        "numpy",
                    "pandas",
                    "matplotlib",
                    )
            ),
            "stages": [{"stage": s["stage"], "cmd": portable_cmd(s["cmd"])} for s in ordered],
            **source_hashes(wt),
            "inputs": {rel: sha256(wt / rel) for rel in input_paths},
            "presentation_files": {
                rel: sha256(wt / rel)
                for stage in ordered
                for rel in stage.get("repo_outputs", [])
            },
            "seed_policy": ("headline single-draw results use seed 0; "
                            "incidence and policy Monte Carlo use paired "
                            "seeds 0..49; other sensitivities declare their "
                            "own fixed draw budgets"),
            "non_generated": NON_GENERATED,
            "files": files,
        }
        (build_results / ATTESTATION).write_text(json.dumps(attestation, indent=2))

        # atomic publish: single rsync --delete of the validated build tree
        if only_stages:
            print("\n--stages subset build: NOT publishing (partial tree). "
                  f"Outputs left in {build_results}")
        else:
            subprocess.run(
                ["rsync", "-a", "--delete", "--checksum",
                 str(build_results) + "/", str(RESULTS) + "/"],
                check=True,
            )
            for rel in {
                rel
                for stage in ordered
                for rel in stage.get("repo_outputs", [])
            }:
                src = wt / rel
                dst = ROOT / rel
                staged = dst.with_name(dst.name + ".rebuild-new")
                shutil.copy2(src, staged)
                os.replace(staged, dst)
            print(f"\nPUBLISHED {len(files)} files to {RESULTS} "
                  f"(attestation: results/{ATTESTATION})")
        ok = True
    finally:
        if keep_build or not ok:
            print(f"build tree kept at {wt}")
        else:
            subprocess.run(["git", "worktree", "remove", "--force", str(wt)],
                           cwd=ROOT, check=False)
            shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true",
                    help="print the DAG and coverage; run nothing")
    ap.add_argument("--check", action="store_true",
                    help="verify results/ against manifest and attestation")
    ap.add_argument("--no-hashes", action="store_true",
                    help="with --check: skip attestation hash comparison")
    ap.add_argument("--stages", nargs="*", default=None,
                    help="run only these stages (no publish)")
    ap.add_argument("--keep-build", action="store_true",
                    help="keep the temp worktree after a successful build")
    ap.add_argument("--attest-existing", type=Path,
                    help="validate and attest an existing completed results tree")
    ap.add_argument("--note", help="with --attest-existing: the recovery note")
    ap.add_argument("--outside-clean-room", type=Path,
                    help="with --attest-existing: JSON file mapping each stage never "
                         "run in a clean-room build to a provenance note")
    args = ap.parse_args()

    if args.attest_existing:
        outside = (json.loads(args.outside_clean_room.read_text())
                   if args.outside_clean_room else None)
        unknown = set(outside or {}) - {s["stage"] for s in MANIFEST}
        if unknown:
            raise SystemExit(f"--outside-clean-room names unknown stages: {sorted(unknown)}")
        attest_existing(args.attest_existing.resolve(), ROOT, args.note, outside)
    elif args.dry_run:
        dry_run(MANIFEST)
    elif args.check:
        sys.exit(check(MANIFEST, verify_hashes=not args.no_hashes))
    else:
        build(MANIFEST, keep_build=args.keep_build, only_stages=args.stages)


if __name__ == "__main__":
    main()
