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


@pytest.mark.parametrize("basis", rp.mc.pni.BASES)
def test_one_cohort_with_dynamics_off_gives_the_static_model_exactly(world, basis):
    """Same runs, array by array, and the same cost, poverty, Gini and account."""
    args = args_of(world, "--path", "single_cohort", "--rank", "person", "--masks", "full", "--K", "3")
    done, made, out, _ = run(world, args)
    assert done and made == rp.main_run_count(args)
    static = world.tmp / "static"
    for name in ("src_f100", "src_f115"):
        assert ev.SETTINGS[name]["public_ratio"] == ev.PUBLIC_RATIO and ev.SETTINGS[name]["penalty"] == ev.PENALTY
        cfg = {**ev.SETTINGS[name], "K": 3}
        with pytest.MonkeyPatch.context() as mp:
            mp.setitem(ev.SETTINGS, name, cfg)
            ev.run_setting(name, root=static)
    got = rp.compare_static(out, static / "src_f100")
    assert got["runs_compared"] == 1 + 7 * 2 * 10 and max(got["max_abs_diff_gbp"].values()) < 1e-8
    occ, hi = ev.Setting("src_f100", static, basis), ev.Setting("src_f115", static, basis)
    z = np.load(out / "engine.npz")
    assert not z["pay_change"].any() and not occ.pp["pay_change"].any()
    cache: dict = {}
    for kappa in ev.KEPT.values():
        want = ev.evaluate(occ, (occ, hi), kept=kappa)
        res = rp.summarise_year(out, main={"dynamics": "off", "immediate_share": 0.0, "path": "single_cohort",
                                           "kappa": kappa, "ni_basis": basis}, cache=cache)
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
    (out / "f1.15" / "s01_flag_re.npz").unlink()  # lost after the year ended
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
        rp.main_prepare(out, plan, {"pay_change": np.ones(N)})
    old_root = rp.main_root(args)
    monkeypatch.setattr(rp, "provenance", lambda: {**PROV, "data_build": "fake-build-bbbb2222"})
    assert rp.main_root(args) != old_root
    with pytest.raises(RuntimeError, match="another data build"):
        rp.main_finished(out, args, path, 0)
    (out / "plan.json").unlink()
    with pytest.raises(RuntimeError, match="without a plan.json"):
        rp.main_prepare(out, plan, {})


def test_every_row_is_scored_from_one_array_set(world):
    args = args_of(world, "--K", "3", "--years", "2028")
    run(world, args, t=1)
    before = len(world.made)
    years = ms.score(rp.main_root(args), args, out=world.tmp / "res", boot=5)
    assert len(world.made) == before  # no new simulations
    assert set(years) == {"linear", "survey"}
    rows = years["linear"]["2028"]
    assert years["survey"]["2028"]["main"]["k1_net"]["displaced_to_date"] < rows["main"]["k1_net"]["displaced_to_date"]
    assert set(rows) == set(rp.MAIN_ROWS) and set(rows["main"]) == {"k1_net", "k1_displaced", "k0.3_net", "k0.3_displaced"}
    m = rows["main"]
    assert m["k1_displaced"]["cost_bn"] < m["k1_net"]["cost_bn"] < m["k0.3_net"]["cost_bn"]
    a = m["k1_net"]["account_bn"]
    assert m["k1_net"]["cost_bn"] == pytest.approx(m["k1_net"]["household_side_bn"] - a["corporation_tax"]
                                                   - a["public_employer_ni"])
    parts = dict(m["k1_net"]["diagnostics"]["cost_components_bn"])
    assert parts.pop("net_cost") == pytest.approx(sum(parts.values()))
    price = rows["price_pass_through_15pct"]["k1_net"]["account_bn"]
    assert price["profit"] == pytest.approx(a["profit"] * (1 - .15))
    saved = json.loads((world.tmp / "res" / f"{rp.main_family(args)}__linear.json").read_text())
    assert saved["years"]["2028"].keys() == rows.keys() and "weight" not in json.dumps(saved["years"]["2028"]["not_hired_two_thirds"])
    assert ms.score(rp.main_root(args), args, out=world.tmp / "res", boot=5)["survey"].keys() == {"2028"}


