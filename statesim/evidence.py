"""Evidence-based settings for the paper (author's choices, 18 and 20 December 2026).

Adds to the round-4 engine without changing its defaults (the dynamics branches
import ``engine``, ``results`` and ``run.outcomes``):

- all employees can be displaced; a public-sector employee's odds are
  ``public_ratio`` times those of a private employee in the same occupation;
- survivors' pay does not change; a scenario moves it by occupation, summing to
  zero over private survivors (``pay_pattern``). No National Living Wage floor is applied: on the hours in
  the data 30 per cent of private employees are paid below it, far too many to
  be real, so hourly pay cannot identify who is protected;
- new-style JSA has its own take-up, as a state dimension (claim or not), at
  the 2027-28 rates DWP proposed on 11 November 2026;
- firms keep a share ``kept`` of the labour cost they save (1: AI is free;
  0.3: AI costs 70 per cent of it); saved public pay is reported separately and
  employer NI on public pay, which government pays to itself, is netted out;
- people out of work part of the year pay National Insurance on each month's
  pay, not on annual pay (``statesim/ni.py``; ``ni_basis="annual"`` gives the
  model's own annual charge).

Usage: python -m statesim.evidence run SETTING [...]
       python -m statesim.evidence score OUT.json
       python -m statesim.evidence ni-basis OUT.json   (annual against pay-period NI)
"""
from __future__ import annotations

import copy
import gc
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis"))

from statesim import engine, ni, results  # noqa: E402
from statesim.run import OUT_ROOT, outcomes  # noqa: E402
from uk_ai_study import shocks  # noqa: E402

#: UK private employees are twice as likely as public ones to become unemployed,
#: given occupation, age, gender, education and region (Fontaine et al. 2019, IZA
#: DP 12579, section 5.1 and figure 5; LFS 2003-2018). 0 and 1 are shown.
PUBLIC_RATIO = 0.5
#: IFS Green Budget 2025, chapter 8, table 8.4: 90,000 claimants of new-style JSA
#: or ESA among 440,000 people eligible on contributions. IFS expects the true
#: rate to be higher. No official estimate exists. 0 and 1 are shown as limits.
JSA_TAKEUP = 0.21
#: scenario: DWP's 2015/16 take-up estimate for income-based JSA, an analogue
JSA_TAKEUP_HIGH = 0.56
#: share of displaced people's newly entitled families claiming UC beyond those the
#: survey already flags (0.517), so that 72 per cent claim (DWP take-up, FYE 2025)
UC_TAKEUP, UC_FLAGGED = 0.72, 0.517
UC_Q = (UC_TAKEUP - UC_FLAGGED) / (1 - UC_FLAGGED)
#: pay cut on re-employment, first year (Upward and Wright 2019, table 7)
PENALTY = 0.106
#: scenarios only: Humlum and Vestergaard (2025) rule out average earnings effects
#: above 2 per cent. How a change would spread across occupations has no source.
PAY_CAP = 0.02
#: the main case of 18 December 2026, kept for the step table
DEC18 = {"public_ratio": 1.0, "jsa_q": 0.60, "q": engine.TAKEUP_Q}
#: UK households' share of dividends paid: 0.12 is what individuals hold directly
#: of UK quoted shares (ONS, Ownership of UK quoted shares 2024); 0.35 is household
#: over household plus overseas dividend receipts, 2023-25 (ONS QYNH, C3ZT)
UK_SHARE_RANGE = (0.12, 0.35)
KEPT = {"ai_free": 1.0, "ai_costs_70pct": 0.3}
JSA_WEEKLY = {"25plus": 98.90, "under25": 78.30}
JSA_PENSION_DISREGARD = 50.0  # a week; JSA Regulations 2013 (SI 2013/378), reg. 51

