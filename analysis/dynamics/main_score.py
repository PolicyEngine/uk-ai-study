"""Score the 2026 main case: every row of ``run_path.MAIN_ROWS`` for each finished year.

Reads saved arrays only. Every row is shown at both ends of the AI cost (kappa 1
and 0.3) and on both saving bases. Writes aggregates only (the microdata are
licensed) to ``dynamics_results/run_path/main2026/``. ``run_path.py --preset
main2026`` calls it after each year; ``--summarise`` calls it alone.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]

import run_path as rp  # noqa: E402
import year_diagnostics as yd  # noqa: E402

OUT = rp.SUMMARY_ROOT / "main2026"
BASES = {"net": "pay lost in the year", "displaced": "every job displaced to date"}


def score_year(d: Path, kappas, boot: int = 500, path: str = "linear", cache: dict | None = None) -> dict:
    """{row: {end: result}} of one finished year on one path."""
    cache = {} if cache is None else cache
    res: dict = {}
    for row, changes in rp.MAIN_ROWS.items():
        for k in kappas:
            for base in rp.mc.SAVING_BASES:
                kw = {"main": {"path": path, **changes, "kappa": k, "saving_base": base}, "cache": cache}
                try:
                    r = rp.summarise_year(d, **kw)
                except RuntimeError as exc:  # a failed gate (G6, U1) is reported in its own row
                    if row == "main":
                        raise
                    res.setdefault(row, {})[f"k{k:g}_{base}"] = {"failed": str(exc)}
                    continue
                r["g2_ok"] = r["coverage"]["gap_share"] < 0.01
                if row == "main":
                    r["diagnostics"] = yd.public(yd.year_diagnostics(d, boot=boot, **kw))
                res.setdefault(row, {})[f"k{k:g}_{base}"] = r
        print(d.name, path, row, {e: r.get("failed") or round(r["cost_bn"], 2) for e, r in res[row].items()}, flush=True)
    return res


def table(years: dict) -> str:
    out = ["| Year | AI costs | Firms save | Net cost, £bn (s.e.) | After public pay saved | BHC, pt (s.e.) | AHC, pt (s.e.) "
           "| Unemployed, 000s | Inactive, 000s |", "|---|---|---|---|---|---|---|---|---|"]
    for y, rows in sorted(years.items()):
        for end, r in rows["main"].items():
            k, base = end[1:].split("_")
            se, f = r["diagnostics"]["bootstrap_se"], r["real_terms_factor"]
            out.append("| " + " | ".join([
                f"{y}-{(int(y) + 1) % 100}", "nothing" if float(k) == 1 else f"{100 * (1 - float(k)):.0f}% of the saving",
                BASES[base], f"{r['cost_bn_2027_prices']:.2f} ({se['cost_bn'] * f:.2f})",
                f"{r['cost_after_public_pay_saving_bn_2027_prices']:.2f}",
                f"{r['pov_bhc_pp']:+.2f} ({se['pov_bhc_pp']:.2f})", f"{r['pov_ahc_pp']:+.2f} ({se['pov_ahc_pp']:.2f})",
                *(f"{r['stocks'][s] / 1e3:.0f}" for s in ("unemployed", "inactive"))]) + " |")
    return "\n".join(out) + "\n"


def score(root: Path, args, out: Path | None = None, boot: int = 500) -> dict:
    """Score the finished years not scored yet, one file for each path.
    ``--summarise`` scores them all again."""
    out = OUT if out is None else out
    res = {}
    for name in rp.main_paths(args):
        stem = f"{rp.main_family(args)}__{name}"
        target = out / f"{stem}.json"
        old = json.loads(target.read_text()) if target.exists() and not args.summarise else {}
        settings = json.loads(json.dumps({"defaults": rp.MAIN_SCORE, "rows": rp.MAIN_ROWS,
                                          "cumulative": rp.dp.PATHS[name]().cumulative}))
        fresh = old.get("provenance") == rp.provenance() and old.get("settings") == settings
        res[name] = (old.get("years", {}) if fresh else {}, target, settings)
    kappas = rp.ec.MAIN_KAPPAS if args.survivor_pay != "rho" else (1.0 if args.kappa is None else args.kappa,)
    run_path = rp.dp.PATHS[args.path]()
    for t, y in enumerate(run_path.years):
        todo = [n for n, (years, *_) in res.items() if str(y) not in years]
        if y not in args.years or not todo or not rp.main_finished(root / str(y), args, run_path, t):
            continue
        cache: dict = {}
        for name in todo:
            years, target, settings = res[name]
            years[str(y)] = score_year(root / str(y), kappas, boot, name, cache)
            out.mkdir(parents=True, exist_ok=True)
            rp.save_text(target, json.dumps({"provenance": rp.provenance(), "settings": settings, "family": root.name,
                                             "path": name, "years": years}, indent=2, default=float) + "\n")
            rp.save_text(target.with_suffix(".md"), f"# {target.stem}\n\nWritten by `analysis/dynamics/main_score.py`. "
                         "2027-28 prices; a minus sign is a gain to the government. Poverty levels are not validated "
                         "(docs/dynamics/LONG_RUN.md).\n\n" + table(years))
    return {name: years for name, (years, *_) in res.items()}
