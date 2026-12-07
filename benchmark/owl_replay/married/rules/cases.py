"""(married copy of broad/rules/cases.py) Changes for the married run, nothing else changed:
- cases load from married/cases/load.py (the broad single manifest, kept verbatim as
  manifest_single.json, plus the married manifest.json); a married spec is no longer refused;
- check_supported (was check_single) accepts one or two people;
- the SS-cut swap of scenario_inputs reads the household stream (zeta_in summed over people);
- _plan_info records household sums plus per-person columns for a couple (single: unchanged);
- the setup cache key of a married-manifest case carries its arm (M1, single, S2, S2-60, S1, xmax167)
  and the cache blob keeps the solved plans' arrays (plan_arrays) and meta (arm, mapping, date), so
  checks and later steps read Owl's plans without solving again. A single case's key is unchanged,
  so the copied broad cache is read as it is.
- (step 2) every RunSetup gets the plan facts of the new variants and counters (attach_extras: head_n,
  Owl's MAGI_n, the plan's IRMAA tier, n_d, conversions before year 0) on each plan's RuleParams, and their
  counts in plan_info, from the cached plan arrays or, for a broad single case, from the plan-extra sidecar
  out/plan_extra/<case>.pkl (written by checks/e1a_params.py from fresh solves under the same key). None of
  it is read by V0-V7.
- (audit round 1) the setup blob carries a code revision (setup_code_rev: a fingerprint of the code that builds
  it: replay_base.py, the setup functions of rules.py and of this file, the adapter's core.py and case.py) and
  a blob with another revision is a cache miss; load_run_setup(..., require_cache=True) reads the cache only
  and raises CacheMiss before any Owl solve or cache write (the replay, truth and check jobs use it);
  run/stamp_setups.py re-solves each cached setup, compares it field by field and stamps the revision.
- (audit round 1) xmax167: the optimized plan is settled as before, then solved once more with the M1 record's
  own conversion schedule pinned in every year (it fits under the looser cap); the better of the two is kept
  (Setup.settle_info, plan_info["optimized"]["settle"]).
- (audit round 1) the cached plan arrays also keep Owl's state income tax st_T_n (check E4's state item).

Case setup, case loading and scenario inputs for the broad run (copy of rules_hsa/cases.py, extended).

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
CASES_DIR = os.path.join(SCRATCH, "replay_scope", "married", "cases")  # (married) was broad/cases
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


class CacheMiss(Exception):
    """(audit round 1) load_run_setup(require_cache=True) found no usable cached setup (no file, another key,
    another code revision, unreadable): nothing was solved and nothing was written."""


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
    """(married) married/cases/load.py, under its own module name (a broad copy may share the process)."""
    path = os.path.join(CASES_DIR, "load.py")
    if not os.path.exists(path):
        return None
    if "married_cases_load" in sys.modules:
        return sys.modules["married_cases_load"]
    if CASES_DIR not in sys.path:
        sys.path.append(CASES_DIR)
    spec = importlib.util.spec_from_file_location("married_cases_load", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["married_cases_load"] = mod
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
    """A case document by id: vcases.CASES, the HSA test cases, then married/cases/load.py (the broad
    single manifest and the married manifest)."""
    if case_id in vcases.CASES:
        return vcases.CASES[case_id]()
    if case_id in EXTRA_CASES:
        return EXTRA_CASES[case_id]()
    loader = _broad_loader()
    if loader is None:
        raise KeyError(f"unknown case {case_id!r} (and {CASES_DIR}/load.py does not exist yet)")
    entry = loader.entries().get(case_id)
    if entry is None:  # (married) a married spec is no longer refused here
        raise KeyError(f"unknown case {case_id!r}")
    return _as_document(loader.get_doc(case_id), case_id)


def manifest_status(case_id: str):
    """(status, error) from the manifests (single records, vcases and married cases alike); None for an id
    no manifest lists (the HSA test cases, vcases cases the broad run left out)."""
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


def check_supported(doc: PlanDocument) -> OwlCase:
    """(married) One or two people (was check_single)."""
    case = OwlCase.from_document(doc)
    if len(case.names) not in (1, 2):
        raise Excluded(f"{len(case.names)} people: the replay takes one or two")
    return case


check_single = check_supported  # (married) the old name, for copied scripts


class Setup:
    def __init__(self, name: str):
        self.name = name
        self.doc = get_doc(name)
        case = check_supported(self.doc)
        self.core = OwlCore(case, "rules")
        self.scenario = market.owl_library().resolve(BASE)
        core = self.core
        self.target = core.target()
        self.opt_solved = core.settle(lambda: core.build(self.scenario))
        self.settle_info = None
        e = _manifest_entry(name)
        if e is not None and e.get("arm") == "xmax167":  # (audit round 1) M1's schedule as an extra start
            self.opt_solved, self.settle_info = _settle_with_m1_start(core, self.scenario, self.opt_solved,
                                                                      e["record_id"])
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
           "OUT", "market_set", "get_doc", "Excluded", "CacheMiss", "SCENARIOS", "scenario_inputs", "load_run_setup"]


def _manifest_entry(case_id: str):
    """(audit round 1) The case's manifest entry (None for a vcases or HSA test case)."""
    loader = _broad_loader()
    return None if loader is None else loader.entries().get(case_id)