_BASE = {"spells": [3, 6, 9, 12], "modes": ["flag", "claim"], "penalty": engine.REEMPLOYMENT_PENALTY}
SETTINGS = {
    "ev_occ_f100": {**_BASE, "K": 4, "pay": {"kind": "occupation", "cap": PAY_CAP}, "dividend_factor": 1.0},
    "ev_occ_f115": {**_BASE, "K": 4, "pay": {"kind": "occupation", "cap": PAY_CAP}, "dividend_factor": 1.15,
                    "jsa_runs": False},
    "ev_flat0": {**_BASE, "K": 3, "pay": {"kind": "flat", "rate": 0.0}, "dividend_factor": 1.0},
    "ev_up26": {**_BASE, "K": 3, "pay": {"kind": "flat", "rate": 0.026}, "dividend_factor": 1.0},
    "ev_down26": {**_BASE, "K": 3, "pay": {"kind": "flat", "rate": -0.026}, "dividend_factor": 1.0},
    "ev_down5": {**_BASE, "K": 3, "pay": {"kind": "flat", "rate": -0.05}, "dividend_factor": 1.0},
    # issue #54: the main case plus a cut to self-employment income (K = 3, so it
    # is compared with the main case at the same coverage, rule_exposure_K3)
    "ev_selfemp": {**_BASE, "K": 3, "pay": {"kind": "occupation", "cap": PAY_CAP}, "dividend_factor": 1.0,
                   "self_employed_cut": "same_share"},
}
# the main case of 20 December 2026 and its scenarios; the ev_ settings above
# are kept for the step table
_SRC = {**_BASE, "penalty": PENALTY, "public_ratio": PUBLIC_RATIO}
_FLAT = {"kind": "flat", "rate": 0.0}
SETTINGS.update({
    "src_f100": {**_SRC, "K": 4, "pay": _FLAT, "dividend_factor": 1.0},
    "src_f115": {**_SRC, "K": 4, "pay": _FLAT, "dividend_factor": 1.15, "jsa_runs": False},
    "src_occ": {**_SRC, "K": 3, "pay": {"kind": "occupation", "cap": PAY_CAP}, "dividend_factor": 1.0},
    "src_pen145": {**_SRC, "K": 3, "pay": _FLAT, "dividend_factor": 1.0, "penalty": 0.145},
    "src_pen0": {**_SRC, "K": 3, "pay": _FLAT, "dividend_factor": 1.0, "penalty": 0.0},
    "src_up2": {**_SRC, "K": 3, "pay": {"kind": "flat", "rate": PAY_CAP}, "dividend_factor": 1.0},
    "src_down2": {**_SRC, "K": 3, "pay": {"kind": "flat", "rate": -PAY_CAP}, "dividend_factor": 1.0},
    "src_selfemp": {**_SRC, "K": 3, "pay": _FLAT, "dividend_factor": 1.0, "self_employed_cut": "same_share"},
})


# ---------------------------------------------------------------- who loses a job
def probabilities(st, rule: str = "exposure", public_ratio: float = PUBLIC_RATIO) -> np.ndarray:
    """Displacement probabilities over all employees; quota 7% of employees."""
    pp, w, g = st.pp, st.pp["weight"], st.pp["group"]
    public = pp["sector"] == "PUBLIC"
    el = pp["eligible"].astype(bool) & ~(public & (public_ratio == 0))
    m = np.where(public, public_ratio, 1.0)
    quota = results.RATE * float(w[st.employed].sum())
    expo = st.exposure - st.exposure[st.employed].min()
    earn, p = pp["earnings"], np.zeros(len(w))
    young = np.where(pp["age"] < 25, results.JUNIOR_MULT, 1.0)
    if rule in ("exposure", "junior", "uniform"):
        e = np.ones_like(expo) if rule == "uniform" else expo
        raw = {k: float((w * e * m)[el & (g == k)].sum()) for k in np.unique(g[el])}
        scale = quota / sum(raw.values())
        tilt = m * (young if rule == "junior" else 1.0)
        for k, r in raw.items():
            i = np.flatnonzero(el & (g == k))
            if r > 0:
                p[i] = shocks.prescribed_inclusion_probabilities(w[i], r * scale, tilt[i])
        return p
    if rule == "compression":
        med = results._weighted_quantile(st.exposure[el], w[el], 0.5)
        top = results._weighted_quantile(earn[el], w[el], 2 / 3)
        tilt = np.where((st.exposure > med) & (earn >= top), results.COMPRESSION_MULT, 1.0)
    elif rule == "top_loaded":
        med = results._weighted_quantile(earn[el], w[el], 0.5)
        tilt = np.where(expo > 0, expo, 1e-9) * young * np.where(
            earn >= med, results.HIGH_WAGE_MULT, results.LOW_WAGE_MULT)
    else:
        raise ValueError(rule)
    i = np.flatnonzero(el)
    p[i] = shocks.prescribed_inclusion_probabilities(w[i], quota, (tilt * m)[i])
    return p