def test_plan_reports_account_and_coverage_without_simulations(world):
    args = args_of(world)
    p = rp.main_plan_year(rp.load_year(2027), rp.dp.linear_path(), 0, args)
    assert p["n_runs"] == 212 and not world.made and set(p["paths"]) == {"linear", "survey"}
    x = p["paths"]["linear"]
    assert set(x["gap_share"]["not_hired_two_thirds"]) == {"pair", "pairs3"} and x["g6_ok"] and set(x["accounts"]) == {"k1_net", "k1_displaced", "k0.3_net",
                                                                            "k0.3_displaced"}
    text = rp.main_families_text(args)
    assert "212" in text and all(f in text for f, _ in rp.MAIN_FAMILIES) and all(r in text for r in rp.MAIN_ROWS)


def test_preset_settings_and_flags_it_does_not_read():
    a = rp.parse(["--preset", "main2026"])
    assert (a.path, a.years, a.factors, a.public_ratio, a.survivor_pay) == (
        "linear", [2027, 2028, 2029, 2030, 2031], [1.0, 1.15], ev.PUBLIC_RATIO, "none")
    assert rp.main_penalty(a) == ev.PENALTY
    s = rp.MAIN_SCORE
    assert (s["uk_share"], s["payout"], s["price_share"], s["uc_q"], s["jsa_takeup"], s["immediate_share"],
            s["nonhire_share"], s["public_ratio"]) == (.25, .5, 0.0, ev.UC_Q, ev.JSA_TAKEUP, .244, 0.0, ev.PUBLIC_RATIO)
    st = rp.main_dynamics(s, rp.main_penalty(a)).year_states("all", 1)
    assert {x.pay_factor for x in st if x.end == "re" and x.months_out < 12} == {1 - ev.PENALTY}
    from uk_ai_study.dynamics import spells
    assert spells.derived_inactive_share() == pytest.approx(.253, abs=5e-4)
    for bad in (["--closure", "c"], ["--immediate-share", "0.3"], ["--kappa", "0.3"], ["--public-ratio", "0"], ["--takeup", "f"]):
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
    target = world.tmp / "res" / f"{rp.main_family(rp.parse(argv))}__linear.json"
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
    with pytest.raises(SystemExit) as e:
        rp.main(argv)
    assert e.value.code == 3
    assert len(world.made) == 2 * rp.main_run_count(rp.parse(argv))


def test_a_failed_gate_is_reported_in_its_row_only(world, monkeypatch):
    args = args_of(world, "--K", "2")
    *_, out, _ = run(world, args)
    real = rp.summarise_main_year

    def gate(d, changes=None, cache=None):
        if (changes or {}).get("uk_share") == 0.35:
            raise RuntimeError("G6: outside the run factors")
        return real(d, changes, cache)
    monkeypatch.setattr(ms.rp, "summarise_main_year", gate)
    res = ms.score_year(out, (1.0,), boot=5)
    assert res["uk_share_0.35"]["k1_net"]["failed"].startswith("G6") and "cost_bn" in res["not_hired_two_thirds"]["k1_net"]


# ------------------------------------------------------------------ what can share runs
def same_files(a, b, only=lambda name: True):
    names = sorted(p.relative_to(a) for p in a.glob("f*/s*.npz") if only(p.stem))
    assert names
    for n in names:
        x, y = np.load(a / n), np.load(b / n)
        assert all(np.array_equal(x[k], y[k]) for k in x.files), n
    return len(names)


