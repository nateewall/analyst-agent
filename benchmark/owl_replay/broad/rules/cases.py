"""Case setup, case loading and scenario inputs for the broad run (copy of rules_hsa/cases.py, extended).

Setup(case_id) builds the OwlCore, settles the optimized plan exactly as the single run does
(OwlCore.settle on the base scenario), solves the base plan (zero conversions pinned in every
year) and exposes both plans' strategies and solved Owl plans. Unchanged from rules_hsa except:

- cases load by id from vcases.CASES, from the two HSA test cases below (built with
  vcases.with_body on demo), or from replay_scope/broad/cases/load.py get_doc(case_id);
- a married record is refused (Excluded) before any solve: the replay has no couple support;
- banks: mc100, s2002x200, s1001x1000 (1,000 paths, seed 1001) or s<SEED>x<N>;
- scenario_inputs(): the market paths and rule parameters of one scenario, the strategy (shares,
  income cap) always built under the BASE scenario, only markets and inputs changed;
- a small cache of what a run needs (rule parameters of both plans, target, horizon), keyed by a
  hash of the case document, so repeated calls skip the Owl solves.
Nothing in the repository is modified.
"""

import copy
import dataclasses
import hashlib
import importlib.util
import json
import os
import pickle
import sys
from datetime import date

os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BROAD_CASES = os.path.join(SCRATCH, "replay_scope", "broad", "cases")
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(SCRATCH, "perf", "damping", "verify"))

import numpy as np  # noqa: E402

import vcases  # noqa: E402
from analyst_agent.contracts import PlanDocument  # noqa: E402
from analyst_agent.counterfactual import BASE, Carry, SolveFailed, StrategyForm  # noqa: E402
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market  # noqa: E402
from analyst_agent.engines.owl.case import OWL_SCHEMA, OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402
from analyst_agent.placeholders import MARKET_SETS, MarketSet  # noqa: E402

BANKS = {
    "mc100": MARKET_SETS["owl-mc-v0"],  # 100 paths, seed 1001
    "s2002x200": MarketSet("owl-mc-chk", 200, 2002, "run"),  # out of sample (perf/verify_replay)
    "s1001x1000": MarketSet("owl-mc-1000", 1000, 1001, "run"),  # 1,000 paths, seed 1001
}
CASES = ["demo", "widow72_FL", "modest_single", "torpedo_single", "late_claim_62_70",
         "other_inc_single", "demo_ns58"]
OUT = os.path.join(HERE, "out")
CACHE = os.path.join(OUT, "setup_cache")

# ------------------------------------------------------------------ scenarios
STRESS_CELLS = ("stress_early", "stress_inflation", "stress_healthcare")
LIBRARY_RUN = ("lower_returns", "higher_inflation", "higher_volatility", "resampled_history",
               "social_security_cut", "faster_healthcare_costs", "tax_cuts_expire_early")
SCENARIOS = ("base",) + STRESS_CELLS + LIBRARY_RUN
OUT_OF_SCOPE = {
    "longer_life": "changes the horizon (life expectancy + 3 years): the plan's shares, income cap and "
                   "RMD/profile/Medicare inputs stop at the plan's last year, so the replay has no "
                   "decision for the extra years",
}
EARLY_SHOCK, EARLY_YEARS, INFLATION_SHOCK, HEALTHCARE_SHOCK = -0.05, 10, 0.02, 0.02


class Excluded(Exception):
    """The replay cannot run this case (married, ACA, pensions, ...): reported, not run.
    status: "excluded" (couples, out-of-scope scenarios), "unsupported" (the replay refuses the
    plan) or "owl_failed" (Owl cannot solve the plan at the need); manifest statuses pass through."""

    def __init__(self, reason: str, status: str = "excluded"):
        super().__init__(reason)
        self.status = status


# ------------------------------------------------------------------ cases with an HSA
Y = date.today().year


def demo_hsa_early():
    """demo (58, retired, Medicare at 65 in plan year 7) with a $60k HSA and $4k/yr of other
    qualified medical expenses: before Medicare the HSA cap is the medical expenses alone."""
    d = vcases.demo()
    case = copy.deepcopy(dict(d.body["case"]))
    case["savings_assets"]["hsa_savings_balances"] = [60.0]
    case["optimization_parameters"]["other_medical_expenses"] = 4.0
    return vcases.with_body(d, "demo-hsa-early", case=case)


def demo_hsa_medicare():
    """demo moved to age 67 (on Medicare from plan year 0, Social Security claimed at 67) with an
    $80k HSA and $3k/yr of other qualified medical expenses: the HSA cap is Part B/D + IRMAA +
    the medical expenses."""
    d = vcases.demo()
    case = copy.deepcopy(dict(d.body["case"]))
    case["basic_info"]["date_of_birth"] = [f"{Y - 67}-03-15"]
    case["savings_assets"]["hsa_savings_balances"] = [80.0]
    case["optimization_parameters"]["other_medical_expenses"] = 3.0
    return vcases.with_body(d, "demo-hsa-medicare", case=case)