# ---------------------------------------------------------------- survivors' pay
def pay_pattern(weight, earnings, p, exposure, theta, group, paid, cap=PAY_CAP) -> np.ndarray:
    """Proportional pay change of each survivor, by occupation.

    change = c * s * (theta - theta_bar): ``s`` is exposure shifted to start at
    zero, so unexposed jobs do not move; ``theta`` is complementarity.
    ``theta_bar`` makes the changes sum to zero over the expected wage bill of
    the ``paid`` survivors and ``c`` sets the largest occupation-group change to
    ``cap``.
    """
    paid = np.asarray(paid, bool)
    bill = weight * (1 - p) * earnings * paid
    s = np.where(paid, np.clip(exposure, 0, None), 0.0)
    if not (s * bill).any():
        return np.zeros_like(earnings)
    raw = s * (theta - (s * theta * bill).sum() / (s * bill).sum())
    groups = [g for g in (group == k for k in np.unique(group[paid])) if bill[g].sum() > 0]
    top = max(abs(float((raw * bill)[g].sum() / bill[g].sum())) for g in groups)
    return cap * raw / top if top > 1e-12 else np.zeros_like(raw)


def self_employed_cut(se, employed, exposure, weight, share) -> np.ndarray:
    """Share of each person's self-employment income removed (issue #54).

    Only people with self-employment income and no employee pay are cut, so no
    one is shocked twice. The cut is proportional to occupational exposure,
    shifted as in the job-loss rule so the least-exposed group is not cut, and
    scaled so the cut removes ``share`` of their total self-employment income:
    the same share of income as the main case removes from private employees.
    """
    target = (se > 0) & ~employed
    g = np.maximum(exposure - exposure[employed].min(), 0.0)
    base = float((weight * g * se)[target].sum())
    k = share * float((weight * se)[target].sum()) / base if base > 0 else 0.0
    cut = np.where(target, k * g, 0.0)
    if (cut > 1).any():
        raise ValueError("self-employment cut above 100 per cent for some people")
    return cut


def jsa_weekly(age, qualifies, pension_income) -> np.ndarray:
    """Weekly new-style JSA after the occupational-pension deduction."""
    rate = np.where(np.asarray(age) >= 25, JSA_WEEKLY["25plus"], JSA_WEEKLY["under25"])
    cut = np.clip(np.asarray(pension_income) / 52 - JSA_PENSION_DISREGARD, 0, None)
    return np.where(qualifies, np.clip(rate - cut, 0, None), 0.0)


# ---------------------------------------------------------------- public accounts
def account(st, p, spells=None, kept: float = 1.0, uk_share: float = engine.UK_SHARE) -> dict:
    """Closed account for private employers; public pay saved, separately (£)."""
    spells = spells or engine.SPELL_WEIGHTS
    pp, w, e = st.pp, st.pp["weight"], st.pp["earnings"]
    public = pp["sector"] == "PUBLIC"
    private = pp["eligible"].astype(bool) & ~public
    pen = st.cfg["penalty"]
    lost = engine.lost_pay_share(spells, pen)
    if (getattr(st, "account_ni_basis", None) or st.ni_basis) == "period":  # what employers stop paying is what the Exchequer loses
        ni_lost = sum(ws * ni.employer_saving(e, (1 - pen) * e, int(s), pp["age"], st.ni_rates) for s, ws in spells.items())
        ni_public = ni_lost
    else:  # the paper before 27 December 2026
        ni_lost = lost * pp["employer_ni"]
        ni_public = sum(ws * np.minimum(pp["employer_ni"], engine.EMPLOYER_NI_MARGINAL * e * engine.lost_pay_share({s: 1.0}, pen))
                        for s, ws in spells.items())
    saved = float((w * p * (lost * (e + pp["employer_pension"]) + ni_lost))[private].sum())
    paid = float((w * (1 - p) * pp["pay_change"] * e * (1 + engine.EMPLOYER_NI_MARGINAL))[private].sum())
    acc = engine.closed_account(kept * saved, paid, uk_share=uk_share)
    div = float((w * pp["dividends"]).sum())
    acc.update(labour_cost_saved=saved, survivor_pay_change=paid, lost_pay_share=lost,
               dividend_factor=1 + acc["uk_household_payout"] / div,
               public_employer_ni=float((w * p * ni_public)[public].sum()),
               private_employer_ni_saved=float((w * p * ni_lost)[private].sum()),
               public_pay_saved=kept * float((w * p * lost * e)[public].sum()),
               public_pension_saved=kept * float((w * p * lost * pp["employer_pension"])[public].sum()),
               public_displaced_m=float((w * p)[public].sum() / 1e6))
    return acc


