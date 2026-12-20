"""Open question (o): can the immediate re-employment share j be re-estimated from ONS RED02?

Reads the RED02 workbook (path as argument; treated as untrusted data, parsed
with the standard library only), records its provenance and sheet
definitions, and searches every cell for a re-employment series. The November
2026 edition (red02nov2026.xlsx, released 17 November 2026) has none: its seven
sheets are redundancy levels and rates per 1,000 employees by age, industry and
region. Only the dataset's URL slug still says "re-employment rates". So this
edition gives no new j (``j: null``). The series is in older editions, up to
May 2018: see ``uk_ai_study/dynamics/data/red02_reemployment_rates.csv``.

For when a current rate is found, the JSON gives R0, the model's own mean
P(re-employed) over lags 0-3 months at j = 0, for each inactive share, so that
j = (rate - R0) / (1 - R0) (``spells.immediate_share_from_reemployment_rate``)
is a one-line conversion. It also reports j for both windows of the older all-ages series.
Imports ``uk_ai_study.dynamics.spells`` read-only; no simulations, seconds.

    python analysis/dynamics/red02_immediate_share.py /path/to/red02nov2026.xlsx
    # writes dynamics_results/run_path/red02_immediate_share.json
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from uk_ai_study.dynamics import spells  # noqa: E402

OUT = ROOT / "dynamics_results" / "run_path" / "red02_immediate_share.json"
URL = ("https://www.ons.gov.uk/file?uri=/employmentandlabourmarket/peoplenotinwork/redundancies/datasets/"
       "redundanciesbyindustryagesexandreemploymentratesred02/current/red02nov2026.xlsx")
PAGE = ("https://www.ons.gov.uk/employmentandlabourmarket/peoplenotinwork/redundancies/datasets/"
        "redundanciesbyindustryagesexandreemploymentratesred02")
_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
       "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
_MAX_MEMBER = 50_000_000
_REEMP = re.compile(r"re-?\s?employ|reemploy|in employment at|employed at interview", re.I)


def read_xlsx(path: Path) -> dict[str, dict[int, dict[str, object]]]:
    """{sheet: {row: {column letter: value}}}, standard library only."""
    with zipfile.ZipFile(path) as z:
        if any(i.file_size > _MAX_MEMBER for i in z.infolist()):
            raise ValueError("xlsx member too large")
        x = lambda name: ET.fromstring(z.read(name))  # noqa: E731
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in x("xl/sharedStrings.xml").findall("m:si", _NS):
                strings.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
        rels = {r.get("Id"): r.get("Target") for r in x("xl/_rels/workbook.xml.rels")}
        out = {}
        for sh in x("xl/workbook.xml").find("m:sheets", _NS):
            target = rels[sh.get(f"{{{_NS['r']}}}id")].lstrip("/")
            target = target if target.startswith("xl/") else "xl/" + target
            rows: dict[int, dict[str, object]] = {}
            for c in x(target).iter(f"{{{_NS['m']}}}c"):
                col, row = re.match(r"([A-Z]+)(\d+)", c.get("r")).groups()
                v, t = c.find("m:v", _NS), c.get("t")
                if t == "inlineStr":
                    val = "".join(e.text or "" for e in c.iter(f"{{{_NS['m']}}}t"))
                elif v is None:
                    continue
                elif t == "s":
                    val = strings[int(v.text)]
                elif t in ("str", "b", "e"):
                    val = v.text
                else:
                    try:
                        val = float(v.text)
                    except ValueError:
                        val = v.text
                rows.setdefault(int(row), {})[col] = val
            out[sh.get("name")] = rows
    return out


def _excel_date(v) -> str | None:
    return (date(1899, 12, 30) + timedelta(days=int(v))).isoformat() if isinstance(v, float) else None


def describe(wb: dict) -> dict:
    sheets = {}
    for name, rows in wb.items():
        cells = [(r, c, v) for r in sorted(rows) for c, v in rows[r].items()]
        periods = [v for _, c, v in cells if c == "A" and isinstance(v, str)
                   and re.fullmatch(r"[A-Z][a-z]{2}-[A-Z][a-z]{2} \d{4}", v)]
        sheets[name] = {
            "title": rows.get(1, {}).get("A"),
            "units": next((v for r, _, v in cells if r in (4, 5) and isinstance(v, str) and "United Kingdom (" in v), None),
            "first_period": periods[0] if periods else None, "last_period": periods[-1] if periods else None,
            "n_periods": len(periods),
            "footnotes": [v for r, c, v in cells if c == "A" and isinstance(v, str) and r > 8 and not v in periods],
            "reemployment_cells": [f"{c}{r}: {v}" for r, c, v in cells if isinstance(v, str) and _REEMP.search(v)],
        }
    hdr = wb.get("Age - levels", {}).get(2, {})
    return {"sheets": sheets, "date_of_publication": _excel_date(hdr.get("B")),
            "date_of_next_publication": _excel_date(hdr.get("J")),
            "reemployment_rate_present": any(s["reemployment_cells"] for s in sheets.values())}


def model_side() -> dict:
    shares = {"0": 0.0, "default": spells.derived_inactive_share(), "x02": spells.x02_split()["inactive_share"]}
    rates = {w: spells.lfs_reemployment_rate(w) for w in spells.LFS_RATE_WINDOWS}
    out = {}
    for tag, s in shares.items():
        r0 = spells.expected_months("all", 0.0, 3.0, inactive_share=s)["reemployed"] / 3.0
        est = lambda r: spells.immediate_share_from_reemployment_rate(r, inactive_share=s)  # noqa: E731
        out[tag] = {"inactive_share": s, "R0_mean_reemployed_0_3m_at_j0": r0,
                    "j_uw_window_1997_2007": est(rates["uw"]), "j_latest_2014q2_2018q1": est(rates["latest"])}
    return {"lfs_reemployment_rate_all_ages": rates, "windows": spells.LFS_RATE_WINDOWS,
            "formula": "j = (rate - R0) / (1 - R0); rate = LFS share of people made redundant in the 3 months "
                       "before interview who are employed at interview", "by_inactive_share": out}


def main(argv: list[str]) -> None:
    if len(argv) != 2:
        raise SystemExit("usage: red02_immediate_share.py /path/to/red02nov2026.xlsx")
    path = Path(argv[1])
    data = path.read_bytes()
    desc = describe(read_xlsx(path))
    res = {
        "question": "GATES.md open question (o): re-estimate j from ONS RED02",
        "source": {"dataset": "ONS RED02", "page": PAGE, "url": URL, "file_name": path.name,
                   "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                   "release_date": desc["date_of_publication"],
                   "next_release": desc["date_of_next_publication"],
                   "page_title_2026_12_09": "RED02: Redundancies by age, industry and region"},
        "reemployment_rate_present": desc["reemployment_rate_present"],
        "j": None if not desc["reemployment_rate_present"] else "re-employment series found: extend this script",
        "finding": None if desc["reemployment_rate_present"] else (
                   "This RED02 edition contains no re-employment rate. Its sheets are redundancy "
                   "levels (people made redundant in the 3 months before interview; headed 'thousands' but the "
                   "cells are persons, e.g. 300,056 in Jan-Mar 2009) and redundancy "
                   "rates (level / employees in the previous quarter x 1,000) by age, industry and region, LFS, "
                   "not seasonally adjusted, Jan-Mar 2009 onwards, reweighted from Jan-Mar 2019; small-sample "
                   "cells are shaded and ONS warns of volatility in mid-2023 and 2024. No new j can be "
                   "estimated from it. The last edition found with the series is May 2018 "
                   "(uk_ai_study/dynamics/data/red02_reemployment_rates.csv)."),
        "workbook": desc["sheets"],
        "model": model_side(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2) + "\n")
    print(f"re-employment rate present: {res['reemployment_rate_present']}; sha256 {res['source']['sha256']}")
    for tag, row in res["model"]["by_inactive_share"].items():
        print(f"{tag:8s} s={row['inactive_share']:.3f} R0={row['R0_mean_reemployed_0_3m_at_j0']:.3f} "
              f"j(1997-2007)={row['j_uw_window_1997_2007']:.3f} j(2014Q2-2018Q1)={row['j_latest_2014q2_2018q1']:.3f}")


if __name__ == "__main__":
    main(sys.argv)
