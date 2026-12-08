"""Item A (issue #30): exposure indices. Offline; packaged CSVs and fakes only."""

import numpy as np
import pandas as pd
import pytest

from uk_ai_study.dynamics import indices as ix
from uk_ai_study.exposure import exposure_for_major_group
from uk_ai_study.shocks import group_quotas

GROUPS = np.arange(1, 10)


def ilo_isco() -> pd.DataFrame:
    from importlib import resources

    path = resources.files("uk_ai_study.dynamics") / "data" / "exposure_extra_ilo_isco08.csv"
    return pd.read_csv(str(path), dtype={"isco08": str}).set_index("isco08")


# ------------------------------------------------------------ the setting
@pytest.mark.parametrize("measure", ix.PACKAGED_MEASURES)
def test_raw_matches_frozen_packaged_lookup(measure):
    codes = np.array([1, 4, 9, 2, 7, np.nan, 0, 12])
    np.testing.assert_allclose(
        ix.exposure(codes, measure, "raw"), exposure_for_major_group(codes, measure)
    )


@pytest.mark.parametrize("measure", ix.MEASURES)
def test_min_shift_is_raw_minus_nine_group_min(measure):
    raw = ix.exposure(GROUPS, measure, "raw")
    shifted = ix.exposure(GROUPS, measure, "min_shift")
    np.testing.assert_allclose(shifted, raw - raw.min())
    assert shifted.min() == 0.0
    # normalised over all nine groups, not over the subset passed in
    assert ix.exposure([4], measure, "min_shift")[0] == shifted[3]


@pytest.mark.parametrize("measure", ix.MEASURES)
def test_rank_bottom_zero_top_one(measure):
    r = ix.exposure(GROUPS, measure, "rank")
    assert r.min() == 0.0 and r.max() == 1.0
    raw = ix.exposure(GROUPS, measure, "raw")
    assert np.argmax(r) == np.argmax(raw) and np.argmin(r) == np.argmin(raw)


def test_rank_ties_are_averaged():
    s = pd.Series([0.1, 0.2, 0.2, 0.5], index=[1, 2, 3, 4])
    np.testing.assert_allclose(ix.normalise(s, "rank"), [0.0, 0.5, 0.5, 1.0])


def test_unknown_codes_are_nan():
    out = ix.exposure(np.array([0, 10, -1, np.nan, 3]), "ilo_genai_2025")
    assert np.isnan(out[:4]).all() and np.isfinite(out[4])


def test_bad_measure_or_normalisation_raises():
    with pytest.raises(ValueError):
        ix.exposure(GROUPS, "not_an_index")
    with pytest.raises(ValueError):
        ix.exposure(GROUPS, "c_aioe", "zscore")


def fake_persons(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "employment_income": rng.choice([0.0, 25_000.0], n, p=[0.3, 0.7]),
            "weight": rng.uniform(100, 2000, n),
            "soc_major_group": rng.integers(1, 10, n).astype(float),
            "age": rng.integers(18, 66, n),
        }
    )


@pytest.mark.parametrize("measure", ix.MEASURES)
def test_min_shift_reproduces_shocks_quotas(measure):
    """eq 3.4 quotas from raw exposure (shocks.py shifts internally) equal
    those from our min-shifted values: the shift is the same."""
    persons = fake_persons()
    g = persons["soc_major_group"]
    raw = group_quotas(persons.assign(exposure=ix.exposure(g, measure, "raw")), 0.07)
    ours = group_quotas(persons.assign(exposure=ix.exposure(g, measure, "min_shift")), 0.07)
    for k in raw:
        assert ours[k]["quota"] == pytest.approx(raw[k]["quota"], rel=1e-12)


def test_rank_quotas_proportional_to_employment_times_rank():
    persons = fake_persons()
    g = persons["soc_major_group"]
    q = group_quotas(persons.assign(exposure=ix.exposure(g, "ilo_genai_2025", "rank")), 0.07)
    rank = ix.group_values("ilo_genai_2025", "rank")
    rates = pd.Series({k: v["quota_rate"] for k, v in q.items()})
    nonzero = rank[rank > 0].index.astype(float)
    ratio = rates[nonzero] / rank[rank > 0].to_numpy()
    np.testing.assert_allclose(ratio, ratio.iloc[0], rtol=1e-12)
    assert rates[float(rank.idxmin())] == 0.0


