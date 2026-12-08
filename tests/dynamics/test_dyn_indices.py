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


ALL = ix.MEASURES + ix.SENSITIVITY_MEASURES


@pytest.mark.parametrize("measure", ALL)
def test_min_shift_is_raw_minus_nine_group_min(measure):
    raw = ix.exposure(GROUPS, measure, "raw")
    shifted = ix.exposure(GROUPS, measure, "min_shift")
    np.testing.assert_allclose(shifted, raw - raw.min())
    assert shifted.min() == 0.0
    # normalised over all nine groups, not over the subset passed in
    assert ix.exposure([4], measure, "min_shift")[0] == shifted[3]


@pytest.mark.parametrize("measure", ALL)
def test_rank_is_ordinal_position_over_eight(measure):
    raw = ix.exposure(GROUPS, measure, "raw")
    r = ix.exposure(GROUPS, measure, "rank")
    assert len(set(raw)) == 9  # no ties in any packaged index
    np.testing.assert_allclose(np.sort(r), np.arange(9) / 8)
    np.testing.assert_array_equal(np.argsort(r), np.argsort(raw))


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


def fake_persons(n=3000, seed=0, missing_share=0.0):
    rng = np.random.default_rng(seed)
    soc = rng.integers(1, 10, n).astype(float)
    soc[rng.random(n) < missing_share] = np.nan
    return pd.DataFrame(
        {
            "employment_income": rng.choice([0.0, 25_000.0], n, p=[0.3, 0.7]),
            "weight": rng.uniform(100, 2000, n),
            "soc_major_group": soc,
            "age": rng.integers(18, 66, n),
        }
    )


def imputed(persons, values):
    """The pipeline's fill: employment-weighted mean of the matched employed."""
    emp = persons["employment_income"].to_numpy() > 0
    w = persons["weight"].to_numpy()
    ok = np.isfinite(values) & emp
    return np.where(np.isfinite(values), values, np.average(values[ok], weights=w[ok]))


@pytest.mark.parametrize("measure", ALL)
def test_min_shift_reproduces_shocks_quotas(measure):
    """eq 3.4 quotas from raw exposure (shocks.py shifts internally) equal
    those from our min-shifted values: the shift is the same."""
    persons = fake_persons()
    g = persons["soc_major_group"]
    raw = group_quotas(persons.assign(exposure=ix.exposure(g, measure, "raw")), 0.07)
    ours = group_quotas(persons.assign(exposure=ix.exposure(g, measure, "min_shift")), 0.07)
    for k in raw:
        assert ours[k]["quota"] == pytest.approx(raw[k]["quota"], rel=1e-12)


@pytest.mark.parametrize("measure", ("c_aioe", "ilo_genai_2025"))
def test_min_shift_reproduces_shocks_quotas_with_missing_soc(measure):
    persons = fake_persons(missing_share=0.1)
    g = persons["soc_major_group"]
    raw = group_quotas(persons.assign(exposure=imputed(persons, ix.exposure(g, measure, "raw"))), 0.07)
    ours = group_quotas(
        persons.assign(exposure=imputed(persons, ix.exposure(g, measure, "min_shift"))), 0.07
    )
    assert -1.0 in raw
    for k in raw:
        assert ours[k]["quota"] == pytest.approx(raw[k]["quota"], rel=1e-10)


def test_rank_variants_give_identical_quotas():
    """Why the rank scale does not matter: shocks.py re-shifts and rescales."""
    persons = fake_persons()
    g = persons["soc_major_group"]
    r = ix.exposure(g, "ilo_genai_2025", "rank")  # (rank-1)/8
    base = group_quotas(persons.assign(exposure=r), 0.07)
    for variant in (r * 8 + 1, (r * 8 + 1) / 9):  # raw ranks, rank/n
        q = group_quotas(persons.assign(exposure=variant), 0.07)
        for k in base:
            assert q[k]["quota"] == pytest.approx(base[k]["quota"], rel=1e-12)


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