# ---------------------------------------------------------------- outcomes
class Setting(results.Setting):
    """Saved runs; the nobody-displaced state is stored once (``s00_all``)."""

    def __init__(self, name, root=OUT_ROOT, ni_basis: str = "period"):
        super().__init__(name, root)
        assert ni_basis in ni.BASES, ni_basis
        self.ni_basis, self._gaps = ni_basis, {}

    @property
    def ni_rates(self) -> ni.Rates:
        from uk_ai_study.data import PERIOD
        return ni.rates(PERIOD)

    def ni_gap(self, b: int, s: int) -> tuple:
        """Household (employee, employer) NI the annual charge leaves out in state b, spell s."""
        if (b, s) not in self._gaps:
            pp, m = self.pp, engine.state_mask(self.pp["rank"], b, self.cfg["K"])
            parts = ni.gap((1 - self.cfg["penalty"]) * pp["earnings"], s, pp["age"], self.ni_rates)
            self._gaps[b, s] = tuple(np.bincount(pp["hh_index"], weights=np.where(m, g, 0.0), minlength=self.n_hh) for g in parts)
        return self._gaps[b, s]

    def run(self, key):
        if key.startswith("s00"):
            key = "s00_all"
        return super().run(key)


def household(st, b: int, m: str, s: int, jsa: bool) -> dict:
    """Outcome of state b, UC mode m, spell s, with or without a JSA claim."""
    if b == 0:
        t, hbai, gov = st.run("s00_all"), None, None
    elif s == 0:
        t, hbai, gov = st.run(f"s{b:02d}_{m}_re"), None, None
    else:
        t = st.run(f"s{b:02d}_{m}_{'tax' if jsa else 'taxnj'}{s}")
        ben = lambda k: st.run(f"s{b:02d}_{m}_{k}")["household_benefits"]  # noqa: E731
        mix = engine.benefit_mix(s, ben("out_jsa" if jsa else "out"), ben("out"), ben("re"))
        ee, er = st.ni_gap(b, s) if st.ni_basis == "period" else (0.0, 0.0)
        gov = t["gov_balance"] + t["household_benefits"] - mix + ee + er
        hbai = np.maximum(0, t["hbai_household_net_income"] - t["household_benefits"] + mix - ee)
    h0, ha = t["hbai_household_net_income"], t["hbai_household_net_income_ahc"]
    hbai, gov = h0 if hbai is None else hbai, t["gov_balance"] if gov is None else gov
    fac = np.divide(t["equiv_hbai_household_net_income"], h0, out=np.zeros_like(h0), where=h0 > 0)
    fac_a = np.divide(t["equiv_hbai_household_net_income_ahc"], ha, out=fac.copy(), where=ha > 0)
    return {"gov": gov, "eq": hbai * fac, "eqa": (hbai - (h0 - ha)) * fac_a,
            "thr": t["poverty_threshold_bhc"], "thra": t["poverty_threshold_ahc"]}


