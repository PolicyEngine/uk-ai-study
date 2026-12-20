#!/usr/bin/env python3
"""Baseline validation: Microcosm UK aggregates against official benchmarks.

Runs ONE baseline simulation (no shock, no reform) for the study's tax year
(``uk_ai_study.data.PERIOD``) and writes weighted model aggregates to
``results/appendix/baseline_validation.json``:

* population (persons) and employees (people with employment income > 0,
  the study's definition of an employee), with the count that has a
  recorded SOC 2020 major group;
* total employment income, income tax and National Insurance (employee,
  employer and self-employed), in pounds billion;
* benefit spending: ``household_benefits`` (which includes in-kind public
  services) and a cash-welfare total that drops the items in NOT_WELFARE,
  with each component and the main programmes separately;
* absolute and relative poverty before housing costs (person-weighted
  shares of people in poor households; HBAI's unit is the individual) and
  the Gini coefficient of equivalised HBAI household net income across
  persons (``uk_ai_study.runner.gini``, as in every other script).

The official benchmarks, with their citations, are in
``uk_ai_study/data/baseline_benchmarks.csv``; analysis/emit_tex_values.py
joins the two into the appendix table (``\\genBaselineValidationRows``).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("PYTHONWARNINGS", "ignore")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from uk_ai_study.checkpoint import certified_data_build_id, code_fingerprint  # noqa: E402
from uk_ai_study.data import PERIOD, bundle_provenance, microsimulation, soc_major_group  # noqa: E402

OUT = Path("results/appendix/baseline_validation.json")

#: benefit components reported separately (variable -> JSON key)
BENEFIT_COMPONENTS = {
    "universal_credit": "universal_credit_bn",
    "state_pension": "state_pension_bn",
    "child_benefit": "child_benefit_bn",
    "housing_benefit": "housing_benefit_bn",
    "pension_credit": "pension_credit_bn",
}

#: benefits in ``household_benefits`` that are not cash welfare in the OBR's
#: sense: in-kind public services, childcare support, student support,
#: employer-paid statutory pay, council tax reduction (netted off council tax
#: receipts in the public finances), and model-only reform hooks.
NOT_WELFARE = (
    "nhs_spending", "dfe_education_spending", "dft_subsidy_spending",
    "tax_free_childcare", "extended_childcare_entitlement",
    "universal_childcare_entitlement", "targeted_childcare_entitlement",
    "wales_childcare_offer", "care_to_learn", "childcare_grant",
    "parents_learning_allowance", "adult_dependants_grant", "travel_grant",
    "disabled_students_allowance", "bursary_fund_16_to_19",
    "healthy_start_vouchers_in_income",
    "statutory_sick_pay", "statutory_maternity_pay", "statutory_paternity_pay",
    "council_tax_benefit", "basic_income", "epg_subsidy",
)

#: every key the JSON must carry (checked by tests/test_baseline_validation.py)
REQUIRED_KEYS = (
    "period", "population_m", "employees_m", "employees_with_soc_m",
    "employment_income_bn", "income_tax_bn", "ni_employee_bn", "ni_employer_bn",
    "ni_self_employed_bn", "ni_total_bn", "household_benefits_bn", "cash_benefits_bn",
    *BENEFIT_COMPONENTS.values(),
    "absolute_poverty_bhc_rate", "relative_poverty_bhc_rate", "gini_bhc",
)


def summarise(sim) -> dict:  # pragma: no cover - needs Microcosm
    from uk_ai_study.runner import gini

    def p(v):
        return np.asarray(sim.calculate(v, period=PERIOD, map_to="person").values, float)

    def h(v):
        return np.asarray(sim.calculate(v, period=PERIOD, map_to="household").values, float)

    pw, hw = p("person_weight"), h("household_weight")
    empinc = p("employment_income")
    employed = empinc > 0
    has_soc = np.isfinite(soc_major_group(sim, PERIOD))

    def bn_p(v):
        return float((p(v) * pw).sum() / 1e9)

    ni = {k: bn_p(k) for k in ("ni_employee", "ni_employer", "ni_self_employed")}
    out = {
        "period": PERIOD,
        "population_m": float(pw.sum() / 1e6),
        "employees_m": float(pw[employed].sum() / 1e6),
        "employees_with_soc_m": float(pw[employed & has_soc].sum() / 1e6),
        "employment_income_bn": float((empinc * pw).sum() / 1e9),
        "income_tax_bn": bn_p("income_tax"),
        **{f"{k}_bn": v for k, v in ni.items()},
        "ni_total_bn": sum(ni.values()),
        "household_benefits_bn": float((h("household_benefits") * hw).sum() / 1e9),
        "absolute_poverty_bhc_rate": float(np.average(p("in_poverty_bhc"), weights=pw)),
        "relative_poverty_bhc_rate": float(np.average(p("in_relative_poverty_bhc"), weights=pw)),
        "gini_bhc": gini(h("equiv_hbai_household_net_income"), hw * h("household_count_people")),
    }
    from policyengine_uk.programs import budget_variables

    comps = {v: float((h(v) * hw).sum() / 1e9) for v in budget_variables("benefit")}
    out["benefit_components_bn"] = comps
    out["cash_benefits_bn"] = sum(x for v, x in comps.items() if v not in NOT_WELFARE)
    for var, key in BENEFIT_COMPONENTS.items():
        out[key] = comps[var]
    return out


def main() -> None:  # pragma: no cover - needs Microcosm
    sim = microsimulation()
    out = summarise(sim)
    out["definitions"] = {
        "employees": "people with employment income > 0 in the tax year",
        "household_benefits": "household_benefits: every policyengine-uk budget benefit, "
                              "including in-kind public services",
        "cash_benefits": "household_benefits less NOT_WELFARE (in-kind services, childcare, "
                         "student support, statutory pay, council tax reduction)",
        "poverty": "share of persons in households below the HBAI BHC line; "
                   "absolute = FYE 2025 reference median held constant in real terms; "
                   "relative = 60% of the person-weighted contemporary median",
        "gini": "equivalised HBAI household net income BHC, persons, bottom-coded at zero",
    }
    out["_metadata"] = {
        "certified_data_build_id": certified_data_build_id(),
        "code_fingerprint": code_fingerprint(Path(__file__)),
        "bundle": bundle_provenance(sim),
    }
    missing = [k for k in REQUIRED_KEYS if k not in out]
    if missing:
        raise RuntimeError(f"missing keys: {missing}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k not in ("_metadata", "definitions", "benefit_components_bn")}, indent=2))


if __name__ == "__main__":
    main()