def test_main_runs_do_not_depend_on_the_path_or_the_public_ratio(world, monkeypatch):
    """With no pay change for survivors, only who has no job in a run matters, not how likely that is."""
    a, b = args_of(world, "--K", "2", "--years", "2029"), args_of(world, "--K", "2", "--years", "2029", "--path", "survey")
    d = rp.load_year(2029)
    sa, sb = (rp.main_state(d, rp.dp.PATHS[x.path](), 2, x) for x in (a, b))
    assert all(np.array_equal(sa[k], sb[k]) for k in sa) and rp.main_root(a) == rp.main_root(b)
    assert rp.main_run_args(a, rp.dp.linear_path(), 2) == rp.main_run_args(b, rp.dp.survey_path(), 2)
    _, _, out, _ = run(world, a, t=2)
    c = rp.parse(["--preset", "main2026", "--out", str(world.tmp / "again"), "--K", "2", "--years", "2029", "--path",
                  "survey"])
    _, _, again, _ = run(world, c, t=2)
    assert same_files(out, again) == rp.main_run_count(a)
    # the household order is the same whatever the rate and the path
    for rate in (*rp.dp.survey_path().cumulative, *rp.dp.linear_path().cumulative):
        p = rp.main_inclusion(sa, "exposure", rate, ev.PUBLIC_RATIO)
        assert np.array_equal(rp.de.rank_by_probability(sa["hh_index"], sa["eligible"], p), sa["rank"])


@pytest.mark.parametrize("ratio", [0.0, 1.0])
def test_other_public_ratios_score_from_the_main_runs_exactly(world, monkeypatch, ratio):
    """The same results as runs whose household order was made for that ratio, when every mask is kept."""
    flags = ("--K", "3", "--masks", "full")  # three to a household, so nobody is left out
    _, _, out, _ = run(world, args_of(world, *flags))
    got = rp.summarise_year(out, main={"public_ratio": ratio})
    main = rp.summarise_year(out)
    monkeypatch.setattr(ev, "PUBLIC_RATIO", ratio)
    other = rp.parse(["--preset", "main2026", "--out", str(world.tmp / "own"), *flags])
    other.public_ratio = ratio
    _, _, own, _ = run(world, other)
    want = rp.summarise_year(own, main={"public_ratio": ratio})
    for k in ("cost_bn", "pov_bhc_pp", "pov_ahc_pp", "gini_change_pp", "cost_after_public_pay_saving_bn"):
        assert got[k] == pytest.approx(want[k], abs=1e-10), k
    assert got["cost_bn"] != pytest.approx(main["cost_bn"], rel=1e-6)
    assert (got["account_bn"]["public_displaced_m"] == 0) == (ratio == 0)


def test_another_penalty_copies_the_runs_without_re_employment_pay(world):
    main, low = args_of(world, "--K", "2"), args_of(world, "--K", "2", "--penalty", "0")
    _, _, out, _ = run(world, main)
    done, made, lout, _ = run(world, low)
    shared = rp.main_shared_count(low)
    assert done and made == rp.main_run_count(low) - shared and shared > 0
    assert len(json.loads((lout / "reused.json").read_text())) == shared
    fresh_args = rp.parse(["--preset", "main2026", "--out", str(world.tmp / "fresh"), "--K", "2", "--penalty", "0"])
    _, n, fresh, _ = run(world, fresh_args)
    assert n == rp.main_run_count(low) and same_files(fresh, lout) == n
    with pytest.raises(AssertionError):  # the others really differ
        same_files(out, lout, only=lambda s: s.endswith("_re") and not s.startswith("s00"))


def test_runs_are_not_copied_from_a_set_that_differs_in_anything_else(world):
    _, _, out, _ = run(world, args_of(world, "--K", "2"))
    plan = json.loads((out / "plan.json").read_text())
    low = args_of(world, "--K", "2", "--penalty", "0")
    for key, value in (("provenance", {**PROV, "policyengine_uk": "1"}), ("args", {**plan["args"], "jsa_weekly": {}})):
        (out / "plan.json").write_text(json.dumps({**plan, key: value}))
        _, made, lout, _ = run(world, low, max_runs=0)
        assert not list(lout.glob("f*/s*.npz"))
    (out / "plan.json").write_text(json.dumps(plan))
    (out / "engine.npz").unlink()
    run(world, low, max_runs=0)
    assert not list(lout.glob("f*/s*.npz"))


