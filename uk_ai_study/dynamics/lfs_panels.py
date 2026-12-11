"""Optional refinement of item C from LFS five-quarter longitudinal panels.

The panels are licensed (UK Data Service) and are not in the repository or on
the author's laptop; ``analysis/dynamics/calibrate_spells.py --lfs-panels PATH``
runs this module where they are available. It measures, by age band, the
quarterly destinations of unemployed people, in two populations:

* ``all_unemployed``: ILO unemployed at wave q (comparable to ONS X02);
* ``recent_job_losers``: employed at wave q-1 and unemployed at wave q, the
  population closest to displaced workers.

The share of exits going to inactivity is, like the raw X02 share, subject to
LFS misclassification; it is the age-specific counterpart of the raw X02
share (``spells.x02_split()['inactive_share']``), not of the derived default.

Patterns follow PolicyEngine/young-worker-nics ``neet.py`` (LGWT* weight
auto-detection, tab-separated panels) and PolicyEngine/nics-exemption-inactive-
employees ``lfs.py`` (INCAC05q status codes: 1-4 employed, 5 ILO unemployed,
6+ inactive; negatives missing). numpy and pandas only, imported lazily.
"""
from __future__ import annotations

INCAC_COLS = [f"INCAC05{q}" for q in range(1, 6)]
AGE_COLS = ("AGE1", "AGE")


def load_panels(paths):
    """Load and stack tab-separated five-quarter panels; the LGWT* weight is renamed to LGWT."""
    import pandas as pd

    frames = []
    for path in paths:
        panel = pd.read_csv(path, sep="\t")
        weight_cols = [c for c in panel.columns if c.upper().startswith("LGWT")]
        if len(weight_cols) != 1:
            raise ValueError(f"{path}: expected one LGWT* weight column, found {weight_cols}")
        frames.append(panel.rename(columns={weight_cols[0]: "LGWT"}))
    return pd.concat(frames, ignore_index=True)


def _band(age):
    import numpy as np

    age = np.asarray(age, float)
    return np.select([np.isnan(age) | (age < 16), age < 25, age < 50], ["<16", "16-24", "25-49"], "50+")


def transitions(panel, population: str = "all_unemployed"):
    """Weighted quarterly destinations of the unemployed, by age band (and 'all').

    Pools every eligible consecutive wave pair. Returns columns band, pairs,
    weight, p_still, p_to_e, p_to_i, inactive_share (= p_to_i / (p_to_e + p_to_i)).
    """
    import numpy as np
    import pandas as pd

    age_col = next((c for c in AGE_COLS if c in panel.columns), None)
    if age_col is None:
        raise KeyError(f"panel needs one of {AGE_COLS}")
    status = panel[INCAC_COLS].to_numpy(float)
    w = panel["LGWT"].to_numpy(float)
    band = _band(panel[age_col].to_numpy())
    emp = (status >= 1) & (status <= 4)
    unemp = status == 5
    inact = status >= 6
    valid = status >= 1
    rows = []
    first = 1 if population == "recent_job_losers" else 0
    if population not in ("all_unemployed", "recent_job_losers"):
        raise ValueError(population)
    for q in range(first, 4):
        sel = unemp[:, q] & valid[:, q + 1]
        if population == "recent_job_losers":
            sel &= emp[:, q - 1]
        rows.append(pd.DataFrame({"band": band[sel], "w": w[sel], "e": emp[sel, q + 1],
                                  "u": unemp[sel, q + 1], "i": inact[sel, q + 1]}))
    df = pd.concat(rows, ignore_index=True)
    df = df[(df["band"] != "<16") & (df["w"] > 0)]  # "<16" also holds missing ages

    def summarise_group(g):
        tot = g["w"].sum()
        pe, pu, pi = ((g["w"] * g[k]).sum() / tot for k in ("e", "u", "i"))
        return pd.Series({"pairs": len(g), "weight": tot, "p_still": pu, "p_to_e": pe, "p_to_i": pi,
                          "inactive_share": pi / (pe + pi) if pe + pi > 0 else np.nan})

    out = [summarise_group(g).rename(b) for b, g in df.groupby("band")]
    out.append(summarise_group(df).rename("all"))
    res = pd.DataFrame(out)
    res.index.name = "band"
    return res.reset_index()


def summarise(panel):
    """Both populations side by side."""
    import pandas as pd

    a = transitions(panel, "all_unemployed").assign(population="all_unemployed")
    b = transitions(panel, "recent_job_losers").assign(population="recent_job_losers")
    return pd.concat([a, b], ignore_index=True)