EXTRA_CASES = {"demo_hsa_early": demo_hsa_early, "demo_hsa_medicare": demo_hsa_medicare}


def _broad_loader():
    path = os.path.join(BROAD_CASES, "load.py")
    if not os.path.exists(path):
        return None
    if "broad_cases_load" in sys.modules:
        return sys.modules["broad_cases_load"]
    if BROAD_CASES not in sys.path:
        sys.path.append(BROAD_CASES)
    spec = importlib.util.spec_from_file_location("broad_cases_load", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["broad_cases_load"] = mod
    spec.loader.exec_module(mod)
    return mod


def _as_document(doc, case_id) -> PlanDocument:
    if isinstance(doc, PlanDocument):
        return doc
    if isinstance(doc, dict) and "case" in doc:
        return PlanDocument(plan_id=case_id, schema_version=OWL_SCHEMA, body=doc)
    if isinstance(doc, dict) and "basic_info" in doc:
        return PlanDocument(plan_id=case_id, schema_version=OWL_SCHEMA, body={"case": doc})
    raise TypeError(f"get_doc({case_id!r}) returned {type(doc).__name__}, not a PlanDocument")


def get_doc(case_id: str) -> PlanDocument:
    """A case document by id: vcases.CASES, the HSA test cases, then broad/cases/load.py."""
    if case_id in vcases.CASES:
        return vcases.CASES[case_id]()
    if case_id in EXTRA_CASES:
        return EXTRA_CASES[case_id]()
    loader = _broad_loader()
    if loader is None:
        raise KeyError(f"unknown case {case_id!r} (and {BROAD_CASES}/load.py does not exist yet)")
    entry = loader.entries().get(case_id)
    if entry is None:
        spec = case_id.rsplit("_r", 1)[0]
        if spec in loader.manifest().get("married_specs_excluded", []):
            raise Excluded(f"spec {spec} draws married households: not built (the replay has no couple support)")
        raise KeyError(f"unknown case {case_id!r}")
    return _as_document(loader.get_doc(case_id), case_id)


def manifest_status(case_id: str):
    """(status, error) from broad/cases/manifest.json (record and vcases ids alike); None for an id
    the manifest does not list (the HSA test cases, vcases cases the broad run left out)."""
    if case_id in EXTRA_CASES:
        return None
    loader = _broad_loader()
    entry = None if loader is None else loader.entries().get(case_id)
    return None if entry is None else (entry["status"], entry.get("error"))


def doc_hash(doc: PlanDocument) -> str:
    blob = json.dumps({"id": doc.plan_id, "schema": doc.schema_version, "body": doc.body}, sort_keys=True,
                      default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def market_set(bank: str):
    if bank in BANKS:
        return BANKS[bank]
    seed, n = bank[1:].split("x")  # s<SEED>x<N>
    return MarketSet(f"rules-{n}", int(n), int(seed), "run")


def check_single(doc: PlanDocument) -> OwlCase:
    case = OwlCase.from_document(doc)
    if len(case.names) != 1:
        raise Excluded("married record (two people): the replay has no couple support")
    return case


class Setup:
    def __init__(self, name: str):
        self.name = name
        self.doc = get_doc(name)
        case = check_single(self.doc)
        self.core = OwlCore(case, "rules")
        self.scenario = market.owl_library().resolve(BASE)
        core = self.core
        self.target = core.target()
        self.opt_solved = core.settle(lambda: core.build(self.scenario))
        self.opt_strategy = core.strategy(self.opt_solved, "Recommended", "recommended", BASE)
        self.base_strategy = core.as_it_stands()
        self.base_solved = core.solve(core.build(self.scenario),
                                      pins=core.pins(self.base_strategy, Carry(StrategyForm.SCHEDULE)))

    def plan(self, which: str):
        """(strategy, solved Owl plan) for 'optimized' or 'base'."""
        if which == "optimized":
            return self.opt_strategy, self.opt_solved.plan
        return self.base_strategy, self.base_solved.plan

    def rates(self, bank: str, n_years: int | None = None) -> np.ndarray:
        years = n_years or self.core.horizon()
        b = market.bank_for(market_set(bank), self.core.horizon())
        return market.paths(self.scenario, b, years)

    def mean_rates(self) -> np.ndarray:
        """Owl's own deterministic path: the plan's rates (the scenario means), (1, N, 4)."""
        p = self.opt_solved.plan
        return p.tau_kn[:, : int(p.N_n)].T[None, :, :].copy()


__all__ = ["BASE", "Carry", "StrategyForm", "OWL_SIMULATOR_CARRY", "np", "Setup", "BANKS", "CASES",
           "OUT", "market_set", "get_doc", "Excluded", "SCENARIOS", "scenario_inputs", "load_run_setup"]


def xmax_option(core) -> float:
    """The case's maxRothConversion in dollars (Owl's own reading of the option); inf if unset."""
    from owlplanner import utils as u

    options = core._options()
    if "maxRothConversion" not in options:
        return float("inf")
    v = u.get_monetary_option(options, "maxRothConversion", -1)
    return float("inf") if v < 0 else float(v)


def rule_params_for(s: "Setup", which: str):
    import rules

    _, plan = s.plan(which)
    return rules.rule_params(plan, s.target, xmax_option(s.core))


# ------------------------------------------------------------------ what a run needs, cached


@dataclasses.dataclass
class RunSetup:
    """Everything run_cell needs from the Owl solves: both plans' rule parameters and strategies."""

    case_id: str
    doc_hash: str
    core: object  # OwlCore (rebuilt from the document; no solve)
    target: float
    horizon: int
    year0: int
    xmax: float
    R: dict  # plan -> rules.RuleParams
    strategies: dict  # plan -> Strategy (for the Owl yardstick)
    plan_info: dict  # plan -> small facts about the solved plan
    from_cache: bool = False


def _plan_info(plan, R):
    N = R.P.N
    raw_w = plan.w_ijn[0, :, :N]
    bal = plan.b_ijn[0, :, :N]
    return {
        "conversions_total_nominal": float(plan.x_in[0, :N].sum()),
        "bequest_real": float(plan.bequest),
        "first_spending_real": float(plan.g_n[0]),
        "hsa_start": float(R.P.b0[3]),
        "other_medical_k": float(R.P.other_med_k),
        "medical_excess": float(R.P.med_rate),
        # plan-years where Owl draws more than its own start-of-year balance (share clipped to 1)
        "share_over_1_plan_years": int(np.sum(raw_w > bal + 1.0)),
        # plan-years where Owl's balance is 0, per account (shares undefined there)
        "plan_empty_years": {a: int(np.sum(bal[j] <= 1.0)) for j, a in enumerate(("taxable", "pretax", "roth", "hsa"))},
        "plan_withdraws_from_empty_years": int(np.sum((bal <= 1.0) & (raw_w > 1.0))),
    }


def load_run_setup(case_id: str, use_cache: bool = True) -> RunSetup:
    """RunSetup for a case, from the cache when the case document is unchanged. Raises Excluded
    for a married record (before any solve) and for a plan the replay refuses."""
    import owlplanner

    import rules

    st = manifest_status(case_id)
    if st is not None and st[0] != "ok":  # the manifest's own verdict, kept as reported
        raise Excluded(f"broad/cases/manifest.json: {st[1]}", status=st[0])
    doc = get_doc(case_id)
    case = check_single(doc)
    key = f"{doc_hash(doc)}-{getattr(owlplanner, '__version__', '?')}-{date.today().isoformat()}"
    path = os.path.join(CACHE, f"{case_id}.pkl")
    if use_cache and os.path.exists(path):
        try:
            with open(path, "rb") as f:
                blob = pickle.load(f)
            if blob.get("key") == key:
                core = OwlCore(case, "rules")
                return RunSetup(case_id, blob["doc_hash"], core, blob["target"], blob["horizon"], blob["year0"],
                                blob["xmax"], blob["R"], blob["strategies"], blob["plan_info"], from_cache=True)
        except Exception:  # noqa: BLE001  a bad cache file is rebuilt
            pass
    try:
        s = Setup(case_id)
    except SolveFailed as error:
        raise Excluded(f"Owl cannot solve the plan: {error}", status="owl_failed") from None
    try:
        R = {w: rule_params_for(s, w) for w in ("optimized", "base")}
    except AssertionError as error:
        raise Excluded(f"the replay refuses this plan: {error}", status="unsupported") from None
    info = {w: _plan_info(s.plan(w)[1], R[w]) for w in R}
    rs = RunSetup(case_id, doc_hash(doc), s.core, float(s.target), int(s.core.horizon()),
                  int(s.opt_solved.plan.year_n[0]), xmax_option(s.core), R,
                  {"optimized": s.opt_strategy, "base": s.base_strategy}, info)
    if use_cache:
        os.makedirs(CACHE, exist_ok=True)
        with open(path + ".tmp", "wb") as f:
            pickle.dump({"key": key, "doc_hash": rs.doc_hash, "target": rs.target, "horizon": rs.horizon,
                         "year0": rs.year0, "xmax": rs.xmax, "R": R, "strategies": rs.strategies,
                         "plan_info": info}, f)
        os.replace(path + ".tmp", path)
    _ = rules  # imported for unpickling RuleParams
    return rs


# ------------------------------------------------------------------ scenario inputs


def scenario_inputs(rs: RunSetup, scenario: str, bank: str):
    """(rates, {plan: RuleParams}, notes) for one scenario. The rule parameters always come from
    the plans solved under the BASE scenario; a scenario changes the paths and, where the
    scenario changes them, the Social Security amounts, the medical price factor (Medicare
    premiums and other medical expenses, hence the HSA cap) or the federal tax tables."""
    import replay_base as rb

    import rules

    if scenario in OUT_OF_SCOPE:
        raise Excluded(f"scenario {scenario}: {OUT_OF_SCOPE[scenario]}")
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario {scenario!r}; one of {SCENARIOS}")
    lib = market.owl_library()
    base_sc = lib.resolve(BASE)
    H = rs.horizon
    bank_obj = market.bank_for(market_set(bank), H)
    notes = {}
    R = dict(rs.R)
    # (broad fix, 2026-12-06) the plans' own rates, for the income cap's start-of-year view
    # (rules.Year.start_of_year_view). Both plans are solved under the BASE scenario at its means;
    # a setup cache built before the fix has no tau_exp, so it is filled here and checked against
    # the plan's own price path.
    means = np.array([base_sc.assumptions[k] for k in market.MEAN_KEYS], float)
    for w, r in R.items():
        if r.tau_exp is None:
            N = r.P.N
            gp = np.cumprod(np.r_[1.0, np.full(N, 1.0 + means[3])])
            assert np.allclose(r.P.gamma_plan[: N + 1], gp, rtol=1e-9), "plan inflation is not the BASE mean"
            R[w] = dataclasses.replace(r, tau_exp=np.tile(means, (N, 1)))
    if scenario == "base" or scenario in STRESS_CELLS:
        rates = market.paths(base_sc, bank_obj, H)
        if scenario == "stress_early":
            rates = rates.copy()
            rates[:, :EARLY_YEARS, 0] += EARLY_SHOCK
            notes["stress"] = f"S&P {EARLY_SHOCK:+.2f} in each of the first {EARLY_YEARS} years, every path"
        elif scenario == "stress_inflation":
            rates = rates.copy()
            rates[:, :, 3] += INFLATION_SHOCK
            notes["stress"] = f"inflation {INFLATION_SHOCK:+.2f} every year, every path"
        elif scenario == "stress_healthcare":
            R = {w: rules.with_medical_shock(r, HEALTHCARE_SHOCK) for w, r in R.items()}
            notes["stress"] = f"medical prices {HEALTHCARE_SHOCK:+.2f}/yr above inflation, every path"
        return rates, R, notes
    scen = lib.resolve(scenario)
    rates = market.paths(scen, bank_obj, H)
    a, a0 = scen.assumptions, base_sc.assumptions
    changed = sorted(k for k in a if a[k] != a0[k])
    notes["changed_assumptions"] = {k: [a0[k], a[k]] for k in changed}
    notes["draw_mode"] = scen.draw_mode
    if "life_expectancy_shift" in changed:
        raise Excluded(f"scenario {scenario}: {OUT_OF_SCOPE['longer_life']}")
    needs_build = {"ss_benefit_cut", "ss_cut_year", "medical_inflation_excess", "obbba_expiration_year"} & set(changed)
    if needs_build:
        sp = rs.core.build(scen)
        if int(sp.N_n) != H:
            raise Excluded(f"scenario {scenario} changes the horizon ({int(sp.N_n)} against {H})")
        for w, r in R.items():
            P = r.P
            N = P.N
            if {"ss_benefit_cut", "ss_cut_year"} & set(changed):
                P = dataclasses.replace(P, zeta=sp.zeta_in[0, :N].copy())
            if "medical_inflation_excess" in changed:
                P = dataclasses.replace(P, med_rate=float(sp.medical_excess),
                                        med_excess=sp._medical_n(np.ones(N + 1))[:N].copy())
            if "obbba_expiration_year" in changed:
                sigma, theta, delta = rb.tax_tables(sp, N)
                P = dataclasses.replace(P, sigma_unit=sigma, theta=theta, delta_unit=delta)
            R[w] = dataclasses.replace(r, P=P)
        if {"ss_benefit_cut", "ss_cut_year"} & set(changed):
            notes["swapped"] = notes.get("swapped", []) + ["zeta (Social Security, nominal at gamma=1)"]
        if "medical_inflation_excess" in changed:
            notes["swapped"] = notes.get("swapped", []) + ["medical factor (Medicare premiums, other medical "
                                                           "expenses, HSA cap)"]
        if "obbba_expiration_year" in changed:
            notes["swapped"] = notes.get("swapped", []) + ["federal tax tables (std deduction, rates, widths)"]
    return rates, R, notes
