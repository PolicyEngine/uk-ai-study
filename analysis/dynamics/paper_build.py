"""Figures, tables and number macros for the dynamics paper (paper/dynamics), from saved aggregates only.

Reads dynamics_results/run_path/{long_run,robustness,paths,youth,penalty,heatmaps}/ and
robustness/sex_region.json. Anything not yet produced is skipped: the paper prints a
visible placeholder for a missing figure and "??" for a missing number.

    python analysis/dynamics/paper_build.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "dynamics_results" / "run_path"
PAPER = ROOT / "paper" / "dynamics"
FIG = PAPER / "figures"
COST = "cost_bn_2027_prices"
YEARS = ("2027", "2028", "2029")
TEAL, GRAY, DARK = "#319795", "#A0AEC0", "#2C5282"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 200})


def load(rel: str):
    p = RES / rel
    return json.loads(p.read_text()) if p.exists() else None


M: dict[str, str] = {}


def mac(name: str, value, fmt: str = "{:.2f}") -> None:
    M[name] = "??" if value is None else (fmt.format(value) if not isinstance(value, str) else value)


def money(x: float) -> str:
    return f"$-$\\pounds{abs(x):.2f}bn" if x < 0 else f"\\pounds{x:.2f}bn"


# ---------------------------------------------------------------- headline tables
def main_table(lr, rb) -> None:
    rows = []
    for end, lab in (("k0.3", "AI costs 70\\% of wages saved ($\\kappa$ 0.3)"), ("k1", "AI costs nothing ($\\kappa$ 1)")):
        m = [lr[f"{end}_main"][y][COST] for y in YEARS]
        n = [rb[end][y]["output_neutral"]["cost_bn"] for y in YEARS]
        p = [lr[f"{end}_main"][y]["pov_bhc_pp"] for y in YEARS]
        rows.append(f"\\multicolumn{{4}}{{l}}{{\\textit{{{lab}}}}}\\\\")
        rows.append("\\quad Net cost, main saving base & " + " & ".join(money(v) for v in m) + "\\\\")
        rows.append("\\quad Net cost, output-neutral base & " + " & ".join(money(v) for v in n) + "\\\\")
        rows.append("\\quad Absolute poverty BHC, points & " + " & ".join(f"+{v:.3f}" for v in p) + "\\\\")
    st = [lr["k0.3_main"][y]["stocks"] for y in YEARS]
    rows.append("\\midrule Extra unemployed (thousands) & " + " & ".join(f"{s['unemployed'] / 1e3:.0f}" for s in st) + "\\\\")
    rows.append("Extra inactive (thousands) & " + " & ".join(f"{s['inactive'] / 1e3:.0f}" for s in st) + "\\\\")
    (PAPER / "table_main.tex").write_text(
        "\\begin{tabular}{lrrr}\\toprule & 2027--28 & 2028--29 & 2029--30\\\\\\midrule\n" + "\n".join(rows)
        + "\n\\bottomrule\\end{tabular}\n")


def youth_table(yt) -> None:
    rows = []
    for s, lab in (("s0", "No hiring channel ($s$ = 0)"), ("s0.25", "Reference ($s$ = 0.25)"), ("s0.5", "$s$ = 0.5"),
                   ("s1", "$s$ = 1")):
        a, b = yt[f"k0.3_{s}"]["2029"], yt[f"k1_{s}"]["2029"]
        rows.append(f"{lab} & {money(a[COST])} & {money(b[COST])} & +{a['pov_bhc_pp']:.3f} & "
                    f"{a.get('young_share_of_displaced', float('nan')) * 100:.0f}\\%\\\\")
    (PAPER / "table_youth.tex").write_text(
        "\\begin{tabular}{lrrrr}\\toprule & Cost, $\\kappa$ 0.3 & Cost, $\\kappa$ 1 & Poverty BHC, $\\kappa$ 0.3 & "
        "Share aged 16--24\\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")


def penalty_table(pen, lr, rb) -> None:
    if not pen or not pen.get("rows"):
        return
    rows = []
    for end, lab in (("k0.3", "$\\kappa$ 0.3"), ("k1", "$\\kappa$ 1")):
        for y in YEARS:
            r = pen["rows"].get(end, {}).get(y)
            if not r:
                continue
            m10 = lr[f"{end}_main"][y]
            rows.append(f"{lab}, {y}--{int(y) % 100 + 1:02d} & {money(m10[COST])} & {money(r['main'][COST])} & "
                        f"{money(rb[end][y]['output_neutral']['cost_bn'])} & {money(r['output_neutral'][COST])} & "
                        f"+{m10['pov_bhc_pp']:.3f} & +{r['main']['pov_bhc_pp']:.3f}\\\\")
    (PAPER / "table_penalty.tex").write_text(
        "\\begin{tabular}{lrrrrrr}\\toprule & \\multicolumn{2}{c}{Cost, main base} & \\multicolumn{2}{c}{Cost, "
        "output-neutral} & \\multicolumn{2}{c}{Poverty BHC}\\\\ & 10\\% & 20\\% & 10\\% & 20\\% & 10\\% & 20\\%\\\\"
        "\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")


def sex_region_table(sr) -> None:
    if not sr:
        return
    y = sr["2029"]
    rows = []
    for dim in ("sex", "region"):
        if any(y[c][dim] == "withheld" for c in ("private_employees", "main", "item_i_s0.25")):
            continue  # a cell under 100,000: the split is not published
        for k, v in y["main"][dim].items():
            rows.append(f"{k} & {y['private_employees'][dim][k]['share'] * 100:.0f}\\% & {v['share'] * 100:.0f}\\% & "
                        f"{y['item_i_s0.25'][dim][k]['share'] * 100:.0f}\\% & {v['count_rounded'] / 1e3:.0f}\\\\")
        rows.append("\\midrule")
    (PAPER / "table_sex_region.tex").write_text(
        "\\begin{tabular}{lrrrr}\\toprule & \\shortstack{Private\\\\employees} & \\shortstack{Displaced,\\\\main} & "
        "\\shortstack{Displaced, with\\\\youth hiring} & \\shortstack{Displaced,\\\\thousands}\\\\\\midrule\n" + "\n".join(rows[:-1]) + "\n\\bottomrule\\end{tabular}\n")


def rows_table(lr) -> None:
    names = [("main", "Main settings"), ("j_high", "$j$ 0.306 (re-employed at once)"),
             ("j_low", "$j$ 0.145 (2008-13 three-month re-employment share)"), ("inactive_0", "No exits to inactivity ($j$ 0.180)"),
             ("inactive_x02", "Raw X02 inactivity share 0.412 ($j$ 0.279)"),
             ("takeup_dwp", "DWP caseload take-up (72\\%)"), ("uk_share_0.5", "UK-household dividend share 0.5")]
    rows = []
    for k, lab in names:
        a, b = lr[f"k0.3_{k}"]["2029"], lr[f"k1_{k}"]["2029"]
        rows.append(f"{lab} & {money(a[COST])} & {money(b[COST])} & +{a['pov_bhc_pp']:.3f} & +{b['pov_bhc_pp']:.3f}\\\\")
    r = lr["k1_rho0.045"]["2029"]
    rows.append(f"Survivor share $\\rho$ 0.045 & -- & {money(r[COST])} & -- & +{r['pov_bhc_pp']:.3f}\\\\")
    (PAPER / "table_rows.tex").write_text(
        "\\begin{tabular}{lrrrr}\\toprule & \\multicolumn{2}{c}{Net cost} & \\multicolumn{2}{c}{Poverty BHC, points}\\\\"
        " & $\\kappa$ 0.3 & $\\kappa$ 1 & $\\kappa$ 0.3 & $\\kappa$ 1\\\\\\midrule\n" + "\n".join(rows)
        + "\n\\bottomrule\\end{tabular}\n")


# ---------------------------------------------------------------- figures
def fig_groups_deciles(rb) -> None:
    fig, ax = plt.subplots(1, 2, figsize=(8.5, 3.2))
    groups = [("children", "Children"), ("working_age_with_children", "Working age,\nwith children"),
              ("working_age_no_children", "Working age,\nno children"), ("pensioners", "Pensioners")]
    x = np.arange(len(groups))
    for i, (end, c, lab) in enumerate((("k0.3", TEAL, "$\\kappa$ 0.3"), ("k1", GRAY, "$\\kappa$ 1"))):
        g = rb[end]["2029"]["distribution_main"]["poverty_by_group_pp"]
        ax[0].bar(x + (i - 0.5) * 0.38, [g[k]["bhc"] for k, _ in groups], 0.38, color=c, label=lab)
        d = rb[end]["2029"]["distribution_main"]["income_change_by_decile_pct"]
        ax[1].plot(range(1, 11), d, marker="o", color=c, label=lab)
    ax[0].set_xticks(x, [g for _, g in groups], fontsize=8)
    ax[0].set_ylabel("Change in absolute poverty BHC (points)")
    ax[0].legend(frameon=False)
    ax[1].axhline(0, color="k", lw=0.5)
    ax[1].set_xticks(range(1, 11))
    ax[1].set_xlabel("Baseline income decile")
    ax[1].set_ylabel("Change in mean equivalised income (%)")
    fig.tight_layout()
    fig.savefig(FIG / "groups_deciles.png")
    plt.close(fig)


def fig_theta_kappa(hm) -> None:
    tk = hm.get("theta_kappa")
    if not tk:
        return
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    thetas = list(next(iter(tk.values())).keys())
    kappas = list(next(iter(next(iter(tk.values())).values())).keys())
    vals = [c["cost_bn"] for s in tk.values() for t in s.values() for c in t.values() if not c.get("infeasible")]
    lim = max(abs(min(vals)), abs(max(vals)))
    norm = TwoSlopeNorm(0, -lim, lim)
    for ax, (s, title) in zip(axes, (("rk0.045", "Survivor pay as in the $\\kappa$ 0.3 runs"),
                                     ("rk0.15", "Survivor pay as in the $\\kappa$ 1 runs"))):
        z = np.array([[np.nan if tk[s][t][k].get("infeasible") else tk[s][t][k]["cost_bn"] for k in kappas]
                      for t in thetas])
        im = ax.imshow(z, cmap="RdBu_r", norm=norm, origin="lower", aspect="auto")
        for i, t in enumerate(thetas):
            for j, k in enumerate(kappas):
                c = tk[s][t][k]
                ax.text(j, i, "n/a" if c.get("infeasible") else f"{c['cost_bn']:.1f}\n$\\rho$ {c['rho']:.2f}",
                        ha="center", va="center", fontsize=6.5)
        ax.set_xticks(range(len(kappas)), kappas)
        ax.set_yticks(range(len(thetas)), thetas)
        ax.set_xlabel("$\\kappa$ (net saving share; 1 = AI costs nothing)")
        ax.set_title(title, fontsize=9)
    axes[0].set_ylabel("$\\theta$ (share of re-filled jobs that is new output)")
    fig.colorbar(im, ax=axes, label="Net cost, \\pounds bn, 2027-28 prices".replace("\\pounds ", "GBP "), shrink=0.85)
    fig.savefig(FIG / "theta_kappa.png", bbox_inches="tight")
    plt.close(fig)


def fig_j_inactive(hm) -> None:
    ji = hm.get("j_inactive")
    if not ji:
        return
    js = list(ji)
    ins = list(next(iter(ji.values())))
    lab = {"0": "0", "0.125": "0.125", "default": "0.253", "0.33": "0.33", "x02": "0.412"}
    base = ji["0.244"]["default"]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, key, title in ((axes[0], "cost_bn", "Net cost, change from main (\\pounds bn)"),
                           (axes[1], "pov_bhc_pp", "Absolute poverty BHC, change from main (points)")):
        z = np.array([[ji[j][i][key] - base[key] for i in ins] for j in js])
        lim = np.abs(z).max() or 1
        ax.imshow(z, cmap="RdBu_r", norm=TwoSlopeNorm(0, -lim, lim), origin="lower", aspect="auto")
        for a, j in enumerate(js):
            for b, i in enumerate(ins):
                ax.text(b, a, f"{z[a, b]:+.2f}" if key == "cost_bn" else f"{z[a, b]:+.3f}", ha="center",
                        va="center", fontsize=7)
        ax.plot([0, 2, 4], [js.index("0.18"), js.index("0.244"), js.index("0.279")], "k--", lw=1)
        ax.set_xticks(range(len(ins)), [lab[i] for i in ins])
        ax.set_yticks(range(len(js)), js)
        ax.set_xlabel("Share of exits that leave the labour force")
        ax.set_title(title.replace("\\pounds ", "GBP "), fontsize=9)
    axes[0].set_ylabel("$j$ (re-employed at once)")
    fig.tight_layout()
    fig.savefig(FIG / "j_inactive.png")
    plt.close(fig)


def fig_shock_paths(hm, lr, paths) -> None:
    if not hm.get("shock"):
        return
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.3), sharey=False)
    for ax, s, end, title in ((axes[0], "rk0.045", "k0.3", "$\\kappa$ 0.3"), (axes[1], "rk0.15", "k1", "$\\kappa$ 1")):
        for x, mk in zip(hm["shock"][s], ("v", "o", "^")):
            ax.plot(range(3), [hm["shock"][s][x][y]["cost_bn"] for y in YEARS], marker=mk, color=TEAL,
                    alpha=0.5 + 0.25 * (x == "0.07"), label=f"Linear, {float(x) * 100:.0f}% by 2036-37")
        if paths:
            for p, ls in (("delayed", ":"), ("front_loaded", "--")):
                ax.plot(range(3), [paths["rows"][p][end][y]["main"][COST] for y in YEARS], ls=ls, color=DARK,
                        label={"delayed": "Slow-start S-curve", "front_loaded": "Fast-start S-curve"}[p])
        ax.axhline(0, color="k", lw=0.5)
        ax.set_xticks(range(3), ["2027-28", "2028-29", "2029-30"])
        ax.set_title(title, fontsize=9)
        ax.set_ylabel("Net cost, GBP bn, 2027-28 prices")
    axes[1].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "shock_paths.png")
    plt.close(fig)


def fig_lines(hm) -> None:
    specs = [("takeup", "Take-up setting $q'$"), ("household_dividend_share", "Payout x UK-household share"),
             ("hazard_scale", "Hazard scale (job finding)"), ("price_pass_through", "Price pass-through $\\pi$")]
    if not all(hm.get(k) for k, _ in specs):
        return
    fig, axes = plt.subplots(2, 4, figsize=(11, 4.6))
    for c, (k, lab) in enumerate(specs):
        for s, col in (("rk0.045", TEAL), ("rk0.15", GRAY)):
            xs = list(hm[k][s])
            axes[0, c].plot([float(x) for x in xs], [hm[k][s][x]["cost_bn"] for x in xs], "o-", color=col,
                            label={"rk0.045": "$\\kappa$ 0.3", "rk0.15": "$\\kappa$ 1"}[s])
            axes[1, c].plot([float(x) for x in xs], [hm[k][s][x]["pov_bhc_pp"] for x in xs], "o-", color=col)
        axes[1, c].set_xlabel(lab)
    axes[0, 0].set_ylabel("Net cost, GBP bn")
    axes[1, 0].set_ylabel("Poverty BHC, points")
    axes[0, 0].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "appendix_lines.png")
    plt.close(fig)


def macros(lr, rb, paths, hm, pen, yt) -> None:
    for end, tag in (("k0.3", "Lo"), ("k1", "Hi")):
        mac(f"dynCostMain{tag}", lr[f"{end}_main"]["2029"][COST])
        mac(f"dynCostNeutral{tag}", rb[end]["2029"]["output_neutral"]["cost_bn"])
        mac(f"dynPovMain{tag}", lr[f"{end}_main"]["2029"]["pov_bhc_pp"], "{:.2f}")
        mac(f"dynCtHaircut{tag}", rb[end]["2029"]["ct_haircut"]["cost_bn"])
        mac(f"dynCostYouth{tag}", yt[f"{end}_s0.25"]["2029"][COST])
    mac("dynCostNeutralLowRhoHi", rb["k1"]["2029"].get("output_neutral_low_rho", {}).get("cost_bn"))
    mac("dynUnemployed", lr["k0.3_main"]["2029"]["stocks"]["unemployed"] / 1e3, "{:.0f}")
    mac("dynInactive", lr["k0.3_main"]["2029"]["stocks"]["inactive"] / 1e3, "{:.0f}")
    if paths:
        for p, tag in (("delayed", "Slow"), ("front_loaded", "Fast")):
            mac(f"dynCost{tag}Lo", paths["rows"][p]["k0.3"]["2029"]["main"][COST])
            mac(f"dynPov{tag}Lo", paths["rows"][p]["k0.3"]["2029"]["main"]["pov_bhc_pp"])
    if pen and pen.get("rows", {}).get("k0.3", {}).get("2029"):
        mac("dynCostPenLo", pen["rows"]["k0.3"]["2029"]["main"][COST])
        mac("dynPovPenLo", pen["rows"]["k0.3"]["2029"]["main"]["pov_bhc_pp"])
    if pen and pen.get("rows", {}).get("k1", {}).get("2029"):
        mac("dynCostPenHi", pen["rows"]["k1"]["2029"]["main"][COST])
        mac("dynCostPenNeutralHi", pen["rows"]["k1"]["2029"]["output_neutral"][COST])
    for end, tag in (("k0.3", "Lo"), ("k1", "Hi")):
        d = lr[f"{end}_main"]["2029"].get("diagnostics")
        if d:
            f = lr[f"{end}_main"]["2029"].get("real_terms_factor", 1.0)
            mac(f"dynSeCost{tag}", d["bootstrap_se"]["cost_bn"] * f)
            mac(f"dynSePov{tag}", d["bootstrap_se"]["pov_bhc_pp"], "{:.3f}")
            mac(f"dynPovNoTop{tag}", d["largest_households"]["bhc"][0]["rate_without_pp"], "{:.3f}")
            for k, n in (("displacement", "JobLoss"), ("survivor_uplift", "Survivor"), ("dividends", "Dividends"),
                         ("corporation_tax", "CorpTax")):
                mac(f"dynSplit{n}{tag}", d["cost_components_bn"][k] * f)
        mac(f"dynPovAhc{tag}", lr[f"{end}_main"]["2029"]["pov_ahc_pp"], "{:.2f}")
    if paths:
        for p, t in (("delayed", "Slow"), ("front_loaded", "Fast")):
            mac(f"dynCost{t}Hi", paths["rows"][p]["k1"]["2029"]["main"][COST])
            mac(f"dynCost{t}NeutralHi", paths["rows"][p]["k1"]["2029"]["output_neutral_low_rho"][COST])
            mac(f"dynCum{t}", paths["paths"][p]["cumulative"][2] * 100, "{:.2f}")
    if hm.get("shock"):
        for x, t in (("0.05", "Five"), ("0.1", "Ten")):
            mac(f"dynShock{t}Lo", hm["shock"]["rk0.045"][x]["2029"]["cost_bn"])
            mac(f"dynShock{t}Hi", hm["shock"]["rk0.15"][x]["2029"]["cost_bn"])
            mac(f"dynShock{t}Pov", hm["shock"]["rk0.045"][x]["2029"]["pov_bhc_pp"], "{:.2f}")
    for k, lo, hi, t in (("hazard_scale", "0.75", "1.25", "Hazard"), ("price_pass_through", "0", "0.75", "Pi"),
                         ("takeup", "0", "1", "Takeup"), ("household_dividend_share", "0.036", "0.41", "DivShare")):
        if hm.get(k):
            for s_, e in (("rk0.045", "Lo"), ("rk0.15", "Hi")):
                mac(f"dyn{t}Low{e}", hm[k][s_][lo]["cost_bn"])
                mac(f"dyn{t}High{e}", hm[k][s_][hi]["cost_bn"])
                mac(f"dyn{t}LowPov{e}", hm[k][s_][lo]["pov_bhc_pp"], "{:.3f}")
                mac(f"dyn{t}HighPov{e}", hm[k][s_][hi]["pov_bhc_pp"], "{:.3f}")
    if hm.get("j_inactive"):
        cells = [c for r in hm["j_inactive"].values() for c in r.values()]
        mac("dynJiCostMin", min(c["cost_bn"] for c in cells))
        mac("dynJiCostMax", max(c["cost_bn"] for c in cells))
        mac("dynJiPovMin", min(c["pov_bhc_pp"] for c in cells), "{:.3f}")
        mac("dynJiPovMax", max(c["pov_bhc_pp"] for c in cells), "{:.3f}")
    if pen:
        for y in YEARS:
            for end, e in (("k0.3", "Lo"), ("k1", "Hi")):
                r = pen["rows"].get(end, {}).get(y)
                if r:
                    yy = {"2027": "A", "2028": "B", "2029": "C"}[y]
                    mac(f"dynPenCost{e}{yy}", r["main"][COST])
                    mac(f"dynPenPov{e}{yy}", r["main"]["pov_bhc_pp"], "{:.3f}")
    rows_table(lr)
    (PAPER / "values_generated.tex").write_text(
        "% generated by analysis/dynamics/paper_build.py; do not edit\n"
        + "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(M.items()))
        + "\\providecommand{\\dynCostPenLo}{??}\\providecommand{\\dynPovPenLo}{??}"
          "\\providecommand{\\dynCostPenHi}{??}\\providecommand{\\dynCostPenNeutralHi}{??}"
          "\\providecommand{\\dynCostSlowLo}{??}\\providecommand{\\dynCostFastLo}{??}"
          "\\providecommand{\\dynPovSlowLo}{??}\\providecommand{\\dynPovFastLo}{??}\n")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    lr, rb, yt = load("long_run/results.json"), load("robustness/results.json"), load("youth/results.json")
    paths, hm, pen = load("paths/results.json"), load("heatmaps/results.json") or {}, load("penalty/results.json")
    sr = load("robustness/sex_region.json")
    main_table(lr, rb)
    youth_table(yt)
    penalty_table(pen, lr, rb)
    sex_region_table(sr)
    fig_groups_deciles(rb)
    fig_theta_kappa(hm)
    fig_j_inactive(hm)
    fig_shock_paths(hm, lr, paths)
    fig_lines(hm)
    macros(lr, rb, paths, hm, pen, yt)
    print("built", sorted(p.name for p in PAPER.glob("*.tex")), sorted(p.name for p in FIG.glob("*.png")))


if __name__ == "__main__":
    main()
