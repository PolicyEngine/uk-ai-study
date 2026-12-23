"""Build the committed UNEM01 / X02 extracts and print the item C spell fits.

Two modes.

1. Extract (needs the ONS workbooks exported sheet by sheet to CSV, because
   the project environment has no ``.xls`` reader and item C adds no
   dependency)::

       python -I analysis/dynamics/calibrate_spells.py extract \
           --unem01-people PATH/unem01sanov2026__People.csv \
           --x02-hazard "PATH/x02nov2026__Labour_market_flows_hazard_rate.csv" \
           --x02-levels "PATH/x02nov2026__Labour_market_flows_SA.csv" \
           --retrieved 2026-12-08 --unem01-sha256 ... --x02-sha256 ...

   It writes ``uk_ai_study/dynamics/data/unem01_duration_stocks.csv`` and
   ``uk_ai_study/dynamics/data/x02_unemployment_flows.csv`` with a provenance
   header (URL, release, retrieval date, sha256 of the downloaded workbook).

2. Report (default; reads only the committed CSVs)::

       python analysis/dynamics/calibrate_spells.py [--lfs-panels PATH ...]

   Prints the fitted hazards by age band, the destination split and the
   sanity checks recorded in docs/dynamics/spells.md.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

DATA = REPO / "uk_ai_study" / "dynamics" / "data"
UNEM01_URL = (
    "https://www.ons.gov.uk/employmentandlabourmarket/peoplenotinwork/unemployment/datasets/"
    "unemploymentbyageanddurationseasonallyadjustedunem01sa"
)
X02_URL = (
    "https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/datasets/"
    "labourforcesurveyflowsestimatesx02"
)

#: UNEM01 People sheet: (band, label of the band header) -> series codes for
#: up to 6 months, over 6 and up to 12, all over 12, all over 24 months. Column
#: positions are checked against the header labels, not trusted blindly.
UNEM01_BANDS = {
    "16+": ("All aged 16 & over", ("YBWF", "YBWG", "YBWH", "YBWL")),
    "16-17": ("16-17", ("YBXD", "YBXG", "YBXJ", "YBXP")),
    "18-24": ("18-24", ("YBXS", "YBXV", "YBXY", "YBYE")),
    "25-49": ("25-49", ("YBYH", "YBYK", "YBYN", "YBYT")),
    "50+": ("50 and over", ("YBYW", "YBYZ", "YBZC", "YBZI")),
}
DURATION_LABELS = ("Up to 6 months", "Over 6 and up to 12", "All over 12 months", "All over 24 months")


def _num(x: str):
    try:
        return float(x)
    except ValueError:
        return None


def _period(label: str) -> str:
    """'Jan-Mar 2019' from a row label, dropping trailing footnote marks ('Jan-Mar 20192')."""
    return label.strip()[:12]


def _is_period(label: str) -> bool:
    label = _period(label)
    return len(label) == 12 and label[3] == "-" and label[-4:].isdigit()


def extract_unem01(path: Path) -> list[dict]:
    rows = list(csv.reader(open(path, newline="")))
    head_band, head_dur = rows[4], rows[5]
    code_row = next(r for r in rows if r and r[0].startswith("Dataset identifier"))
    out = []
    starts = {}
    for band, (label, codes) in UNEM01_BANDS.items():
        start = next(i for i, h in enumerate(head_band) if h.strip().startswith(label))
        starts[band] = start
        # within a band: All, rate, <6, 6-12, >12, %>12, >24
        cols = (start + 2, start + 3, start + 4, start + 6)
        for col, want, code in zip(cols, DURATION_LABELS, codes):
            if not " ".join(head_dur[col].split()).startswith(want):
                raise ValueError(f"{band}: column {col} is {head_dur[col]!r}, expected {want!r}")
            # the code row is misaligned for some bands in the ONS sheet, so
            # codes are recorded from our mapping and checked where present
            if code not in code_row:
                raise ValueError(f"series {code} not in the sheet")
        for r in rows:
            if r and _is_period(r[0]):
                vals = [_num(r[c]) for c in cols]
                out.append({"period": _period(r[0]), "band": band, "lt6": vals[0], "m6_12": vals[1],
                            "gt12": vals[2], "gt24": vals[3]})
    return out


def extract_x02(hazard_path: Path, levels_path: Path) -> list[dict]:
    haz = list(csv.reader(open(hazard_path, newline="")))
    lev = list(csv.reader(open(levels_path, newline="")))
    hh = next(r for r in haz if "Unemployment to employment" in r)
    lh = next(r for r in lev if "Unemployment to Employment" in r)
    hcol = {k: hh.index(k) for k in ("Still in unemployment", "Unemployment to employment",
                                     "Unemployment to economic inactivity",
                                     "Economic inactivity to employment",
                                     "Economic inactivity to unemployment")}
    lcol = {k: lh.index(k) for k in ("Still in Unemployment", "Unemployment to Employment",
                                     "Unemployment to Economic Inactivity")}
    levels = {_period(r[0]): r for r in lev if r and _is_period(r[0])}
    out = []
    for r in haz:
        if not (r and _is_period(r[0])):
            continue
        p = _period(r[0])
        lr = levels[p]
        out.append({
            "quarter": p,
            "h_u_still": _num(r[hcol["Still in unemployment"]]),
            "h_u_to_e": _num(r[hcol["Unemployment to employment"]]),
            "h_u_to_i": _num(r[hcol["Unemployment to economic inactivity"]]),
            "h_i_to_e": _num(r[hcol["Economic inactivity to employment"]]),
            "h_i_to_u": _num(r[hcol["Economic inactivity to unemployment"]]),
            "u_still": _num(lr[lcol["Still in Unemployment"]]),
            "u_to_e": _num(lr[lcol["Unemployment to Employment"]]),
            "u_to_i": _num(lr[lcol["Unemployment to Economic Inactivity"]]),
        })
    return out


def _write(path: Path, header: list[str], rows: list[dict]) -> None:
    with open(path, "w", newline="") as fh:
        for line in header:
            fh.write(f"# {line}\n")
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else (f"{v:.4f}" if isinstance(v, float) else v)) for k, v in r.items()})


def cmd_extract(a) -> None:
    unem = extract_unem01(Path(a.unem01_people))
    # keep 2019 onwards (post-reweighting, note 2 of the sheet)
    unem = [r for r in unem if int(r["period"][-4:]) >= 2019]
    _write(DATA / "unem01_duration_stocks.csv", [
        "ONS UNEM01 SA, Unemployment by age and duration (seasonally adjusted), People, UK; values are persons (the sheet header says thousands)",
        f"Source: {UNEM01_URL} (file unem01sanov2026.xls, published 2026-11-17)",
        f"Retrieved {a.retrieved}; sha256 of the workbook {a.unem01_sha256}",
        "Columns: up to 6 months, over 6 up to 12, all over 12, all over 24 (levels); empty = suppressed (*)",
        "Series: 16+ YBWF/YBWG/YBWH/YBWL; 16-17 YBXD/YBXG/YBXJ/YBXP; 18-24 YBXS/YBXV/YBXY/YBYE;",
        "        25-49 YBYH/YBYK/YBYN/YBYT; 50+ YBYW/YBYZ/YBZC/YBZI. Rolling 3-month periods, 2019 onwards.",
        "Extracted by analysis/dynamics/calibrate_spells.py extract",
    ], unem)
    x02 = extract_x02(Path(a.x02_hazard), Path(a.x02_levels))
    _write(DATA / "x02_unemployment_flows.csv", [
        "ONS X02 Labour Force Survey flows estimates, seasonally adjusted, people aged 16-64, UK",
        f"Source: {X02_URL} (file x02nov2026.xls, published 2026-11-17)",
        f"Retrieved {a.retrieved}; sha256 of the workbook {a.x02_sha256}",
        "h_* = longitudinal hazard rates (%), gross flow in quarter 2 as % of the quarter-1 stock",
        "  (sheet 'Labour market flows hazard rate'); u_* = levels (sheet 'Labour market flows SA')",
        "ONS caveat (Nov 2026 release): flows this period are based on a smaller dataset.",
        "Extracted by analysis/dynamics/calibrate_spells.py extract",
    ], x02)
    print(f"wrote {len(unem)} UNEM01 rows and {len(x02)} X02 rows")


def cmd_report(a) -> None:
    from uk_ai_study.dynamics import spells as sp

    for window in ("2025", "latest"):
        print(f"UNEM01 window {window}: stock shares <6/6-12/12-24/24+ and fitted monthly hazards")
        for band in sp.AGE_BANDS:
            shares = sp.stock_shares(band, window)
            h = sp.hazards(band, window)
            print(f"  {band:6s} shares {' / '.join(f'{100 * s:.1f}' for s in shares)}  "
                  f"hazards {' / '.join(f'{x:.3f}' for x in h)}  mean months out in year 1 "
                  f"{sp.months_unemployed(band, 0, 12, inactive_share=0.0, window=window):.2f}")
        split = sp.x02_split(window)
        print(f"  X02: U->E {split['h_u_to_e']:.1f}%, U->I {split['h_u_to_i']:.1f}%, still U "
              f"{split['h_u_still']:.1f}% a quarter; raw inactivity share of exits {split['inactive_share']:.3f}; "
              f"I->E {split['h_i_to_e']:.1f}%, I->U {split['h_i_to_u']:.1f}%")
        print(f"  UNEM01-implied quarterly exit {sp.stock_quarterly_exit('all', window):.3f} "
              f"(X02 {1 - split['h_u_still'] / 100:.3f}); derived inactive share "
              f"{sp.derived_inactive_share(window):.4f}")
    # consistency of the residual 16-24 band with the direct 16-17 + 18-24 sum
    lv = sp._unem01_window("2025")
    direct = lv["16-17"][:3] + lv["18-24"][:3]
    resid = sp._levels("16-24")[:3]
    print(f"16-24 residual vs direct sum (<6, 6-12, >12): {np.round(resid / direct - 1, 4)}")
    split = sp.x02_split()
    print("State probabilities, 'all' band, returns on")
    for s in (0.0, sp.derived_inactive_share(), split["inactive_share"]):
        row = [sp.state_probabilities("all", m, inactive_share=s) for m in (6, 12, 24, 60, 120)]
        print(f"  inactive share {s:.3f}: at 6/12/24/60/120 months re-employed "
              f"{' / '.join(f'{r['reemployed']:.3f}' for r in row)}; inactive "
              f"{' / '.join(f'{r['inactive']:.3f}' for r in row)}; out "
              f"{' / '.join(f'{r['out']:.3f}' for r in row)}")
    print("Year-1 lost pay share (10% penalty) at inactive share 0 / derived / raw X02")
    for band in sp.AGE_BANDS:
        vals = [sp.lost_pay_share(band, inactive_share=s)
                for s in (0.0, sp.derived_inactive_share(), split["inactive_share"])]
        print(f"  {band:6s} {' / '.join(f'{v:.3f}' for v in vals)}")
    if a.lfs_panels:
        from uk_ai_study.dynamics import lfs_panels
        print(lfs_panels.summarise(lfs_panels.load_panels(a.lfs_panels)).to_string())


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd")
    e = sub.add_parser("extract")
    for k in ("--unem01-people", "--x02-hazard", "--x02-levels", "--retrieved", "--unem01-sha256", "--x02-sha256"):
        e.add_argument(k, required=True)
    p.add_argument("--lfs-panels", nargs="*", default=None,
                   help="tab-separated LFS five-quarter panel files (licensed; optional)")
    a = p.parse_args(argv)
    cmd_extract(a) if a.cmd == "extract" else cmd_report(a)


if __name__ == "__main__":
    main()