def _m1_strategy(rid: str):
    """(audit round 1) The M1 record's optimized strategy: from its setup cache when the key matches (Owl's
    decisions only, no replay code involved), else settled here. Returns (strategy, "cache" | "solved")."""
    doc = get_doc(rid)
    key, _ = setup_key(rid, doc)
    path = os.path.join(CACHE, f"{rid}.pkl")
    if os.path.exists(path):
        with open(path, "rb") as f:
            blob = pickle.load(f)
        if blob.get("key") == key:
            return blob["strategies"]["optimized"], "cache"
    core = OwlCore(check_supported(doc), "rules")
    scenario = market.owl_library().resolve(BASE)
    solved = core.settle(lambda: core.build(scenario))
    return core.strategy(solved, "Recommended", "recommended", BASE), "solved"


def _settle_with_m1_start(core, scenario, settled, rid: str):
    """(audit round 1) xmax167: one more start for the optimized plan, the M1 record's own conversion schedule
    pinned in every year (M1's conversions are at most $100k, inside the $167k cap, so the schedule is a
    feasible xmax167 plan). Keeps the better of it and core.settle's result; the spread between the two joins
    the gap, as core.settle does with its own two solves. Returns (Solved, info)."""
    strat, src = _m1_strategy(rid)
    info = {"settled_objective": float(settled.objective_value), "m1_start_source": src, "m1_record": rid}
    try:
        alt = core.solve(core.build(scenario), pins=core.pins(strat, Carry(StrategyForm.SCHEDULE)))
    except SolveFailed as err:
        info.update(m1_start_objective=None, chosen="settle", error=f"{type(err).__name__}: {err}")
        return settled, info
    info["m1_start_objective"] = float(alt.objective_value)
    info["m1_start_convergence"] = str(getattr(alt.plan, "convergenceType", ""))
    best, other = (alt, settled) if alt.objective_value > settled.objective_value else (settled, alt)
    spread = abs(best.objective_value - other.objective_value) / max(1.0, abs(best.objective_value))
    info["chosen"] = "m1_schedule" if best is alt else "settle"
    info["spread"] = float(spread)
    return type(settled)(best.plan, best.objective_value, max(best.gap, spread)), info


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
    # (married) per plan, the solved Owl plan's arrays (_plan_arrays); None for a cache built before
    # (the copied single caches)
    plan_arrays: dict | None = None
    meta: dict | None = None  # (married) arm, mapping, cache key, date the cache was keyed on
    code_rev: dict | None = None  # (audit round 1) setup_code_rev() the blob was built or stamped with