def combos(st, p, spells, q, jsa_q, pair=None, alpha=0.0):
    """Yield (household weight, outcome) over state x UC mode x JSA claim x spell.

    ``pair`` = settings at dividend factors 1.00 and 1.15; ``alpha`` times their
    difference is added, so a setting run at factor 1 can borrow the response.
    The response is taken without a JSA claim: dividends do not affect JSA.
    """
    pp = st.pp
    probs = engine.state_probabilities(p, pp["hh_index"], pp["rank"], st.K, st.n_hh)
    for b in range(2 ** st.K):
        dims = [("flag", False, 12, 1.0)] if b == 0 else [
            (m, j, int(s), mw * jw * ws)
            for m, mw in (("flag", 1 - q), ("claim", q))
            for j, jw in ((False, 1 - jsa_q), (True, jsa_q))
            for s, ws in spells.items() if mw * jw * ws > 0]
        for m, j, s, weight in dims:
            o = household(st, b, m, s, j)
            if pair is not None and alpha:
                lo, hi = (household(x, b, m, s, False) for x in pair)
                o = {k: o[k] + alpha * (hi[k] - lo[k]) for k in o}
            yield probs[b] * weight, o


def evaluate(st, pair, rule="exposure", public_ratio=PUBLIC_RATIO, spells=None, q=UC_Q,
             jsa_q=JSA_TAKEUP, kept=1.0, mult=None, uk_share=engine.UK_SHARE) -> dict:
    """Headline cost = taxes and benefits, less corporation tax on profit, less
    employer NI government pays itself. Saved public pay is a separate line."""
    spells = spells or engine.SPELL_WEIGHTS
    p = probabilities(st, rule, public_ratio)
    acc = account(st, p, spells, kept, uk_share)
    alpha = (acc["dividend_factor"] - 1) / (pair[1].cfg["dividend_factor"] - 1)
    res = results.summarise(st, combos(st, p, spells, q, jsa_q, pair, alpha), mult)
    res["household_side_bn"] = res["cost_bn"]
    res["cost_bn"] -= (acc["corporation_tax"] + acc["public_employer_ni"]) / 1e9
    res["cost_after_public_pay_saving_bn"] = res["cost_bn"] - acc["public_pay_saved"] / 1e9
    plain = ("lost_pay_share", "dividend_factor", "public_displaced_m")
    res["account_bn"] = {k: v if k in plain else v / 1e9 for k, v in acc.items()}
    res["expected_displaced_m"] = float(p @ st.pp["weight"] / 1e6)
    res["coverage_gap_m"] = engine.coverage_gap(p, st.pp["weight"], st.pp["rank"], st.K) / 1e6
    return res


TAXES = ("income_tax", "national_insurance", "ni_employer")


def job_loss_parts(st, p, spells=None) -> dict:
    """Expected household taxes, benefits and balance when jobs are lost (£ per household)."""
    spells = spells or engine.SPELL_WEIGHTS
    probs = engine.state_probabilities(p, st.pp["hh_index"], st.pp["rank"], st.K, st.n_hh)
    s00 = st.run("s00_all")
    out = {k: probs[0] * s00[k] for k in TAXES + ("household_benefits", "gov_balance")}
    ben = lambda b, m, k: st.run(f"s{b:02d}_{m}_{k}")["household_benefits"]  # noqa: E731
    for b in range(1, 2 ** st.K):
        for m, mw in (("flag", 1 - UC_Q), ("claim", UC_Q)):
            for jsa, jw in ((False, 1 - JSA_TAKEUP), (True, JSA_TAKEUP)):
                for s, ws in spells.items():
                    k = probs[b] * mw * jw * ws
                    t = st.run(f"s{b:02d}_{m}_re" if s == 0 else f"s{b:02d}_{m}_{'tax' if jsa else 'taxnj'}{s}")
                    mix = t["household_benefits"] if s == 0 else engine.benefit_mix(
                        s, ben(b, m, "out_jsa" if jsa else "out"), ben(b, m, "out"), ben(b, m, "re"))
                    ee, er = st.ni_gap(b, s) if s and st.ni_basis == "period" else (0.0, 0.0)
                    out["income_tax"] = out["income_tax"] + k * t["income_tax"]
                    out["national_insurance"] = out["national_insurance"] + k * (t["national_insurance"] + ee)
                    out["ni_employer"] = out["ni_employer"] + k * (t["ni_employer"] + er)
                    out["household_benefits"] = out["household_benefits"] + k * mix
                    out["gov_balance"] = out["gov_balance"] + k * (t["gov_balance"] + t["household_benefits"] - mix + ee + er)
    return out