def test_ilo_unit_groups_recompute_from_committed_pairs():
    """Unique-pair unweighted mean (headline) and entry-weighted sensitivity."""
    from importlib import resources

    path = resources.files("uk_ai_study.dynamics") / "data" / "exposure_extra_soc_isco_pairs.csv"
    pairs = pd.read_csv(str(path), dtype={"soc2020_code": str, "isco08": str})
    assert not pairs.duplicated(["soc2020_code", "isco08"]).any()
    linked = pairs.merge(ilo_isco()["ilo_mean_2025"].reset_index(), on="isco08")
    unique = linked.groupby("soc2020_code")["ilo_mean_2025"].mean()
    weighted = linked.groupby("soc2020_code").apply(
        lambda d: np.average(d["ilo_mean_2025"], weights=d["n_entries"]), include_groups=False
    )
    unit = ix.unit_group_table()
    np.testing.assert_allclose(unit.loc[unique.index, "ilo_genai_2025"], unique, atol=1e-6)
    np.testing.assert_allclose(
        unit.loc[weighted.index, "ilo_genai_2025_entry_weighted"], weighted, atol=1e-6
    )
    # the doc's group 7 drivers
    p7111 = pairs[pairs.soc2020_code == "7111"].set_index("isco08")["n_entries"]
    assert p7111.sum() == 146 and p7111["5223"] == 127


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
    # the single published-vs-task-mean discrepancy (7126 Plumbers)
    gap = (occ["ilo_mean_2025"] - occ["ilo_task_mean_2025"]).abs()
    assert list(gap.index[gap > 0.005 + 1e-9]) == ["7126"]


def test_ilo_unit_group_extremes_match_source():
    s = ix.unit_group_table()["ilo_genai_2025"].dropna()
    top10 = s.nlargest(10).index
    bottom10 = s.nsmallest(10).index
    # clerical/secretarial roles lead (WP 140 p. 40); manual work trails
    assert sum(c.startswith("4") for c in top10) >= 6
    assert {c[0] for c in bottom10} <= {"5", "8", "9"}


def test_ilo_benchmark_group_4_first():
    assert ix.major_group_table()["ilo_genai_2025"].idxmax() == 4


@pytest.mark.parametrize(
    "measure, order",
    [
        ("ilo_genai_2025", [4, 1, 3, 2, 7, 6, 5, 9, 8]),
        ("ilo_genai_2025_task_mean", [4, 1, 3, 2, 7, 6, 5, 9, 8]),
        ("ilo_genai_2025_entry_weighted", [4, 7, 1, 3, 2, 8, 6, 5, 9]),
    ],
)
def test_ilo_variant_orders_as_documented(measure, order):
    s = ix.major_group_table()[measure]
    assert list(s.sort_values(ascending=False).index) == order
    assert ix.group_values(measure, "min_shift").idxmin() == order[-1]


def test_packaged_extremes_match_dfe_tables():
    unit = ix.unit_group_table()
    # DfE (2023) Table 2: telephone salespersons top for LLM; Table 3:
    # sports players least exposed to all AI
    assert unit["dsit_llm"].idxmax() == "7113"
    assert unit["dsit_aioe"].idxmin() == "3431"
    assert {"2431", "2421"} <= set(unit["dsit_aioe"].nlargest(5).index)


def test_packaged_extremes_match_felten_and_eloundou():
    unit = ix.unit_group_table()
    # Eloundou et al. Table 4 (human beta): writers, translators, PR specialists
    assert unit["eloundou_beta"].idxmax() == "2493"  # PR professionals
    assert "3412" in unit["eloundou_beta"].nlargest(3).index  # authors, writers, translators
    # Felten Appendix A: finance/analytical professionals top; physical
    # performance and construction bottom
    assert "2421" in unit["felten_aioe"].nlargest(3).index  # chartered accountants
    assert unit["felten_aioe"].idxmin() == "3431"  # sports players


def test_unit_and_major_spearman():
    unit = ix.unit_group_table()
    rho, n = ix.spearman(unit["c_aioe"], unit["ilo_genai_2025"])
    assert n == 408 and rho == pytest.approx(0.86, abs=0.005)
    assert ix.spearman(unit["c_aioe"], unit["dsit_llm"])[1] == 412
    major = ix.major_group_table()
    rho_m, n_m = ix.spearman(major["c_aioe"], major["ilo_genai_2025"])
    assert n_m == 9 and rho_m == pytest.approx(0.97, abs=0.005)


def test_spearman_helper_known_value():
    a = pd.Series([1, 2, 3, 4, 5.0])
    assert ix.spearman(a, a**3)[0] == pytest.approx(1.0)
    assert ix.spearman(a, -a)[0] == pytest.approx(-1.0)