# ------------------------------------------------- aggregation and data
def test_aggregator_reproduces_packaged_major_groups():
    unit = ix.unit_group_table()
    unit["g"] = unit.index.str[0].astype(int)
    packaged = ix._csv("uk_ai_study", "uk_soc2020_major_group_ai_exposure.csv").set_index(
        "soc2020_major_group"
    )
    for m in ix.PACKAGED_MEASURES:
        ok = unit[m].notna() & unit["ashe_2025_jobs"].notna()
        agg = unit[ok].groupby("g").apply(
            lambda d: np.average(d[m], weights=d["ashe_2025_jobs"]), include_groups=False
        )
        np.testing.assert_allclose(agg, packaged[m], atol=1e-5)


def test_ilo_major_groups_reaggregate_from_unit_groups():
    unit = ix.unit_group_table()
    unit["g"] = unit.index.str[0].astype(int)
    major = ix.major_group_table()
    for m in ("ilo_genai_2025",) + ix.SENSITIVITY_MEASURES:
        ok = unit[m].notna() & unit["ashe_2025_jobs"].notna()
        agg = unit[ok].groupby("g").apply(
            lambda d: np.average(d[m], weights=d["ashe_2025_jobs"]), include_groups=False
        )
        np.testing.assert_allclose(agg, major[m], atol=1e-6)


def test_ilo_coverage():
    unit = ix.unit_group_table()
    assert len(unit) == 412
    missing = sorted(unit.index[unit["ilo_genai_2025"].isna()])
    assert missing == ["1161", "1225", "1252", "1253"]
    assert len(ilo_isco()) == 427


def test_sources_have_url_date_and_hash():
    from importlib import resources

    path = resources.files("uk_ai_study.dynamics") / "data" / "exposure_extra_sources.csv"
    src = pd.read_csv(str(path))
    assert src["url"].str.startswith("https://").all()
    assert src["sha256"].str.fullmatch(r"[0-9a-f]{64}").all()
    assert pd.to_datetime(src["retrieved"]).notna().all()


# ----------------------------------- source reproduction and benchmarks
def test_ilo_isco_reproduces_published_table_a1():
    occ = ilo_isco()
    # WP 140 Annex Table A1: first and last rows, and the gradient-4 count
    top = occ["ilo_mean_2025"].sort_values(ascending=False)
    assert top.index[0] == "4132" and top.iloc[0] == pytest.approx(0.70)  # data entry clerks
    assert occ.loc["4131", "ilo_mean_2025"] == pytest.approx(0.65)  # typists
    assert occ.loc["9624", "ilo_mean_2025"] == pytest.approx(0.09)
    assert (occ["ilo_gradient_2025"] == "Exposed: Gradient 4").sum() == 13  # p. 40
    assert occ["ilo_mean_2025"].min() == pytest.approx(0.09)


def test_ilo_unit_group_extremes_match_source():
    s = ix.unit_group_table()["ilo_genai_2025"].dropna()
    top10 = s.nlargest(10).index
    bottom10 = s.nsmallest(10).index
    # clerical/secretarial roles lead (WP 140 p. 40); manual work trails
    assert sum(c.startswith("4") for c in top10) >= 6
    assert {c[0] for c in bottom10} <= {"5", "8", "9"}


def test_ilo_benchmark_group_4_first():
    assert ix.major_group_table()["ilo_genai_2025"].idxmax() == 4


def test_packaged_extremes_match_dfe_tables():
    unit = ix.unit_group_table()
    # DfE (2023) Table 2: telephone salespersons top for LLM; Table 3:
    # sports players least exposed to all AI
    assert unit["dsit_llm"].idxmax() == "7113"
    assert unit["dsit_aioe"].idxmin() == "3431"
    assert {"2431", "2421"} <= set(unit["dsit_aioe"].nlargest(5).index)


def test_unit_and_major_spearman():
    unit = ix.unit_group_table()
    rho, n = ix.spearman(unit["c_aioe"], unit["ilo_genai_2025"])
    assert n == 408 and 0.7 < rho < 1.0
    rho_m, n_m = ix.spearman(ix.major_group_table()["c_aioe"], ix.major_group_table()["ilo_genai_2025"])
    assert n_m == 9 and rho_m > 0.8


def test_spearman_helper_known_value():
    a = pd.Series([1, 2, 3, 4, 5.0])
    assert ix.spearman(a, a**3)[0] == pytest.approx(1.0)
    assert ix.spearman(a, -a)[0] == pytest.approx(-1.0)