def ni_basis_table(root: Path) -> dict:  # pragma: no cover - needs the runs
    """The main case with NI on annual pay, then by pay period, one change at a time."""
    out = {}
    for label, basis, acc in (("annual", "annual", "annual"), ("period_account_annual", "period", "annual"),
                              ("period", "period", "period")):
        st, hi = Setting("src_f100", root, basis), Setting("src_f115", root, basis)
        st.account_ni_basis = acc
        out[label] = {k: evaluate(st, (st, hi), kept=v) for k, v in KEPT.items()}
        out[label]["stress_12m"] = evaluate(st, (st, hi), spells={12: 1.0})
    return out


def check_employer_ni(st) -> dict:  # pragma: no cover - needs the runs
    """Employer NI the account says stops being paid, against the scored change (£bn)."""
    p = np.where(st.pp["rank"] < st.K, probabilities(st), 0.0)
    acc = account(st, p)
    a = (acc["private_employer_ni_saved"] + acc["public_employer_ni"]) / 1e9
    b = float(st.base["hh_w"] @ (st.base["ni_employer"] - job_loss_parts(st, p)["ni_employer"])) / 1e9
    assert abs(a / b - 1) < 0.005, (a, b)
    return {"account_bn": a, "scored_bn": b}


def occupation_table(st, p) -> list[dict]:
    pp, w, e = st.pp, st.pp["weight"], st.pp["earnings"]
    emp, private = st.employed, st.employed & (pp["sector"] != "PUBLIC")
    out = []
    for k in np.unique(pp["group"][emp]):
        a, b = emp & (pp["group"] == k), private & (pp["group"] == k)
        bill = (w * (1 - p) * e)[b]
        out.append({"group": int(k), "job_loss_pct": float(100 * np.average(p[a], weights=w[a])),
                    "private_survivor_pay_pct": float(100 * np.average(pp["pay_change"][b], weights=bill))})
    return out