def test_pay_scenarios_keep_their_path_ratio_and_kappa(world):
    occ = args_of(world, "--K", "2", "--survivor-pay", "occupation", "--path", "survey")
    _, _, out, _ = run(world, occ)
    r = rp.summarise_year(out)
    assert r["settings"]["path"] == "survey" and np.load(out / "engine.npz")["pay_change"].any()
    for bad in ({"path": "linear"}, {"public_ratio": 1.0}):
        with pytest.raises(RuntimeError, match="another"):
            rp.summarise_year(out, main=bad)
    rho = args_of(world, "--K", "2", "--survivor-pay", "rho", "--kappa", "0.3")
    _, _, out, _ = run(world, rho)
    rp.summarise_year(out, main={"kappa": 0.3})
    with pytest.raises(RuntimeError, match="another kappa"):
        rp.summarise_year(out, main={"kappa": 1.0})


def test_results_are_scored_again_when_a_scoring_setting_changes(world, monkeypatch):
    args = args_of(world, "--K", "2", "--years", "2027")
    run(world, args)
    calls = []
    monkeypatch.setattr(ms, "score_year", lambda d, k, boot, path, cache: calls.append(path) or {"main": {}})
    root, res = rp.main_root(args), world.tmp / "res"
    ms.score(root, args, out=res)
    ms.score(root, args, out=res)
    assert calls == ["linear", "survey"]
    monkeypatch.setitem(rp.MAIN_SCORE, "jsa_takeup", 0.3)
    ms.score(root, args, out=res)
    assert len(calls) == 4


def test_a_year_stopped_before_scoring_is_scored_on_restart(world, monkeypatch):
    monkeypatch.setitem(sys.modules, "run_path", rp)
    monkeypatch.setattr(ms, "OUT", world.tmp / "res")
    args = args_of(world, "--K", "2", "--years", "2027")
    run(world, args)
    made = len(world.made)
    rp.main(["--preset", "main2026", "--out", str(world.tmp / "arrays"), "--K", "2", "--years", "2027"])
    assert len(world.made) == made and len(list((world.tmp / "res").glob("*.json"))) == 2


def test_run_script_syntax_and_dry_run():
    import subprocess

    script = str(ROOT / "analysis" / "dynamics" / "main_runs.sh")
    assert subprocess.run(["bash", "-n", script]).returncode == 0
    go = lambda *a: subprocess.run(["bash", script, "--dry-run", *a], capture_output=True, text=True)  # noqa: E731
    r = go("heavy.sh", "python", "some-branch", "--penalty", "0.145")
    runs = [x for x in r.stdout.splitlines() if "run_path.py" in x and not x.startswith("would")]
    assert r.returncode == 0 and len(runs) == 5 and r.stdout.count("would commit and push") == 5
    for y, line in zip(rp.MAIN_YEARS, runs):
        flags = line.split("run_path.py ")[1].split()
        a = rp.parse(flags)
        assert (a.preset, a.years, a.penalty) == ("main2026", [y], 0.145)
    assert len(go("heavy.sh", "python", "b").stdout.splitlines()) == 11
    assert go("heavy.sh", "python", "b", "--years", "2027").returncode == 2 and go("heavy.sh").returncode == 2


def test_ni_basis_is_a_scoring_setting(world):
    """Pay-period NI is the default; the annual charge stays available, and any other name is refused."""
    args = args_of(world, "--K", "2")
    *_, out, _ = run(world, args)
    made = len(world.made)
    new, per, old = (rp.summarise_year(out, main=m) for m in ({}, {"ni_basis": "period"}, {"ni_basis": "annual"}))
    assert new["cost_bn"] == per["cost_bn"] < old["cost_bn"] and len(world.made) == made
    assert new["account_bn"]["labour_cost_displaced_to_date"] == old["account_bn"]["labour_cost_displaced_to_date"]
    with pytest.raises(ValueError, match="NI basis"):
        rp.summarise_year(out, main={"ni_basis": "monthly"})
