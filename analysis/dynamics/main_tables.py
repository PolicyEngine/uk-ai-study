"""Write the dynamics tables of the paper, and the numbers its text quotes, from the scored main case.

Reads the aggregates in ``dynamics_results/run_path/main2026/`` (written by
``main_score.py``) and writes ``main.tex``, ``values.tex``,
``scenarios.tex`` and ``scenario_values.tex`` to ``paper/dynamics_tables/``. ``--only main`` leaves the scenario table out. It stops if a year, a row or a gate is missing.
``--draft`` writes a dash for what is not scored yet, and marks the table.

    python analysis/dynamics/main_tables.py [--draft] [--only main] [--results DIR] [--out DIR] [--year 2031]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "dynamics_results" / "run_path" / "main2026"
OUT = ROOT / "paper" / "dynamics_tables"
FAMILY = "exposure_pairs3K4_risk_{}"
MAIN = "flat_pen0.106"
OCCUPATION = "occ_{path}_pub0.5_pen0.106"  # survivors' pay depends on the path, so each path has its own set
YEARS = (2027, 2028, 2029, 2030, 2031)
PATHS = {"linear": "Even path", "survey": "Survey path"}
ENDS = ("k1_net", "k0.3_net", "k1_displaced", "k0.3_displaced")  # base A free, A 70%, B free, B 70%
DASH = "--"
# (label, row in the scored file, array set)
ROWS = (
    ("Main case", "main", MAIN),
    ("Public sector not displaced", "public_ratio_0", MAIN),
    ("Public sector displaced at the private rate", "public_ratio_1", MAIN),
    ("JSA take-up 0\\%", "jsa_takeup_0", MAIN),
    ("JSA take-up 56\\%", "jsa_takeup_0.56", MAIN),
    ("JSA take-up 100\\%", "jsa_takeup_1", MAIN),
    ("UC take-up: survey flags only", "uc_flags", MAIN),
    ("UC take-up 77\\%", "uc_survey_77pct", MAIN),
    ("UC take-up 100\\%", "uc_full", MAIN),
    ("UK households get 12\\% of dividends", "uk_share_0.12", MAIN),
    ("UK households get 35\\% of dividends", "uk_share_0.35", MAIN),
    ("Survivors' pay moves between occupations", "main", OCCUPATION),
    ("Pay on return 14.5\\% lower", "main", "flat_pen0.145"),
    ("Pay on return unchanged", "main", "flat_pen0"),
    ("Back in work at once: 14.5\\%", "rehired_at_once_0.145", MAIN),
    ("Back in work at once: 30.6\\%", "rehired_at_once_0.306", MAIN),
    ("Nobody leaves the labour force", "inactive_0", MAIN),
    ("41.2\\% of exits leave the labour force", "inactive_x02", MAIN),
    ("15\\% of the saving passed on in prices", "price_pass_through_15pct", MAIN),
    ("Two-thirds of job losses are people not hired", "not_hired_two_thirds", MAIN),
)

QUOTED = {  # scenario rows whose numbers the text quotes
    "NoGap": ("flat_pen0", "main"), "BigGap": ("flat_pen0.145", "main"), "Occupation": (OCCUPATION, "main"),
    "NoneInactive": (MAIN, "inactive_0"), "MoreInactive": (MAIN, "inactive_x02"),
    "PublicNone": (MAIN, "public_ratio_0"), "PublicSame": (MAIN, "public_ratio_1"),
    "Prices": (MAIN, "price_pass_through_15pct"), "UcFlags": (MAIN, "uc_flags"), "UcFull": (MAIN, "uc_full"),
}


def load(results: Path, family: str, path: str) -> dict:
    """``{year: {row: {end: result}}}`` of one scored file, or nothing if it is not there."""
    f = results / f"{FAMILY.format(family.format(path=path))}__{path}.json"
    return json.loads(f.read_text())["years"] if f.exists() else {}


def provenance(results: Path) -> dict:
    """The build and model version, which every file must share."""
    found = [json.loads(f.read_text())["provenance"] for f in sorted(results.glob("exposure_*__*.json"))]
    if not found:
        raise SystemExit(f"no scored results in {results}")
    if any(p != found[0] for p in found):
        raise SystemExit("the scored files come from different data builds or model versions")
    return found[0]


def money(x: float) -> str:
    s = f"{x:.1f}"
    return "0.0" if s == "-0.0" else s.replace("-", "$-$")


def points(x: float) -> str:
    s = f"{x:.2f}"
    return "0.00" if s == "-0.00" else s.replace("-", "$-$")


def tens(x: float) -> str:
    """People, in thousands, rounded to the nearest 10,000."""
    return f"{10 * round(x / 1e4):,}".replace(",", "{,}")


def people(x: float) -> str:
    """People, in full, rounded to the nearest 10,000."""
    return f"{10000 * round(x / 1e4):,}".replace(",", "{,}")


def ends(year: dict, row: str, where: str) -> dict | None:
    """The four ends of a row, or None if the row is not scored. A failed gate stops the build."""
    r = year.get(row)
    if r is None:
        return None
    for e in ENDS:
        if "failed" in r[e]:
            raise SystemExit(f"{where}, {row}, {e}: {r[e]['failed']}")
        if not r[e]["g2_ok"]:
            raise SystemExit(f"{where}, {row}: too much displacement is left out of the states")
    return r


def costs(r: dict) -> list[str]:
    return [money(r[e]["cost_bn_2027_prices"]) for e in ENDS]


def main_table(results: Path, draft: bool) -> str:
    out = [r"\begin{tabular}{@{}lrrrrrrrr@{}}", r"\toprule",
           r" & \multicolumn{4}{c}{Net cost (\pounds bn)} & \multicolumn{2}{c}{$\Delta$ Poverty (pp)} & \multicolumn{2}{c}{Extra people (000s)} \\",
           r"\cmidrule(lr){2-5}\cmidrule(lr){6-7}\cmidrule(l){8-9}",
           r" & \multicolumn{2}{c}{A: pay lost in year} & \multicolumn{2}{c}{B: every job displaced} & & & & \\",
           r"Year & AI free & AI 70\% & AI free & AI 70\% & BHC & AHC & Unemployed & Inactive \\"]
    for path, label in PATHS.items():
        years = load(results, MAIN, path)
        out += [r"\midrule", rf"\multicolumn{{9}}{{@{{}}l}}{{\emph{{{label}}}}} \\"]
        for y in YEARS:
            r = ends(years.get(str(y), {}), "main", f"{path} {y}")
            if r is None:
                if not draft:
                    raise SystemExit(f"{path} {y} is not scored")
                cells = [DASH] * 8
            else:
                m = r["k1_net"]
                cells = [*costs(r), points(m["pov_bhc_pp"]), points(m["pov_ahc_pp"]),
                         tens(m["stocks"]["unemployed"]), tens(m["stocks"]["inactive"])]
            out.append(f"{y}--{(y + 1) % 100} & " + " & ".join(cells) + r" \\")
    return "\n".join([*out, r"\bottomrule", r"\end{tabular}"])


def values(results: Path) -> str:
    """The numbers quoted in the text, as macros: \\dyn<Path><Which><Year>."""
    out = []
    for path, tag in (("linear", "Even"), ("survey", "Survey")):
        years = load(results, MAIN, path)
        for y, when in ((YEARS[0], "First"), (YEARS[-1], "Last")):
            r = ends(years.get(str(y), {}), "main", f"{path} {y}")
            if r is None:
                raise SystemExit(f"{path} {y} is not scored")
            m = r["k1_net"]  # its account is in the prices of the year
            cells = {name: money(r[e]["cost_bn_2027_prices"]) for name, e in zip(("AFree", "ACostly", "BFree", "BCostly"), ENDS)}
            gain, loss = -r["k1_displaced"]["cost_bn_2027_prices"], r["k0.3_displaced"]["cost_bn_2027_prices"]
            cells["BFreeGain"] = money(gain)
            if y == YEARS[-1]:  # AI's share of the saving at which base B breaks even, by linear interpolation
                if not (gain > 0 and loss > 0):
                    raise SystemExit(f"{path} {y}: base B no longer changes sign between free and costly AI")
                cells["BBreakEvenAiPct"] = f"{70 * gain / (gain + loss):.0f}"
            cells |= {f"{name}Public": money(r[e]["cost_after_public_pay_saving_bn_2027_prices"])
                      for name, e in zip(("AFree", "ACostly", "BFree", "BCostly"), ENDS)}
            cells |= {"Bhc": points(m["pov_bhc_pp"]), "Ahc": points(m["pov_ahc_pp"]), "BhcB": points(r["k1_displaced"]["pov_bhc_pp"]),
                      "SavingA": money(m["real_terms_factor"] * m["account_bn"]["net_saving"]),
                      "SavingB": money(m["real_terms_factor"] * m["account_bn"]["labour_cost_displaced_to_date"]),
                      "SeCost": points(m["real_terms_factor"] * m["diagnostics"]["bootstrap_se"]["cost_bn"]),
                      "SeBhc": f"{m['diagnostics']['bootstrap_se']['pov_bhc_pp']:.3f}",
                      "SeAhc": f"{m['diagnostics']['bootstrap_se']['pov_ahc_pp']:.3f}",
                      "SeBhcB": f"{r['k1_displaced']['diagnostics']['bootstrap_se']['pov_bhc_pp']:.3f}",
                      "Displaced": people(m["displaced_to_date"]),
                      "Unemployed": people(m["stocks"]["unemployed"]), "Inactive": people(m["stocks"]["inactive"])}
            out += [rf"\newcommand{{\dyn{tag}{name}{when}}}{{{v}}}" for name, v in cells.items()]
    return "\n".join(out)


def scenario_table(results: Path, year: int, draft: bool) -> str:
    out = [r"\begin{tabular}{@{}lrrrrrrrrrr@{}}", r"\toprule",
           " & " + " & ".join(rf"\multicolumn{{5}}{{c}}{{{label}}}" for label in PATHS.values()) + r" \\",
           r"\cmidrule(lr){2-6}\cmidrule(l){7-11}",
           " & " + " & ".join([r"\multicolumn{2}{c}{A} & \multicolumn{2}{c}{B} & "] * 2) + r" \\",
           " & " + " & ".join([r"free & 70\% & free & 70\% & BHC"] * 2) + r" \\", r"\midrule"]
    for label, row, family in ROWS:
        cells = []
        for path in PATHS:
            r = ends(load(results, family, path).get(str(year), {}), row, f"{path} {year}, {family}")
            if r is None and not draft:
                raise SystemExit(f"{path} {year}: '{label}' is not scored")
            cells += [DASH] * 5 if r is None else [*costs(r), points(r["k1_net"]["pov_bhc_pp"])]
        out.append(f"{label} & " + " & ".join(cells) + r" \\")
        if row == "main" and family == MAIN:
            out.append(r"\midrule")
    return "\n".join([*out, r"\bottomrule", r"\end{tabular}"])


def scenario_values(results: Path, year: int) -> str:
    """The scenario numbers quoted in the text: \\dynScen<Path><Row><End>, and the lowest and highest of all rows."""
    names = ("AFree", "ACostly", "BFree", "BCostly")
    out = []
    for path, tag in (("linear", "Even"), ("survey", "Survey")):
        rows = {}
        for label, row, family in ROWS:
            r = ends(load(results, family, path).get(str(year), {}), row, f"{path} {year}, {family}")
            if r is None:
                raise SystemExit(f"{path} {year}: '{label}' is not scored")
            rows[family, row] = {n: r[e]["cost_bn_2027_prices"] for n, e in zip(names, ENDS)} | {"Bhc": r["k1_net"]["pov_bhc_pp"]}
        cells = {}
        for n in (*names, "Bhc"):
            show = points if n == "Bhc" else money
            low, high = (pick(r[n] for r in rows.values()) for pick in (min, max))
            if n == "BFree":  # the text quotes the gain
                low, high, n = -high, -low, "BFreeGain"
            cells |= {f"Low{n}": show(low), f"High{n}": show(high)}
        for name, key in QUOTED.items():
            r = rows[key]
            cells |= {f"{name}{n}": money(r[n]) for n in names}
            cells |= {f"{name}BFreeGain": money(-r["BFree"]), f"{name}BCostlyGain": money(-r["BCostly"]), f"{name}Bhc": points(r["Bhc"])}
        out += [rf"\newcommand{{\dynScen{tag}{name}}}{{{v}}}" for name, v in cells.items()]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--only", choices=("main",), help="leave the scenario table out")
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--year", type=int, default=YEARS[-1], help="year of the scenario table")
    a = ap.parse_args(argv)
    if a.year != YEARS[-1] and not a.draft:
        ap.error("--year needs --draft: the paper shows the last year")
    p = provenance(a.results)
    head = (f"% Written by analysis/dynamics/main_tables.py{' (DRAFT)' if a.draft else ''}; do not edit.\n"
            f"% data build {p['data_build']}, policyengine-uk {p['policyengine_uk']}\n")
    tables = {"main": main_table(a.results, a.draft)}
    if not a.draft:
        tables["values"] = values(a.results)
    if a.only is None:
        tables["scenarios"] = scenario_table(a.results, a.year, a.draft)
        if not a.draft:
            tables["scenario_values"] = scenario_values(a.results, a.year)
    a.out.mkdir(parents=True, exist_ok=True)
    for name, text in tables.items():
        (a.out / f"{name}.tex").write_text(head + text + "\n")
        print("wrote", a.out / f"{name}.tex")


if __name__ == "__main__":
    main()