# ---------------------------------------------------------------- simulations
def run_setting(name: str, only: list[str] | None = None, root: Path = OUT_ROOT) -> None:  # pragma: no cover
    import displaced_takeup_runs as tk
    from policyengine_uk import CountryTaxBenefitSystem
    from uk_ai_study.data import PERIOD, microsimulation
    from uk_ai_study.runner import build_person_table

    cfg, out = SETTINGS[name], root / name
    if (out / "DONE").exists():
        print(f"[{name}] already done", flush=True)
        return
    out.mkdir(parents=True, exist_ok=True)
    stored = out / "config.json"
    if stored.exists() and json.loads(stored.read_text()) != cfg:
        raise SystemExit(f"{out} holds runs made with a different configuration")
    stored.write_text(json.dumps(cfg, indent=2))
    sim = microsimulation()
    persons = build_person_table(sim, PERIOD)
    c = lambda v, m="person": sim.calculate(v, period=PERIOD, map_to=m).values  # noqa: E731
    hh_ids = c("household_id", "household")
    pos = {h: i for i, h in enumerate(hh_ids)}
    hh_index = np.array([pos[h] for h in c("person_household_id")])
    n_hh = len(hh_ids)
    person_bu, bu_id = c("person_benunit_id"), c("benunit_id", "benunit")
    flags = np.asarray(c("would_claim_uc", "benunit"), bool)
    jsa0 = np.asarray(c("jsa_contrib_reported"), float)
    arrays = {v: c(v) for v in list(shocks.TRANSITION_ZEROED_VARIABLES) + ["employment_status"]}
    employed, weight, _, group = shocks._employee_groups(persons)
    sector = np.asarray(c("employment_sector")).astype(str)
    age, earnings = persons["age"].to_numpy(float), persons["employment_income"].to_numpy(float)
    rank = engine.within_household_rank(hh_index, employed)
    par = CountryTaxBenefitSystem().parameters(f"{PERIOD}-06-01").gov
    lel = float(par.hmrc.national_insurance.class_1.thresholds.lower_earnings_limit)
    weekly = jsa_weekly(age, tk.jsa_eligible(age, earnings, employed, lel), np.asarray(c("private_pension_income"), float))
    pp = dict(hh_index=hh_index, rank=rank, eligible=employed, weight=weight, group=group, age=age, sector=sector,
              earnings=earnings, complementarity=persons["complementarity"].to_numpy(float),
              dividends=persons["dividend_income"].to_numpy(float), employer_ni=np.asarray(c("ni_employer"), float),
              employer_pension=np.asarray(c("employer_pension_contributions"), float))

    class Table:
        pass
    t = Table()
    t.pp, t.exposure, t.employed = pp, persons["exposure"].to_numpy(float), employed
    private = employed & (sector != "PUBLIC")
    if cfg["pay"]["kind"] == "occupation":
        change = pay_pattern(weight, earnings, probabilities(t, public_ratio=cfg.get("public_ratio", 1.0)), t.exposure - t.exposure[employed].min(),
                             pp["complementarity"], group, private, cfg["pay"]["cap"])
    else:
        change = np.where(private, cfg["pay"]["rate"], 0.0)
    pp["pay_change"] = change
    se = np.asarray(c("self_employment_income"), float)
    se_new = None
    if cfg.get("self_employed_cut"):
        p = probabilities(t, public_ratio=cfg.get("public_ratio", 1.0))
        lost = engine.lost_pay_share(engine.SPELL_WEIGHTS, cfg["penalty"])
        share = lost * float((weight * p * earnings)[private].sum()) / float((weight * earnings)[private].sum())
        pp["se_income"], pp["se_cut"] = se, self_employed_cut(se, employed, t.exposure, weight, share)
        se_new = se * (1 - pp["se_cut"])
    np.savez_compressed(out / "persons.npz", **pp)
    np.save(out / "exposure.npy", t.exposure)
    np.save(out / "employed.npy", employed)
    np.savez_compressed(out / "baseline_flag.npz", hh_w=c("household_weight", "household"),
                        hh_n=c("household_count_people", "household"), **outcomes(sim, hh_index, n_hh, PERIOD))

    survivor_pay, f, pen = earnings * (1 + change), cfg["dividend_factor"], cfg["penalty"]
    jobs = [(0, "flag", "all", None, 0)]
    for b in range(1, 2 ** cfg["K"]):
        for m in cfg["modes"]:
            jobs += [(b, m, "re", 0, 0), (b, m, "out", None, 0)]
            jobs += [(b, m, f"taxnj{s}", s, 0) for s in cfg["spells"]]
            if cfg.get("jsa_runs", True):
                jobs += [(b, m, "out_jsa", None, 12)] + [(b, m, f"tax{s}", s, min(s, 6)) for s in cfg["spells"]]
    for b, m, kind, s, months in jobs:
        key = "s00_all" if b == 0 else f"s{b:02d}_{m}_{kind}"
        if (out / f"{key}.npz").exists() or (only and key not in only):
            continue
        t0 = time.time()
        mask = engine.state_mask(rank, b, cfg["K"])
        work = 0.0 if s is None else (12 - s) / 12
        tab = persons.copy()
        tab["employment_income"] = np.where(mask, work * (1 - pen) * earnings, survivor_pay)
        tab["dividend_income"] = pp["dividends"] * f
        tab["displaced"] = mask & (work == 0)
        new = shocks.build_shocked_simulation(None, tab, PERIOD, base_arrays=arrays)
        if se_new is not None:
            new.set_input("self_employment_income", PERIOD, se_new)
        if 0 < work < 1:
            for v in shocks.TRANSITION_ZEROED_VARIABLES:
                vals = np.asarray(arrays[v], float).copy()
                vals[mask] *= work
                new.set_input(v, PERIOD, vals)
        if m == "claim":
            tk._set_checked(new, "would_claim_uc", flags | np.isin(bu_id, np.unique(person_bu[mask])))
        if months:
            new.set_input("jsa_contrib_reported", PERIOD, np.where(mask, weekly * 52 * months / 12, jsa0))
        tmp = out / f".{key}.npz"
        np.savez_compressed(tmp, **outcomes(new, hh_index, n_hh, PERIOD))
        tmp.rename(out / f"{key}.npz")
        del new, tab
        gc.collect()
        print(f"[{name}] {key} {time.time() - t0:.1f}s", flush=True)
    if not only:
        (out / "DONE").write_text(time.strftime("%F %T"))