def _plan_info(plan, R):
    if int(plan.N_i) != 1:
        return _plan_info_married(plan, R)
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


def _plan_info_married(plan, R):
    """(married) _plan_info on household sums, plus per-person columns and the holder facts."""
    N = R.P.N
    raw_w = plan.w_ijn[:, :, :N].sum(0)
    bal = plan.b_ijn[:, :, :N].sum(0)
    holder = R.P.holder
    return {
        "conversions_total_nominal": float(plan.x_in[:, :N].sum()),
        "bequest_real": float(plan.bequest),
        "first_spending_real": float(plan.g_n[0]),
        "hsa_start": float(R.P.b0[3]),
        "other_medical_k": float(R.P.other_med_k),
        "medical_excess": float(R.P.med_rate),
        "share_over_1_plan_years": int(np.sum(raw_w > bal + 1.0)),
        "plan_empty_years": {a: int(np.sum(bal[j] <= 1.0)) for j, a in enumerate(("taxable", "pretax", "roth", "hsa"))},
        "plan_withdraws_from_empty_years": int(np.sum((bal <= 1.0) & (raw_w > 1.0))),
        "people": int(plan.N_i),
        "n_d": int(plan.n_d), "i_d": int(plan.i_d), "i_s": int(plan.i_s),
        "horizons": [int(h) for h in plan.horizons],
        "survivor_years": int(N - min(int(plan.n_d), N)),
        "holder_switch_years": [int(n) for n in range(1, N) if holder[n] != holder[n - 1]],
        "per_person": {
            "conversions_total_nominal": [float(v) for v in plan.x_in[:, :N].sum(1)],
            "withdrawals_total_nominal": [[float(v) for v in plan.w_ijn[i, :, :N].sum(1)] for i in range(plan.N_i)],
            "deposits_total_nominal": [float(v) for v in plan.d_in[:, :N].sum(1)],
            "balance_max_nominal": [float(plan.b_ijn[i, :, :N].sum(0).max()) for i in range(plan.N_i)],
            "ss_total_today": [float(v) for v in plan.zeta_in[:, :N].sum(1)],
            "start_balances": [[float(v) for v in plan.beta_ij[i]] for i in range(plan.N_i)],
        },
    }


PLAN_ARRAYS = ("b_ijn", "w_ijn", "x_in", "d_in", "zeta_in", "rho_in", "beta_ij", "xi_n", "gamma_n", "G_n", "e_n",
               "Q_n", "MAGI_n", "M_n", "J_n", "U_n", "T_n", "P_n", "sigmaBar_n", "DeltaBar_tn", "other_medical_n",
               "year_n", "horizons", "n595", "yobs", "mobs", "tobs", "phi_j", "alpha_ijkn", "tau_kn",
               "st_T_n")  # (audit round 1) Owl's state income tax (net of the personal credit)


def _plan_arrays(solved):
    """(married) The solved plan's arrays the checks and later steps read (a copy; no Owl object)."""
    from owlplanner import tax_federal as tx

    p = solved.plan
    N = int(p.N_n)
    out = {k: np.array(getattr(p, k), dtype=float if k not in ("year_n", "horizons", "n595", "yobs", "mobs",
                                                                  "tobs") else int)
           for k in PLAN_ARRAYS if getattr(p, k, None) is not None}
    out.update({
        "N_i": int(p.N_i), "N_n": N, "n_d": int(p.n_d), "i_d": int(p.i_d), "i_s": int(p.i_s),
        "eta": float(p.eta), "etaOptimize": bool(getattr(p, "etaOptimize", False)), "chi": float(p.chi),
        "bequest": float(p.bequest), "g0": float(p.g_n[0]),
        "objective_value": float(solved.objective_value), "gap": float(solved.gap),
        "convergence": str(getattr(p, "convergenceType", "")), "case_status": str(p.caseStatus),
        "filing_status_n": np.asarray(tx.filingStatusIndex_n(p.N_i, p.n_d, N), int),
        "irmaa_status_n": np.array([tx.irmaaStatus(p.horizons, n) for n in range(N)], int),
        "medicare_months_in": np.asarray(tx.medicareMonths(p.yobs, p.horizons, N, p.mobs, p.tobs,
                                                           int(p.year_n[0])), float),
        "ss_ages": np.asarray(p.ssecAges, float), "ss_pias": np.asarray(p.ssecAmounts, float),
        "maxRothConversion": p.solverOptions.get("maxRothConversion"),
    })
    return out


