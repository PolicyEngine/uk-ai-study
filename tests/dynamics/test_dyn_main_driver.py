"""The main-case driver end to end on a small made-up population: the same runs
and the same results as the static model, and safe to stop at any moment."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from statesim import evidence as ev

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "analysis" / "dynamics"), str(ROOT / "analysis")]
import main_score as ms  # noqa: E402
import run_path as rp  # noqa: E402

from uk_ai_study import data, runner, shocks  # noqa: E402

N, HH = 90, 30
PROV = {"data_build": "fake-build-aaaa1111", "policyengine_uk": "0"}


def population():
    rng = np.random.default_rng(4)
    group = rng.integers(1, 5, N).astype(float)
    earn = np.where(rng.random(N) < .85, rng.lognormal(10.2, .6, N), 0.0)
    persons = pd.DataFrame(dict(
        age=rng.integers(17, 70, N).astype(float), employment_income=earn, weight=np.repeat(rng.uniform(1e5, 5e5, HH), 3),
        exposure=np.array([0, .6, .7, -.3, -.7])[group.astype(int)], soc_major_group=group,
        complementarity=np.array([0, .67, .54, .62, .55])[group.astype(int)],
        dividend_income=np.where(rng.random(N) < .2, 9000.0, 0.0)))
    extra = dict(employment_sector=np.where(rng.random(N) < .25, "PUBLIC", "PRIVATE"),
                 private_pension_income=np.where(rng.random(N) < .2, 4000.0, 0.0), jsa_contrib_reported=np.zeros(N),
                 self_employment_income=np.zeros(N),
                 hours_worked=np.where(earn > 0, 1800.0, 0.0), employment_status=np.where(earn > 0, 1, 0),
                 ni_employer=.15 * np.clip(earn - 5000, 0, None), employer_pension_contributions=.05 * earn)
    return persons, extra, rng.random(HH) < .5


class FakeSim:
    """Household outcomes as a non-linear function of every input the runs set."""

    def __init__(self, persons, extra, flags):
        self.p, self.x, self.flags, self.inputs = persons.copy(), dict(extra), np.array(flags), {}

    def set_input(self, var, period, values):
        if var == "would_claim_uc":
            self.flags = np.asarray(values, bool)
        else:
            self.x[var] = np.asarray(values, float)

    def calculate(self, var, period=None, map_to=None):
        return SimpleNamespace(values=self._v(var, map_to))

    def _v(self, var, map_to):
        hh = np.arange(N) // 3
        add = lambda v: np.bincount(hh, weights=np.asarray(v, float), minlength=HH)  # noqa: E731
        if var in ("household_id", "benunit_id"):
            return np.arange(HH)
        if var in ("person_household_id", "person_benunit_id"):
            return hh
        if var == "would_claim_uc":
            return self.flags
        if var == "household_weight":
            return self.p["weight"].to_numpy()[::3]
        if var == "household_count_people":
            return np.full(HH, 3.0)
        pay, div = self.p["employment_income"].to_numpy(), self.p["dividend_income"].to_numpy()
        jsa = self.x["jsa_contrib_reported"]
        tax = add(.3 * np.clip(pay + div + jsa - 12_000, 0, None) + .05 * np.clip(div - 500, 0, None))
        uc = np.where(self.flags, np.clip(14_000 - .55 * add(pay) - add(jsa), 0, None), 0.0)
        net = add(pay + div) + add(jsa) + uc - tax + .01 * add(self.x["hours_worked"])
        if map_to == "person" and var in self.x:
            return self.x[var]
        if var in ("income_tax", "national_insurance", "ni_employer"):
            return self.x["ni_employer"] if var == "ni_employer" else np.zeros(N)
        out = {"gov_balance": tax - uc - add(jsa), "household_benefits": uc + add(jsa), "universal_credit": uc,
               "household_market_income": add(pay + div), "hbai_household_net_income": net,
               "hbai_household_net_income_ahc": net - 6000, "equiv_hbai_household_net_income": net / 1.8,
               "equiv_hbai_household_net_income_ahc": (net - 6000) / 1.7, "poverty_threshold_bhc": np.full(HH, 17_000.0),
               "poverty_threshold_ahc": np.full(HH, 14_000.0)}
        return out[var]


@pytest.fixture
def world(monkeypatch, tmp_path):
    import policyengine_uk

    persons, extra, flags = population()
    made = []
    monkeypatch.setattr(data, "microsimulation", lambda reform=None: FakeSim(persons, extra, flags))
    monkeypatch.setattr(runner, "build_person_table", lambda sim, period: persons.copy())

    def shocked(_, tab, period, base_arrays=None):
        made.append(period)
        # the constructor removes work-related amounts of people who do not work at all
        x = {**extra, "hours_worked": np.where(tab["displaced"], 0.0, extra["hours_worked"])}
        return FakeSim(tab, x, flags)
    monkeypatch.setattr(shocks, "build_shocked_simulation", shocked)
    lel = SimpleNamespace(gov=SimpleNamespace(hmrc=SimpleNamespace(national_insurance=SimpleNamespace(
        class_1=SimpleNamespace(thresholds=SimpleNamespace(lower_earnings_limit=125.0))))))
    monkeypatch.setattr(policyengine_uk, "CountryTaxBenefitSystem", lambda: SimpleNamespace(parameters=lambda _: lel))
    monkeypatch.setattr(shocks, "TRANSITION_ZEROED_VARIABLES", ("hours_worked",))
    monkeypatch.setattr(rp, "provenance", lambda: dict(PROV))
    monkeypatch.setattr(rp.gc, "collect", lambda *a: 0)  # slow with the model imported, and not needed here
    monkeypatch.setattr(rp.os, "fsync", lambda fd: None)
    return SimpleNamespace(made=made, tmp=tmp_path)


def args_of(world, *extra):
    return rp.parse(["--preset", "main2026", "--out", str(world.tmp / "arrays"), *extra])


def run(world, args, t=0, **kw):
    path = rp.dp.PATHS[args.path]()
    d, out = rp.load_year(path.simulation_period(t)), rp.main_root(args) / str(path.years[t])
    return (*rp.run_main_year(d, path, t, out, args, **kw), out, path)


def test_one_cohort_with_dynamics_off_gives_the_static_model_exactly(world):
    """Same runs, array by array, and the same cost, poverty, Gini and account."""
    args = args_of(world, "--path", "single_cohort", "--rank", "person", "--masks", "full", "--K", "3",
                   "--factors", "1.0", "1.15")
    done, made, out, _ = run(world, args)
    assert done and made == rp.main_run_count(args)
    static = world.tmp / "static"
    for name in ("ev_occ_f100", "ev_occ_f115"):
        cfg = {**ev.SETTINGS[name], "K": 3}
        with pytest.MonkeyPatch.context() as mp:
            mp.setitem(ev.SETTINGS, name, cfg)
            ev.run_setting(name, root=static)
    got = rp.compare_static(out, static / "ev_occ_f100")
    assert got["runs_compared"] == 1 + 7 * 2 * 10 and max(got["max_abs_diff_gbp"].values()) < 1e-8
    occ, hi = ev.Setting("ev_occ_f100", static), ev.Setting("ev_occ_f115", static)
    z = np.load(out / "engine.npz")
    assert z["pay_change"] == pytest.approx(occ.pp["pay_change"], abs=1e-13) and z["pay_change"].any()
    cache: dict = {}
    for kappa in ev.KEPT.values():
        want = ev.evaluate(occ, (occ, hi), kept=kappa)
        res = rp.summarise_year(out, main={"dynamics": "off", "immediate_share": 0.0, "youth_share": 0.0,
                                           "kappa": kappa}, cache=cache)
        for k in ("cost_bn", "household_side_bn", "cost_after_public_pay_saving_bn", "pov_bhc_pp", "pov_ahc_pp",
                  "gini_change_pp"):
            assert res[k] == pytest.approx(want[k], rel=1e-9, abs=1e-9), k
        for k, v in want["account_bn"].items():
            k = {"uk_household_payout": "uk_household_dividends"}.get(k, k)
            if k != "lost_pay_share":
                assert res["account_bn"][k] == pytest.approx(v, rel=1e-9, abs=1e-12), k
    assert res["pov_bhc_pp"] != 0 and 0 < res["alpha"] < 1


def test_stop_anywhere_and_resume(world):
    args = args_of(world, "--K", "2")
    total = rp.main_run_count(args)
    done, made, out, path = run(world, args, max_runs=7)
    assert (done, made) == (False, 7) and not (out / "DONE").exists()
    # a half-written file from a kill, and a damaged one
    first = sorted((out / "f1.00").glob("*.npz"))[0]
    first.write_bytes(first.read_bytes()[:50])
    (out / "f1.00" / "s09_x.npz.part").write_bytes(b"x")
    done, made, *_ = run(world, args)
    assert done and made == total - 7 + 1
    assert rp.main_finished(out, args, path, 0) and run(world, args)[1] == 0
    (out / "f1.20" / "s01_flag_re.npz").unlink()  # lost after the year ended
    assert not rp.main_finished(out, args, path, 0)
    assert run(world, args)[:2] == (True, 1)


def test_arrays_from_other_settings_or_another_build_are_refused(world, monkeypatch):
    args = args_of(world, "--K", "2")
    *_, out, path = run(world, args)
    # another rule of survivor pay, public ratio, penalty or path goes to another directory
    others = {rp.main_root(args_of(world, *x.split())).name for x, _ in rp.MAIN_FAMILIES}
    assert len(others) == len(rp.MAIN_FAMILIES)
    changed = args_of(world, "--K", "2", "--factors", "1.0", "1.1")
    with pytest.raises(RuntimeError, match="other settings"):
        rp.main_finished(out, changed, path, 0)
    plan = json.loads((out / "plan.json").read_text())
    with pytest.raises(RuntimeError, match="other settings"):
        rp.main_prepare(out, {**plan, "args": {}}, {})
    with pytest.raises(RuntimeError, match="differ"):
        rp.main_prepare(out, plan, {"pay_change": np.zeros(N)})
    old_root = rp.main_root(args)
    monkeypatch.setattr(rp, "provenance", lambda: {**PROV, "data_build": "fake-build-bbbb2222"})
    assert rp.main_root(args) != old_root
    with pytest.raises(RuntimeError, match="another data build"):
        rp.main_finished(out, args, path, 0)
    (out / "plan.json").unlink()
    with pytest.raises(RuntimeError, match="without a plan.json"):
        rp.main_prepare(out, plan, {})


def test_every_row_is_scored_from_one_array_set(world):
    args = args_of(world, "--K", "3", "--path", "logistic", "--years", "2028")
    run(world, args, t=1)
    before = len(world.made)
    years = ms.score(rp.main_root(args), args, out=world.tmp / "res", boot=5)
    assert len(world.made) == before  # no new simulations
    rows = years["2028"]
    assert set(rows) == set(rp.MAIN_ROWS) and set(rows["main"]) == {"k1_net", "k1_displaced", "k0.3_net", "k0.3_displaced"}
    m = rows["main"]
    assert m["k1_displaced"]["cost_bn"] < m["k1_net"]["cost_bn"] < m["k0.3_net"]["cost_bn"]
    a = m["k1_net"]["account_bn"]
    assert m["k1_net"]["cost_bn"] == pytest.approx(m["k1_net"]["household_side_bn"] - a["corporation_tax"]
                                                   - a["public_employer_ni"])
    parts = dict(m["k1_net"]["diagnostics"]["cost_components_bn"])
    assert parts.pop("net_cost") == pytest.approx(sum(parts.values()))
    price = rows["price_pass_through_30pct"]["k1_net"]["account_bn"]
    assert price["profit"] == pytest.approx(a["profit"] * (1 - .3 / 4))
    saved = json.loads((world.tmp / "res" / f"{rp.main_family(args)}.json").read_text())
    assert saved["years"]["2028"].keys() == rows.keys() and "weight" not in json.dumps(saved["years"]["2028"]["youth_0"])
    assert ms.score(rp.main_root(args), args, out=world.tmp / "res", boot=5).keys() == {"2028"}


def test_plan_reports_account_and_coverage_without_simulations(world):
    args = args_of(world)
    p = rp.main_plan_year(rp.load_year(2027), rp.dp.linear_path(), 0, args)
    assert p["n_runs"] == 212 and not world.made and set(p["accounts"]) == {"k1_net", "k1_displaced", "k0.3_net",
                                                                            "k0.3_displaced"}
    text = rp.main_families_text(args)
    assert "212" in text and all(f in text for f, _ in rp.MAIN_FAMILIES) and all(r in text for r in rp.MAIN_ROWS)


def test_preset_settings_and_flags_it_does_not_read():
    a = rp.parse(["--preset", "main2026"])
    assert (a.path, a.years, a.factors, a.public_ratio, a.survivor_pay, a.pay_cap_path) == (
        "linear", [2027, 2028, 2029, 2030, 2031], [1.0, 1.2], 1.0, "occupation", "constant")
    s = rp.MAIN_SCORE
    assert (s["uk_share"], s["payout"], s["price_share"], s["uc_q"], s["jsa_takeup"], s["immediate_share"],
            s["youth_share"]) == (.25, .5, 0.0, .51, .6, .244, .25)
    assert rp.de.HazardDynamics(lambda b, m: {}).pay_factor(0) == .9
    from uk_ai_study.dynamics import spells
    assert spells.derived_inactive_share() == pytest.approx(.253, abs=5e-4)
    for bad in (["--closure", "c"], ["--immediate-share", "0.3"], ["--kappa", "0.3"], ["--takeup", "f"]):
        with pytest.raises(SystemExit):
            rp.parse(["--preset", "main2026", *bad])
    for needs in (["--max-runs", "3"], ["--public-ratio", "0"]):
        with pytest.raises(SystemExit):
            rp.parse(needs)
    with pytest.raises(ValueError, match="own arrays"):
        rp.main_score({"penalty": .2})


def test_old_mode_refuses_arrays_without_a_data_build(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "provenance", lambda: dict(PROV))
    with pytest.raises(RuntimeError, match="another data build"):
        rp.check_provenance({"args": {}}, tmp_path)
    rp.check_provenance({"provenance": dict(PROV)}, tmp_path)


def test_command_line_runs_plans_stops_resumes_and_scores(world, monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "run_path", rp)
    monkeypatch.setattr(ms, "OUT", world.tmp / "res")
    argv = ["--preset", "main2026", "--out", str(world.tmp / "arrays"), "--K", "2", "--years", "2027", "2028"]
    rp.main([*argv, "--plan"])
    assert not world.made and len(json.loads(next((world.tmp / "res").glob("*_plan.json")).read_text())["years"]) == 2
    n = rp.main_run_count(rp.parse(argv))
    rp.main([*argv, "--max-runs", str(n + 3)])  # stops inside the second year
    target = world.tmp / "res" / f"{rp.main_family(rp.parse(argv))}.json"
    assert len(world.made) == n + 3 and set(json.loads(target.read_text())["years"]) == {"2027"}
    rp.main(argv)
    assert len(world.made) == 2 * n and set(json.loads(target.read_text())["years"]) == {"2027", "2028"}
    rp.main(argv)
    rp.main([*argv, "--summarise"])
    assert len(world.made) == 2 * n and "already done" in capsys.readouterr().out
    assert "| 2028-29 | nothing |" in target.with_suffix(".md").read_text()


def test_a_scoring_error_does_not_stop_the_runs(world, monkeypatch):
    monkeypatch.setitem(sys.modules, "main_score", SimpleNamespace(score=lambda *a: 1 / 0, OUT=world.tmp))
    argv = ["--preset", "main2026", "--out", str(world.tmp / "arrays"), "--K", "2", "--years", "2027", "2028"]
    with pytest.raises(SystemExit, match="scoring failed"):
        rp.main(argv)
    assert len(world.made) == 2 * rp.main_run_count(rp.parse(argv))


def test_a_failed_gate_is_reported_in_its_row_only(world, monkeypatch):
    args = args_of(world, "--K", "2")
    *_, out, _ = run(world, args)
    real = rp.summarise_main_year

    def gate(d, changes=None, cache=None):
        if (changes or {}).get("uk_share") == 0.5:
            raise RuntimeError("G6: outside the run factors")
        return real(d, changes, cache)
    monkeypatch.setattr(ms.rp, "summarise_main_year", gate)
    res = ms.score_year(out, (1.0,), boot=5)
    assert res["uk_share_0.5"]["k1_net"]["failed"].startswith("G6") and "cost_bn" in res["youth_0.5"]["k1_net"]
