"""The paper's dynamics tables: complete or refused, and rounded as the paper says."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analysis" / "dynamics"))
import main_tables as mt  # noqa: E402

PROV = {"data_build": "b", "policyengine_uk": "3"}


def result(cost, **kw):
    return {"cost_bn_2027_prices": cost, "pov_bhc_pp": 0.085, "pov_ahc_pp": 0.1125, "g2_ok": True,
            "cost_after_public_pay_saving_bn_2027_prices": cost - 0.5, "displaced_to_date": 1036912.0,
            "account_bn": {"net_saving": 14.2, "labour_cost_displaced_to_date": 59.1},
            "real_terms_factor": 0.9,
            "diagnostics": {"bootstrap_se": {"cost_bn": 0.2, "pov_bhc_pp": 0.0055, "pov_ahc_pp": 0.0097}},
            "stocks": {"unemployed": 59266.6, "inactive": 1204466.0}, **kw}


def write(folder, family, path, years=mt.YEARS, prov=PROV, costs=(0.8, 1.76, -0.85, 0.04), **kw):
    rows = {row: {e: result(c, **kw) for e, c in zip(mt.ENDS, costs)} for _, row, _ in mt.ROWS}
    (folder / f"{mt.FAMILY.format(family.format(path=path))}__{path}.json").write_text(
        json.dumps({"provenance": prov, "years": {str(y): rows for y in years}}))


@pytest.fixture
def full(tmp_path):
    for family in {f for _, _, f in mt.ROWS}:
        for path in mt.PATHS:
            write(tmp_path, family, path)
    return tmp_path


def test_complete_results_fill_every_cell(full, tmp_path):
    mt.main(["--results", str(full), "--out", str(tmp_path / "out")])
    main, scen = ((tmp_path / "out" / f"{n}.tex").read_text() for n in ("main", "scenarios"))
    assert main.count("2031--32 & 0.8 & 1.8 & $-$0.8 & 0.0 & 0.09 & 0.11 & 60 & 1{,}200") == 2
    assert "& -- " not in main + scen and "DRAFT" not in main + scen
    assert all(f"{label} & " in scen for label, *_ in mt.ROWS)


@pytest.mark.parametrize("what", ["year", "scenario set"])
def test_missing_results_are_refused_unless_draft(full, tmp_path, what):
    if what == "year":
        write(full, mt.MAIN, "survey", years=mt.YEARS[:-1])
    else:
        (full / f"{mt.FAMILY.format('flat_pen0.145')}__linear.json").unlink()
    args = ["--results", str(full), "--out", str(tmp_path / "out")]
    with pytest.raises(SystemExit, match="not scored"):
        mt.main(args)
    assert not (tmp_path / "out").exists()
    mt.main([*args, "--draft"])
    assert "DRAFT" in (tmp_path / "out" / "main.tex").read_text()


@pytest.mark.parametrize("bad", [{"g2_ok": False}, {"failed": "G6"}])
def test_a_failed_gate_stops_even_a_draft(full, tmp_path, bad):
    write(full, mt.MAIN, "linear", **bad)
    with pytest.raises(SystemExit):
        mt.main(["--results", str(full), "--out", str(tmp_path / "out"), "--draft"])


def test_files_from_different_builds_are_refused(full):
    write(full, mt.MAIN, "linear", prov={**PROV, "data_build": "other"})
    with pytest.raises(SystemExit, match="different data builds"):
        mt.provenance(full)


def test_the_text_quotes_the_table(full, tmp_path):
    (full / f"{mt.FAMILY.format('flat_pen0.145')}__linear.json").unlink()  # not needed without the scenario table
    mt.main(["--results", str(full), "--out", str(tmp_path / "out"), "--only", "main"])
    text = (tmp_path / "out" / "values.tex").read_text()
    for want in (r"\dynEvenAFreeLast}{0.8}", r"\dynEvenACostlyLast}{1.8}", r"\dynSurveyBFreeGainLast}{0.8}",
                 r"\dynEvenSavingBLast}{53.2}", r"\dynEvenDisplacedLast}{1{,}040{,}000}", r"\dynSurveyUnemployedFirst}{60{,}000}"):
        assert want in text
    assert not (tmp_path / "out" / "scenarios.tex").exists()


def test_the_scenario_text_quotes_the_scenario_table(full, tmp_path):
    write(full, "flat_pen0", "linear", stocks={"unemployed": 0.0, "inactive": 0.0}, pov_bhc_pp=0.055)
    mt.main(["--results", str(full), "--out", str(tmp_path / "out")])
    text = (tmp_path / "out" / "scenario_values.tex").read_text()
    for want in (r"\dynScenEvenLowBhc}{0.06}", r"\dynScenEvenNoGapBhc}{0.06}", r"\dynScenSurveyLowBhc}{0.09}",
                 r"\dynScenEvenHighBFreeGain}{0.8}", r"\dynScenEvenPricesACostly}{1.8}"):
        assert want in text


def test_a_small_gain_prints_as_zero_without_a_sign():
    assert mt.money(-0.04) == "0.0"


def test_base_b_break_even_is_interpolated_and_needs_a_sign_change(full, tmp_path):
    args = ["--results", str(full), "--out", str(tmp_path / "out"), "--only", "main"]
    write(full, mt.MAIN, "linear", costs=(2.4, 5.0, -9.0, 1.5))
    mt.main(args)
    assert r"\dynEvenBBreakEvenAiPctLast}{60}" in (tmp_path / "out" / "values.tex").read_text()
    write(full, mt.MAIN, "linear", costs=(2.4, 5.0, -9.0, -1.5))
    with pytest.raises(SystemExit, match="no longer changes sign"):
        mt.main(args)