def _arm_of(case_id: str):
    """(married) The arm of a married-manifest case (None for a single-manifest or vcases case)."""
    loader = _broad_loader()
    e = None if loader is None else loader.entries().get(case_id)
    return None if e is None else e.get("arm")


def read_cached_setup(case_id: str):
    """(audit round 1) (blob, why): the cached blob when it is usable (same key, same code revision), else
    (None, the reason). Reads only."""
    doc = get_doc(case_id)
    key, _ = setup_key(case_id, doc)
    path = os.path.join(CACHE, f"{case_id}.pkl")
    if not os.path.exists(path):
        return None, "no cached setup"
    try:
        with open(path, "rb") as f:
            blob = pickle.load(f)
    except Exception as err:  # noqa: BLE001
        return None, f"cached setup unreadable ({type(err).__name__})"
    if blob.get("key") != key:
        return None, f"cache key differs (cached {blob.get('key')!r}, now {key!r})"
    rev = setup_code_rev()["rev"]
    have = (blob.get("code_rev") or {}).get("rev")
    if have != rev:
        return None, f"setup code revision differs (cached {have!r}, now {rev!r}; run run/stamp_setups.py)"
    return blob, None


def load_run_setup(case_id: str, use_cache: bool = True, require_cache: bool = False) -> RunSetup:
    """RunSetup for a case, from the cache when the case document and the setup code are unchanged. Raises
    Excluded for a married record (before any solve) and for a plan the replay refuses.
    (audit round 1) require_cache=True: read the cache only; a missing or stale cache raises CacheMiss before
    any Owl solve or cache write (the replay and truth phases and the checks use it)."""
    import owlplanner

    import rules

    if require_cache and not use_cache:
        raise ValueError("require_cache needs use_cache")
    st = manifest_status(case_id)
    if st is not None and st[0] not in ("ok", "pending"):  # the manifest's own verdict, kept as reported
        raise Excluded(f"married/cases manifest: {st[1]}", status=st[0])  # (married) pending: not solved yet
    doc = get_doc(case_id)
    case = check_supported(doc)
    key, arm = setup_key(case_id, doc)
    meta = None if arm is None else {"arm": arm, "mapping": arm, "key": key, "date": date.today().isoformat()}
    path = os.path.join(CACHE, f"{case_id}.pkl")
    if use_cache:
        blob, why = read_cached_setup(case_id)
        if blob is not None:
            core = OwlCore(case, "rules")
            rs = RunSetup(case_id, blob["doc_hash"], core, blob["target"], blob["horizon"], blob["year0"],
                          blob["xmax"], blob["R"], blob["strategies"], blob["plan_info"], from_cache=True,
                          plan_arrays=blob.get("plan_arrays"), meta=blob.get("meta"), code_rev=blob.get("code_rev"))
            return attach_extras(rs, key)
        if require_cache:
            raise CacheMiss(f"{case_id}: {why}")
    try:
        s = Setup(case_id)
    except SolveFailed as error:
        raise Excluded(f"Owl cannot solve the plan: {error}", status="owl_failed") from None
    try:
        R = {w: rule_params_for(s, w) for w in ("optimized", "base")}
    except AssertionError as error:
        raise Excluded(f"the replay refuses this plan: {error}", status="unsupported") from None
    info = {w: _plan_info(s.plan(w)[1], R[w]) for w in R}
    if s.settle_info is not None:  # (audit round 1) xmax167: which start the optimized plan came from
        info["optimized"]["settle"] = s.settle_info
    arrays = None
    if arm is not None:  # (married) the solved plans' arrays, for the checks and later steps
        arrays = {"optimized": _plan_arrays(s.opt_solved), "base": _plan_arrays(s.base_solved)}
    rs = RunSetup(case_id, doc_hash(doc), s.core, float(s.target), int(s.core.horizon()),
                  int(s.opt_solved.plan.year_n[0]), xmax_option(s.core), R,
                  {"optimized": s.opt_strategy, "base": s.base_strategy}, info, plan_arrays=arrays, meta=meta,
                  code_rev=setup_code_rev())
    if use_cache:
        os.makedirs(CACHE, exist_ok=True)
        blob = {"key": key, "doc_hash": rs.doc_hash, "target": rs.target, "horizon": rs.horizon,
                "year0": rs.year0, "xmax": rs.xmax, "R": R, "strategies": rs.strategies, "plan_info": info,
                "code_rev": rs.code_rev}
        if arm is not None:
            blob.update(plan_arrays=arrays, meta=meta)
        with open(path + ".tmp", "wb") as f:
            pickle.dump(blob, f)
        os.replace(path + ".tmp", path)
    _ = rules  # imported for unpickling RuleParams
    if arm is None:  # (married, step 2) a one-manifest single case keeps no plan arrays: its plan facts go aside
        write_plan_extra(case_id, key, {"optimized": s.opt_solved.plan, "base": s.base_solved.plan})
    return attach_extras(rs, key)