def score(path: str, root: Path = OUT_ROOT, ni_basis: str = "period") -> None:  # pragma: no cover - needs the runs
    main = Setting("src_f100", root, ni_basis)
    pair = (main, Setting("src_f115", root, ni_basis))
    res = {"occupations": occupation_table(main, probabilities(main))}
    have = {n: Setting(n, root, ni_basis) for n in SETTINGS if n not in ("src_f100", "src_f115") and (root / n / "DONE").exists()}
    # one change at a time, from the first specification to the main case; every
    # value moves once, straight to its final setting
    kw = {**DEC18, "public_ratio": 0.0, "jsa_q": 1.0, "uk_share": engine.ROUND4_UK_SHARE}
    steps = [("initial", "ev_up26", dict(kw)), ("pay_unchanged", "ev_flat0", dict(kw))]
    for name, key, value in [("public_half", "public_ratio", PUBLIC_RATIO), ("jsa_21pct", "jsa_q", JSA_TAKEUP),
                             ("uc_72pct", "q", UC_Q), ("uk_share_025", "uk_share", engine.UK_SHARE)]:
        kw[key] = value
        steps.append((name, "ev_flat0", dict(kw)))
    if {"ev_occ_f100", "ev_occ_f115"} <= set(have):
        before = (have["ev_occ_f100"], have["ev_occ_f115"])
        res["steps"] = {k: evaluate(have[n], before, **kw) for k, n, kw in steps if n in have}
    else:
        res["steps"] = {}
    res["steps"]["pay_on_return"] = evaluate(main, pair)
    res["steps"]["ai_costs_70pct"] = evaluate(main, pair, kept=0.3)
    for label, kept in KEPT.items():
        r = res[label] = {}
        ev = lambda st=main, **k: evaluate(st, pair, kept=kept, **k)  # noqa: E731,B023
        for rule in results.RULES:
            r[f"rule_{rule}"] = ev(rule=rule)
        for x in (0.0, 1.0):
            r[f"public_ratio_{x:g}"] = ev(public_ratio=x)
        for x in (0.0, JSA_TAKEUP_HIGH, 1.0):
            r[f"jsa_takeup_{x:g}"] = ev(jsa_q=x)
        for x in UK_SHARE_RANGE:
            r[f"uk_share_{x:g}"] = ev(uk_share=x)
        for lab, x in (("flags", 0.0), ("survey_77pct", engine.TAKEUP_Q), ("full", 1.0)):
            r[f"uc_{lab}"] = ev(q=x)
        r["stress_12m"] = ev(spells={12: 1.0})
        # the survivor-pay settings cover three displaced people per household;
        # compare them with the main case cut to the same coverage
        small = copy.copy(main)
        small.K = 3
        r["rule_exposure_K3"] = ev(small)
        for nm, st in have.items():
            if not nm.startswith("src_"):
                continue
            r[nm] = ev(st)
            if "se_cut" in st.pp:
                w, se, cut = st.pp["weight"], st.pp["se_income"], st.pp["se_cut"]
                r[nm].update(self_employment_removed_bn=float((w * se * cut).sum() / 1e9),
                             self_employment_cut_share=float((w * se * cut).sum() / (w * se)[cut > 0].sum()),
                             self_employed_cut_m=float(w[cut > 0].sum() / 1e6))
    from uk_ai_study.checkpoint import certified_data_build_id, code_fingerprint
    res["_metadata"] = {"certified_data_build_id": certified_data_build_id(),
                        "code_fingerprint": code_fingerprint(Path(__file__)), "ni_basis": ni_basis,
                        "settings": {n: SETTINGS[n] for n in SETTINGS if (root / n / "DONE").exists()}}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(res, indent=2))
    print("wrote", path)


if __name__ == "__main__":  # pragma: no cover
    if sys.argv[1] == "run":
        for n in sys.argv[2:]:
            run_setting(n)
    elif sys.argv[1] == "ni-basis":
        table = ni_basis_table(OUT_ROOT)
        table["employer_ni_check"] = check_employer_ni(Setting("src_f100"))
        Path(sys.argv[2]).write_text(json.dumps(table, indent=2))
    else:
        score(sys.argv[2])
