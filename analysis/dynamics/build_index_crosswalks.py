"""Build the extra exposure indices for the dynamics track (item A, issue #30).

Adds the ILO refined GenAI exposure index (Gmyrek et al. 2025, ILO Working
Paper 140, doi 10.54394/HETP0387) to UK SOC2020, using the same convention as
the packaged indices in ``uk_ai_study/data`` (PolicyEngine/populace#325):

    ISCO-08 4-digit occupation mean of task scores (``mean_score_2025``)
    -> UK SOC2020 unit group: unweighted mean over the unique SOC2020 x ISCO-08
       pairs of the ONS SOC2020 Volume 2 coding index (Dec 2025 edition)
    -> major group 1-9: employment-weighted mean, ASHE 2025 Table 14 jobs
       (unit groups with no ASHE count drop out of the weighted mean, as in the
       packaged files).

A sensitivity column weights each ISCO link by the number of coding-index
entries that carry it instead of counting unique pairs once.

Raw downloads go to a fresh directory OUTSIDE the repo and are read as data
(stdlib zip/xml reader below; no openpyxl in the project environment). Only
derived CSVs are committed, with source URL, retrieval date and SHA-256 in
``exposure_extra_sources.csv``.

Run (from the repo root; -I keeps the raw directory off sys.path):

    python -I analysis/dynamics/build_index_crosswalks.py --raw /path/outside/repo --download
    python -I analysis/dynamics/build_index_crosswalks.py --raw /path/outside/repo

Outputs (uk_ai_study/dynamics/data/):
    exposure_extra_ilo_isco08.csv   ILO occupation means at ISCO-08 (427 rows)
    exposure_extra_soc_isco_pairs.csv  SOC2020 x ISCO-08 pairs, coding-index entry counts
    exposure_extra_unit_group.csv   SOC2020 unit groups (412 rows)
    exposure_extra_major_group.csv  SOC2020 major groups (9 rows)
    exposure_extra_sources.csv      provenance
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import re
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "uk_ai_study" / "dynamics" / "data"
PACKAGED_UNIT = REPO / "uk_ai_study" / "data" / "uk_soc2020_ai_exposure.csv"

#: Pinned commit of the ILO authors' public data release (CC BY 4.0). The
#: working paper links to it (p. 37, note to Figure 16).
ILO_COMMIT = "ce5fc25c2a0db2757c5bfa797c4cfc8b408431ea"

#: Commit of PolicyEngine/populace (branch feature/uk-ai-exposure-analysis)
#: that last touched the vendored ASHE table.
ASHE_COMMIT = "6ec6461d972d230d8b675da4629e342d700c397a"

SOURCES = {
    "ilo_final_scores.xlsx": (
        "https://raw.githubusercontent.com/pgmyrek/2025_GenAI_scores_ISCO08/"
        f"{ILO_COMMIT}/Final_Scores_ISCO08_Gmyrek_et_al_2025.xlsx"
    ),
    "ons_soc2020_coding_index.xlsx": (
        "https://www.ons.gov.uk/file?uri=/methodology/classificationsandstandards/"
        "standardoccupationalclassificationsoc/soc2020/"
        "soc2020volume2codingrulesandconventions/"
        "soc2020volume2thecodingindexexcel03122025.xlsx"
    ),
    # ONS ASHE 2025 Table 14 unit-group jobs (OGL v3.0), the copy vendored in
    # PolicyEngine/populace#325 and used by the packaged exposure files.
    "ashe_table14_2025_soc4.csv": (
        "https://raw.githubusercontent.com/PolicyEngine/populace/"
        f"{ASHE_COMMIT}/packages/populace-build/src/populace/"
        "build/uk_runtime/occupation_targets_data/ashe_table14_2025_soc4.csv"
    ),
}

LICENCES = {
    "ilo_final_scores.xlsx": "CC BY 4.0 (ILO / authors)",
    "ons_soc2020_coding_index.xlsx": "Open Government Licence v3.0",
    "ashe_table14_2025_soc4.csv": "Open Government Licence v3.0",
}

#: Spot checks against ILO WP 140, Annex Table A1 (pp. 48-61 of the printed
#: paper): ISCO-08 code -> (mean, SD) as printed to two decimals.
TABLE_A1_SPOT = {
    "4132": (0.70, 0.03),  # Data entry clerks (first row)
    "4131": (0.65, 0.05),  # Typists and word processing operators
    "4311": (0.64, 0.07),  # Accounting and bookkeeping clerks
    "2643": (0.59, 0.11),  # Translators (first Gradient 3 row)
    "9611": (0.09, 0.02),  # Garbage and recycling collectors
    "9624": (0.09, 0.03),  # Water and firewood collectors (last row)
}


# ---------------------------------------------------------------- xlsx reader
_NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def _xml(z: zipfile.ZipFile, name: str) -> ET.Element:
    data = z.read(name)
    # Downloaded files are untrusted: refuse DTDs/entities outright (the
    # project has no defusedxml; xlsx parts never legitimately carry a DTD).
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError(f"refusing {name}: contains a DTD or entity declaration")
    return ET.fromstring(data)


def _col_index(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_xlsx(path: Path, sheet: str) -> list[list[str | None]]:
    """Rows of one worksheet as lists of strings (stdlib only)."""
    with zipfile.ZipFile(path) as z:
        wb = _xml(z, "xl/workbook.xml")
        rels = _xml(z, "xl/_rels/workbook.xml.rels")
        target = {r.get("Id"): r.get("Target") for r in rels}
        part = None
        for s in wb.find("m:sheets", _NS):
            if s.get("name") == sheet:
                t = target[s.get("{%s}id" % _NS["r"])].lstrip("/")
                part = t if t.startswith("xl/") else "xl/" + t
        if part is None:
            raise KeyError(f"sheet {sheet!r} not in {path.name}")
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in _xml(z, "xl/sharedStrings.xml").findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % _NS["m"])))
        rows = []
        for row in _xml(z, part).iter("{%s}row" % _NS["m"]):
            vals = {}
            for c in row.findall("m:c", _NS):
                v = c.find("m:v", _NS)
                if c.get("t") == "s" and v is not None:
                    val = shared[int(v.text)]
                elif c.get("t") == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{%s}t" % _NS["m"]))
                else:
                    val = v.text if v is not None else None
                vals[_col_index(c.get("r"))] = val
            rows.append([vals.get(i) for i in range(max(vals) + 1)] if vals else [])
        return rows


def xlsx_frame(path: Path, sheet: str, header_row: int = 0) -> pd.DataFrame:
    rows = read_xlsx(path, sheet)
    header = rows[header_row]
    body = [r + [None] * (len(header) - len(r)) for r in rows[header_row + 1 :]]
    return pd.DataFrame([r[: len(header)] for r in body], columns=header)


# ------------------------------------------------------------------- download
def download(raw: Path) -> None:
    raw.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        path = raw / name
        if not path.exists():
            print(f"downloading {name}")
            subprocess.run(
                # ons.gov.uk and bls.gov refuse requests without a browser-like
                # User-Agent; the string carries no identity.
                ["curl", "-sSfL", "-A", "Mozilla/5.0", "-o", str(path), url], check=True
            )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------- build
def ilo_isco(raw: Path) -> pd.DataFrame:
    """ILO 2025 occupation-level scores at ISCO-08 4-digit."""
    path = raw / "ilo_final_scores.xlsx"
    with zipfile.ZipFile(path) as z:
        first = _xml(z, "xl/workbook.xml").find("m:sheets", _NS)[0].get("name")
    d = xlsx_frame(path, first)
    d["isco08"] = d["ISCO_08"].astype(str).str.split(".").str[0].str.zfill(4)
    for c in ("score_2025", "mean_score_2025", "SD_2025"):
        d[c] = pd.to_numeric(d[c])
    occ = d.groupby("isco08").agg(
        title=("Title", "first"),
        ilo_mean_2025=("mean_score_2025", "first"),
        ilo_sd_2025=("SD_2025", "first"),
        recomputed_mean=("score_2025", "mean"),
        n_tasks=("score_2025", "size"),
        ilo_gradient_2025=("potential25", "first"),
    )
    # The published occupation mean (Table A1, ``mean_score_2025``) is the
    # mean of the occupation's task scores rounded to two decimals. One
    # occupation does not match: 7126 Plumbers and pipe fitters is published
    # at 0.18 but its five task scores average 0.1515. The headline column is
    # the published mean (the source's index); the recomputed mean is kept as
    # ``ilo_task_mean_2025`` for a sensitivity check.
    assert d.groupby("isco08")["mean_score_2025"].nunique().max() == 1
    gap = (occ["ilo_mean_2025"] - occ["recomputed_mean"]).abs()
    off = sorted(gap[gap > 0.005 + 1e-9].index)
    assert off == ["7126"], f"unexpected published-vs-task mean mismatches: {off}"
    assert len(d) == 3265 and len(occ) == 427, (len(d), len(occ))
    for code, (mean, sd) in TABLE_A1_SPOT.items():
        assert round(occ.loc[code, "ilo_mean_2025"], 2) == mean, code
        assert round(occ.loc[code, "ilo_sd_2025"], 2) == sd, code
    return occ.rename(columns={"recomputed_mean": "ilo_task_mean_2025"}).reset_index()


def coding_index_pairs(raw: Path) -> pd.DataFrame:
    """SOC2020 unit group x ISCO-08 pairs with their coding-index entry counts."""
    idx = xlsx_frame(raw / "ons_soc2020_coding_index.xlsx", "SOC2020 coding index")
    pairs = idx[["SOC_2020", "ISCO-08 code based on SOC2020"]].rename(
        columns={"SOC_2020": "soc2020", "ISCO-08 code based on SOC2020": "isco08"}
    )
    pairs = pairs.dropna()
    pairs["soc2020"] = pairs["soc2020"].astype(str).str.strip()
    pairs["isco08"] = pairs["isco08"].astype(str).str.split(".").str[0].str.strip().str.zfill(4)
    pairs = pairs[pairs["soc2020"].str.fullmatch(r"[1-9]\d{3}")]
    pairs = pairs[pairs["isco08"].str.fullmatch(r"\d{4}")]
    return pairs.groupby(["soc2020", "isco08"]).size().rename("n_entries").reset_index()


def unit_groups(occ: pd.DataFrame, pairs: pd.DataFrame, raw: Path) -> pd.DataFrame:
    packaged = pd.read_csv(PACKAGED_UNIT, dtype={"soc2020_code": str})
    linked = pairs.merge(
        occ[["isco08", "ilo_mean_2025", "ilo_task_mean_2025"]], on="isco08", how="inner"
    )
    grp = linked.groupby("soc2020")
    unit = pd.DataFrame(
        {
            "ilo_genai_2025": grp["ilo_mean_2025"].mean(),
            "ilo_genai_2025_entry_weighted": grp.apply(
                lambda g: np.average(g["ilo_mean_2025"], weights=g["n_entries"]),
                include_groups=False,  # pandas >= 2.2
            ),
            "ilo_genai_2025_task_mean": grp["ilo_task_mean_2025"].mean(),
            "ilo_n_isco_links": grp.size(),
        }
    )
    out = packaged[["soc2020_code", "soc_title"]].merge(
        unit, left_on="soc2020_code", right_index=True, how="left"
    )
    ashe = pd.read_csv(raw / "ashe_table14_2025_soc4.csv", dtype={"soc_code": str})
    out = out.merge(
        ashe[["soc_code", "employment_jobs"]].rename(
            columns={"soc_code": "soc2020_code", "employment_jobs": "ashe_2025_jobs"}
        ),
        on="soc2020_code",
        how="left",
    )
    out["ilo_n_isco_links"] = out["ilo_n_isco_links"].fillna(0).astype(int)
    # ISCO codes linked in the coding index but not scored by the ILO
    # (armed forces 0110/0210/0310 and six n.e.c. codes absent from WP 140)
    n_pairs = out["soc2020_code"].map(pairs.groupby("soc2020").size()).fillna(0).astype(int)
    out["ilo_n_isco_unscored"] = n_pairs - out["ilo_n_isco_links"]
    return out


def major_groups(unit: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Employment-weighted means (ASHE 2025 Table 14 jobs), packaged convention."""
    u = unit.assign(soc2020_major_group=unit["soc2020_code"].str[0].astype(int))
    rows = []
    for g, d in u.groupby("soc2020_major_group"):
        row = {"soc2020_major_group": g}
        for c in columns:
            m = d[c].notna() & d["ashe_2025_jobs"].notna()
            row[c] = float(np.average(d.loc[m, c], weights=d.loc[m, "ashe_2025_jobs"]))
        row["employment_jobs_thousands"] = d["ashe_2025_jobs"].sum() / 1000
        row["n_unit_groups"] = len(d)
        row["n_unit_groups_scored"] = int(d[columns[0]].notna().sum())
        row["n_unit_groups_weighted"] = int((d[columns[0]].notna() & d["ashe_2025_jobs"].notna()).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def check_aggregator(raw: Path) -> float:
    """Re-aggregating the packaged unit-group columns must reproduce the
    packaged major-group table (validates weights and missing-weight rule)."""
    packaged = pd.read_csv(PACKAGED_UNIT, dtype={"soc2020_code": str})
    ashe = pd.read_csv(raw / "ashe_table14_2025_soc4.csv", dtype={"soc_code": str})
    u = packaged.merge(
        ashe[["soc_code", "employment_jobs"]].rename(
            columns={"soc_code": "soc2020_code", "employment_jobs": "ashe_2025_jobs"}
        ),
        on="soc2020_code",
        how="left",
    )
    cols = ["c_aioe", "felten_aioe", "eloundou_beta", "dsit_aioe", "dsit_llm"]
    mine = major_groups(u, cols).set_index("soc2020_major_group")
    ref = pd.read_csv(REPO / "uk_ai_study" / "data" / "uk_soc2020_major_group_ai_exposure.csv")
    ref = ref.set_index("soc2020_major_group")
    gap = float((mine[cols] - ref[cols]).abs().to_numpy().max())
    assert gap < 1e-5, f"aggregator does not reproduce packaged major groups ({gap})"
    assert np.allclose(mine["employment_jobs_thousands"], ref["employment_jobs_thousands"])
    assert (mine["n_unit_groups_weighted"] == ref["n_unit_groups_weighted"]).all()
    return gap


def sources_table(raw: Path, retrieved: str, accept_new: bool) -> pd.DataFrame:
    """Provenance rows. Downloads must match the committed hashes (and then
    keep the committed retrieval date) unless ``accept_new`` is set."""
    path = OUT / "exposure_extra_sources.csv"
    old = pd.read_csv(path).set_index("file") if path.exists() else None
    rows = []
    for name, url in SOURCES.items():
        digest = sha256(raw / name)
        date = retrieved
        if old is not None and name in old.index:
            if old.loc[name, "sha256"] == digest:
                date = old.loc[name, "retrieved"]
            elif not accept_new:
                sys.exit(
                    f"{name}: sha256 {digest} differs from the committed "
                    f"{old.loc[name, 'sha256']}; upstream changed. Inspect, then "
                    "rerun with --accept-new-hashes."
                )
        rows.append(
            {"file": name, "url": url, "retrieved": date, "sha256": digest,
             "licence": LICENCES[name]}
        )
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", type=Path, required=True, help="raw download dir, outside the repo")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--retrieved", default=dt.date.today().isoformat(),
                    help="retrieval date recorded for new or changed files")
    ap.add_argument("--accept-new-hashes", action="store_true",
                    help="allow raw files whose sha256 differs from the committed one")
    args = ap.parse_args(argv)
    raw = args.raw.resolve()
    if REPO in raw.parents or raw == REPO:
        sys.exit("--raw must be outside the repository")
    if args.download:
        download(raw)
    sources = sources_table(raw, args.retrieved, args.accept_new_hashes)

    gap = check_aggregator(raw)
    print(f"aggregator check: max |gap| vs packaged major groups = {gap:.2e}")

    occ = ilo_isco(raw)
    pairs = coding_index_pairs(raw)
    unit = unit_groups(occ, pairs, raw)
    major = major_groups(
        unit, ["ilo_genai_2025", "ilo_genai_2025_entry_weighted", "ilo_genai_2025_task_mean"]
    )

    unscored = sorted(set(pairs["isco08"]) - set(occ["isco08"]))
    print(f"ISCO codes in coding index without an ILO score: {unscored}")
    print(f"unit groups scored: {unit['ilo_genai_2025'].notna().sum()} of {len(unit)}")

    OUT.mkdir(parents=True, exist_ok=True)
    occ.round(6).to_csv(OUT / "exposure_extra_ilo_isco08.csv", index=False)
    # the SOC2020 x ISCO-08 pairs (ONS, OGL), so unit-group values can be
    # recomputed offline
    pairs.rename(columns={"soc2020": "soc2020_code"}).to_csv(
        OUT / "exposure_extra_soc_isco_pairs.csv", index=False
    )
    unit.round(6).to_csv(OUT / "exposure_extra_unit_group.csv", index=False)
    major.round(6).to_csv(OUT / "exposure_extra_major_group.csv", index=False)
    sources.to_csv(OUT / "exposure_extra_sources.csv", index=False)
    print(major.to_string(index=False))


if __name__ == "__main__":
    main()