# ------------------------------------------------------------------ (married, step 2) plan facts


PLAN_EXTRA = os.path.join(OUT, "plan_extra")
SETUP_REV = "married-setup-2"  # (audit round 1) bump by hand for a setup change the fingerprint cannot see
_CODE_REV = {}


def setup_code_rev() -> dict:
    """(audit round 1) The code revision of a setup blob: md5 of replay_base.py (params_from_plan and what it
    reads), of the setup functions of rules.py (RuleParams, rule_params, plan_extras, HEAD_MIN_REAL) and of
    this file (Setup, the xmax167 extra start, xmax_option, rule_params_for, _plan_info, _plan_info_married,
    _plan_arrays, PLAN_ARRAYS), of the adapter's core.py and case.py (read only), and SETUP_REV. 'rev' is the
    md5 of all the parts. Computed once per process."""
    if _CODE_REV:
        return dict(_CODE_REV)
    import inspect

    import replay_base as rb
    from analyst_agent.engines.owl import case as owl_case_mod
    from analyst_agent.engines.owl import core as owl_core_mod

    import rules

    def md5_file(path):
        with open(path, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()

    def md5_src(objs, extra=""):
        return hashlib.md5(("".join(inspect.getsource(o) for o in objs) + extra).encode()).hexdigest()

    parts = {
        "setup_rev": SETUP_REV,
        "replay_base.py": md5_file(rb.__file__),
        "rules.setup": md5_src((rules.RuleParams, rules.rule_params, rules.plan_extras), repr(rules.HEAD_MIN_REAL)),
        "cases.setup": md5_src((Setup, _manifest_entry, _m1_strategy, _settle_with_m1_start, xmax_option,
                                rule_params_for, _plan_info, _plan_info_married, _plan_arrays), repr(PLAN_ARRAYS)),
        "adapter.core.py": md5_file(owl_core_mod.__file__),
        "adapter.case.py": md5_file(owl_case_mod.__file__),
    }
    parts["rev"] = hashlib.md5(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    _CODE_REV.update(parts)
    return dict(parts)


def setup_key(case_id: str, doc=None):
    """(married) The setup cache key of a case and its arm (None for a single-manifest or vcases case):
    document hash, owlplanner version and date (cases.date, pinned to 2026-12-06 by every married job), plus
    the arm for a married-manifest case. A single case's key is the broad run's."""
    import owlplanner

    doc = get_doc(case_id) if doc is None else doc
    key = f"{doc_hash(doc)}-{getattr(owlplanner, '__version__', '?')}-{date.today().isoformat()}"
    arm = _arm_of(case_id)
    if arm is not None:  # (married) the arm is part of the key; a single case's key is unchanged
        key = f"{key}-{arm}"
    return key, arm


def plan_extra_source(plan):
    """(married, step 2) What plan_extras reads from a solved Owl plan."""
    N = int(plan.N_n)
    h0 = 0 if int(plan.N_i) == 1 else int(np.argmax(plan.b_ijn[:, :, 0].sum(axis=1) > 10.0))
    return {"G_n": np.array(plan.G_n[:N], float), "e_n": np.array(plan.e_n[:N], float),
            "MAGI_n": np.array(plan.MAGI_n[:N], float), "M_n": np.array(plan.M_n[:N], float),
            "n_d": int(plan.n_d), "roth_x_past": np.array(plan.myRothX_in[h0, -5:], float)}


def write_plan_extra(case_id: str, key: str, plans: dict):
    """(married, step 2) The plan-extra sidecar of a case whose setup cache keeps no plan arrays (the broad
    single cases): out/plan_extra/<case_id>.pkl, {key, plans: {plan: plan_extra_source}}."""
    os.makedirs(PLAN_EXTRA, exist_ok=True)
    path = os.path.join(PLAN_EXTRA, f"{case_id}.pkl")
    blob = {"key": key, "plans": {w: plan_extra_source(p) for w, p in plans.items()}}
    with open(path + ".tmp", "wb") as f:
        pickle.dump(blob, f)
    os.replace(path + ".tmp", path)
    return path


def _extra_sources(rs: RunSetup, key: str):
    """(married, step 2) Per plan, the plan_extras inputs: the cached plan arrays (married-manifest cases; no
    conversions before 2026 in a record), else the sidecar with the same key; None when neither exists."""
    if rs.plan_arrays:
        return {w: {"G_n": a["G_n"], "e_n": a["e_n"], "MAGI_n": a["MAGI_n"], "M_n": a["M_n"], "n_d": int(a["n_d"]),
                    "roth_x_past": np.zeros(5)} for w, a in rs.plan_arrays.items()}, "plan_arrays"
    path = os.path.join(PLAN_EXTRA, f"{rs.case_id}.pkl")
    if os.path.exists(path):
        with open(path, "rb") as f:
            blob = pickle.load(f)
        if blob.get("key") == key:
            return blob["plans"], "sidecar"
    return None, None


def attach_extras(rs: RunSetup, key: str) -> RunSetup:
    """(married, step 2) Set the plan facts of the new variants and counters on each plan's RuleParams (head,
    magi_plan, irmaa_plan_tier, n_d, roth_x_past; never read by V0-V7) and add their counts to plan_info
    (head_n, irmaa_plan_tier, plan-years at a bracket edge and with head_n >= $5k). Without a source the
    RuleParams keep None and plan_info says plan_extra 'missing' (the new variants then refuse to run)."""
    import rules

    src, kind = _extra_sources(rs, key)
    R = dict(rs.R)
    info = {w: dict(v) for w, v in rs.plan_info.items()}
    for w in R:
        if src is None or w not in src:
            info[w]["plan_extra"] = "missing"
            continue
        e = src[w]
        fields, facts = rules.plan_extras(R[w].P, e["G_n"], e["MAGI_n"], e["M_n"], e["n_d"], e.get("roth_x_past"))
        R[w] = dataclasses.replace(R[w], **fields)
        info[w].update(facts)
        info[w]["plan_extra"] = kind
    rs.R, rs.plan_info = R, info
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
                # (married) the household stream for a couple; the single read unchanged
                P = dataclasses.replace(P, zeta=sp.zeta_in[0, :N].copy() if int(sp.N_i) == 1
                                        else sp.zeta_in[:, :N].sum(0))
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
