"""Tier 2 cases: the vcases couples as replay cases, their spouse-reversed versions, setups and the setup cache.

A new module next to cases.py (which is imported and not changed, so its setup fingerprint and every Tier 1
and single setup cache stay as they are).

Cases (perf/damping/verify/vcases.py, the documents the broad run left out because both spouses hold money;
map/vcases_couples.json): couple_doc, tests_couple, couple50, big_ira_couple, modest_couple, age_gap_couple.
pension_couple is refused before any solve (REFUSED: a pension, Owl's piBar_in, which the replay does not
carry). Each couple also has a spouse-reversed version <case>@rev (every per-person list of the document in
reverse order: names, sexes, birth dates, life expectancies, balances, Social Security, allocations), solved
by Owl on its own, for the spouse-order test (design E9).

Setup: cases.Setup (Owl as committed: settle on the base scenario, the base plan with no conversions), solved
under the CPU lock with cases.date pinned to 2026-12-06. The cache (out/setup_cache_t2/<case>.pkl) keeps only
what Owl produced (the solved plans' arrays, strategies, target, horizon, first year, xmax); the Tier 2 rule
parameters are rebuilt from those arrays on every load (PlanView: the cached arrays first, else the built,
unsolved plan of the same document), so a change to rules2.py never needs a new Owl solve. A blob whose key
(document hash, owlplanner version, pinned date) or setup code revision (cases.setup_code_rev, which covers
cases.Setup, _plan_arrays and the adapter) differs is a cache miss.
"""

from __future__ import annotations

import copy
import hashlib
import inspect
import json
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")

import numpy as np  # noqa: E402

import cases  # noqa: E402
import rules2  # noqa: E402
from analyst_agent.contracts import PlanDocument  # noqa: E402
from analyst_agent.engines.owl import market  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402

TIER2_CASES = ("couple_doc", "tests_couple", "couple50", "big_ira_couple", "modest_couple", "age_gap_couple")
REFUSED = {
    "pension_couple": ("unsupported: a pension (Pat's $1,500 a month from 65, not indexed; Owl's piBar_in is "
                       "nonzero). The replay carries no pension income (replay_base asserts piBar_in == 0, "
                       "design A.6), so neither tier can run it"),
}
REV = "@rev"
CACHE2 = os.path.join(cases.OUT, "setup_cache_t2")
PLANS = ("optimized", "base")
SETUP2_REV = "tier2-setup-1"


def base_id(case_id):
    return case_id[: -len(REV)] if case_id.endswith(REV) else case_id


def reversed_body(body):
    """The document body with every per-person list in reverse order (names, sexes, birth dates, life
    expectancies, balances, Social Security amounts and ages, pensions, per-person allocations)."""
    b = copy.deepcopy(dict(body))
    case = b["case"]
    n = len(case["basic_info"]["names"])
    assert n == 2, "a couple"
    for sec in ("basic_info", "savings_assets", "fixed_income"):
        for k, v in list(case.get(sec, {}).items()):
            if isinstance(v, list) and len(v) == n:
                case[sec][k] = list(reversed(v))
    aa = case.get("asset_allocation")
    if aa and aa.get("type") == "individual" and isinstance(aa.get("generic"), list) and len(aa["generic"]) == n:
        aa["generic"] = list(reversed(aa["generic"]))
    so = case.get("solver_options", {})
    assert "noRothConversions" not in so and "spousalBeneficiaryFractions" not in so, "a per-person option to reverse"
    return b


def reversed_doc(case_id):
    base = cases.get_doc(base_id(case_id))
    return PlanDocument(plan_id=base.plan_id, schema_version=base.schema_version, body=reversed_body(base.body))


def register():
    """Make <case>@rev known to cases.get_doc (process-local: cases.EXTRA_CASES, outside the setup
    fingerprint)."""
    for c in TIER2_CASES:
        cases.EXTRA_CASES.setdefault(c + REV, lambda c=c: reversed_doc(c + REV))


register()


def all_cases():
    return tuple(TIER2_CASES) + tuple(c + REV for c in TIER2_CASES)


# ------------------------------------------------------------------ a view of a solved plan


class PlanView:
    """What rules2.params2_from_plan (and rb.params_from_plan) read from a solved plan: the cached arrays of the
    solve first (cases._plan_arrays), then the built, unsolved plan of the same document (inputs: tax years,
    states, rates of the case, past conversions ...), with the solve's options (the case's options)."""

    def __init__(self, arrays, built, options):
        self._a, self._b, self._o = arrays, built, options

    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        a = self.__dict__["_a"]
        if k in a:
            return a[k]
        if k == "solverOptions":
            return self.__dict__["_o"]
        if k == "xnet":  # set by Plan.solve from the options (plan.py: xnet = 1 - oppCostX / 100)
            return 1 - float(self.__dict__["_o"].get("oppCostX", 0.0)) / 100.0
        return getattr(self.__dict__["_b"], k)


def built_plan(core):
    return core.build(market.owl_library().resolve(cases.BASE))


# ------------------------------------------------------------------ cache key and code revision

_REV = {}


def setup2_code_rev():
    if _REV:
        return dict(_REV)
    parts = {"setup2_rev": SETUP2_REV, "cases.rev": cases.setup_code_rev()["rev"],
             "cases2.build": hashlib.md5((inspect.getsource(build_setup2) + inspect.getsource(reversed_body))
                                         .encode()).hexdigest()}
    parts["rev"] = hashlib.md5(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    _REV.update(parts)
    return dict(parts)


def setup2_key(case_id, doc=None):
    import owlplanner

    doc = cases.get_doc(case_id) if doc is None else doc
    return f"{cases.doc_hash(doc)}-{getattr(owlplanner, '__version__', '?')}-{cases.date.today().isoformat()}-tier2"


def _path(case_id):
    return os.path.join(CACHE2, f"{case_id}.pkl")


def read_blob(case_id):
    """(blob, why): the cached blob when usable, else (None, reason). Reads only."""
    path = _path(case_id)
    if not os.path.exists(path):
        return None, "no cached Tier 2 setup"
    with open(path, "rb") as f:
        blob = pickle.load(f)
    key = setup2_key(case_id)
    if blob.get("key") != key:
        return None, f"cache key differs (cached {blob.get('key')!r}, now {key!r})"
    if (blob.get("code_rev") or {}).get("rev") != setup2_code_rev()["rev"]:
        return None, "setup code revision differs"
    return blob, None


# ------------------------------------------------------------------ build (Owl solves) and load


def check_refused(case_id):
    if base_id(case_id) in REFUSED:
        raise cases.Excluded(REFUSED[base_id(case_id)], status="unsupported")


def build_setup2(case_id):
    """Solve a Tier 2 case with Owl as committed (cases.Setup) and cache what Owl produced. The caller holds
    the CPU lock and has pinned cases.date. Returns (blob, self-check): the self-check compares the Tier 2
    rule parameters built from the live solved plans with those rebuilt from the cached arrays (PlanView)."""
    check_refused(case_id)
    doc = cases.get_doc(case_id)
    t0 = time.perf_counter()
    s = cases.Setup(case_id)
    solve_s = time.perf_counter() - t0
    arrays = {"optimized": cases._plan_arrays(s.opt_solved), "base": cases._plan_arrays(s.base_solved)}
    blob = {"key": setup2_key(case_id, doc), "case_id": case_id, "doc_hash": cases.doc_hash(doc),
            "target": float(s.target), "horizon": int(s.core.horizon()), "year0": int(s.opt_solved.plan.year_n[0]),
            "xmax": cases.xmax_option(s.core), "strategies": {"optimized": s.opt_strategy, "base": s.base_strategy},
            "plan_arrays": arrays, "myRothX_in": {w: np.array(s.plan(w)[1].myRothX_in, float) for w in PLANS},
            "settle_info": s.settle_info, "solve_s": round(solve_s, 1), "code_rev": setup2_code_rev(),
            "date": cases.date.today().isoformat()}
    # self-check: live plan against the view of the cached arrays
    built = built_plan(s.core)
    check = {}
    for w in PLANS:
        live, _ = rules2.rule_params2(s.plan(w)[1], s.target, blob["xmax"])
        view, _ = rules2.rule_params2(PlanView(arrays[w], built, s.core._options()), s.target, blob["xmax"])
        check[w] = compare_params(live, view)
    blob["view_check"] = check
    os.makedirs(CACHE2, exist_ok=True)
    with open(_path(case_id) + ".tmp", "wb") as f:
        pickle.dump(blob, f)
    os.replace(_path(case_id) + ".tmp", _path(case_id))
    return blob, check


def compare_params(a, b):
    """Field-by-field comparison of two RuleParams2 (and their Params2): fields that differ."""
    import dataclasses

    bad = []

    def eq(x, y):
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            x, y = np.asarray(x), np.asarray(y)
            if x.shape != y.shape:
                return False
            if x.dtype.kind in "fc" or y.dtype.kind in "fc":
                return bool(np.array_equal(x, y, equal_nan=True))
            return bool(np.array_equal(x, y))
        return x == y

    for f in dataclasses.fields(a):
        if f.name == "P":
            continue
        if not eq(getattr(a, f.name), getattr(b, f.name)):
            bad.append(f.name)
    for f in dataclasses.fields(a.P):
        if not eq(getattr(a.P, f.name), getattr(b.P, f.name)):
            bad.append("P." + f.name)
    return bad


LOOP_GAP_KINDS = ("ordinary_income", "ltcg", "niit", "medicare")


def loop_gap2(view, R2):
    """(Tier 2 audit round 1) How far Owl's accepted iterate sits from the exact formulas at its own flows: per year,
    rules2.year_taxes2 at Owl's per-person flows (the plan's own rates, E9's _taxes_at_owl_flows) against Owl's
    ordinary income G_n + e_n (the taxable Social Security gap), U_n (LTCG), J_n (NIIT) and M_n (Medicare). Each
    kind at the exact formulas (E9's owl_loop patches the taxable SS first, so its LTCG/NIIT rows can differ a
    little). Nominal dollars, Owl minus exact; the largest absolute gap per kind and its year, and the years above
    $1. A flag for plans whose loop ended off its own formulas (convergence 'oscillatory'); nothing reads it."""
    P = R2.P
    N, I = P.N, int(P.I)
    gam = P.gamma_plan
    tau = np.asarray(view.tau_kn, float)[:, :N].T
    w = np.asarray(view.w_ijn, float)
    x = np.asarray(view.x_in, float)
    d = np.asarray(view.d_in, float)
    b = np.asarray(view.b_ijn, float)
    magi = np.asarray(view.MAGI_n, float)
    O_owl = np.asarray(view.G_n, float)[:N] + np.asarray(view.e_n, float)[:N]
    owl = {"ltcg": np.asarray(view.U_n, float), "niit": np.asarray(view.J_n, float),
           "medicare": np.asarray(view.M_n, float)}
    out = {k: {"max_abs_usd": 0.0, "year": None, "years_over_1usd": 0} for k in LOOP_GAP_KINDS}
    for n in range(N):
        fak = np.array([[float(P.alpha[i, 0, 1:, n] @ np.maximum(0, tau[n, 1:])) for i in range(I)]])
        cgr = max(0.0, (tau[n - 1, 0] if n > 0 else tau[N - 1, 0]) - P.mu)
        m2 = np.array([magi[n - 2] if n >= 2 else 0.0])
        _, mg, parts = rules2.year_taxes2(P, n, np.array([gam[n]]), gam[None, :], fak, np.array([cgr]),
                                          b[:, 0, n][None, :], w[:, 0, n][None, :], w[:, 1, n][None, :],
                                          x[:, n][None, :], d[:, n][None, :], m2)
        gaps = {"ordinary_income": float(O_owl[n] - (mg[0] - parts[6][0])),
                "ltcg": float(owl["ltcg"][n] - np.ravel(parts[1])[0]),
                "niit": float(owl["niit"][n] - np.ravel(parts[2])[0]),
                "medicare": float(owl["medicare"][n] - np.ravel(parts[5])[0])}
        for k, v in gaps.items():
            e = out[k]
            if abs(v) > 1.0:
                e["years_over_1usd"] += 1
            if abs(v) > abs(e["max_abs_usd"]):
                e["max_abs_usd"], e["year"] = round(v, 2), n
    worst = max(LOOP_GAP_KINDS, key=lambda k: abs(out[k]["max_abs_usd"]))
    return {"by_kind": out, "worst_kind": worst, "worst_abs_usd": abs(out[worst]["max_abs_usd"]),
            "worst_year": out[worst]["year"]}


def plan_info2(view, R2):
    """Small facts about a solved Tier 2 plan (household sums and per-person columns). (Tier 2 audit round 1) also
    Owl's loop convergence of the plan and loop_gap2 (its largest gap to the exact formulas), so every Tier 2 cell
    carries them and the summary can flag plans whose loop did not settle."""
    P = R2.P
    N = P.N
    pa = view
    b = np.asarray(pa.b_ijn, float)
    w = np.asarray(pa.w_ijn, float)
    x = np.asarray(pa.x_in, float)
    nd = int(pa.n_d)
    blocked_years = {}
    for i in range(int(P.I)):
        yrs = [n for n in range(N) if n < min(int(P.n595[i]), nd, int(P.horizons[i]))]
        blocked_years[f"p{i + 1}"] = {"years": yrs, "roth_start": float(P.b0[i, 2]),
                                      "plan_roth_withdrawn": float(w[i, 2, yrs].sum()) if yrs else 0.0}
    try:
        gap = loop_gap2(view, R2)
    except Exception as error:  # noqa: BLE001  (a flag only: a missing array must not stop a cell)
        gap = {"error": f"{type(error).__name__}: {error}"}
    return {
        "convergence": str(getattr(view, "convergence", "") or ""),
        "objective_value": float(getattr(view, "objective_value", float("nan"))),
        "owl_gap": float(getattr(view, "gap", float("nan"))),
        "loop_gap": gap,
        "conversions_total_nominal": float(x[:, :N].sum()),
        "bequest_real": float(pa.bequest),
        "first_spending_real": float(pa.g0),
        "hsa_start": float(P.b0[:, 3].sum()),
        "other_medical_k": float(P.other_med_k),
        "medical_excess": float(P.med_rate),
        "share_over_1_plan_years": int(np.sum(w[:, :, :N] > b[:, :, :N] + 1.0)),
        "plan_empty_years": {a: int(np.sum(b[:, j, :N].sum(0) <= 1.0)) for j, a in enumerate(rules2.ACCT)},
        "people": int(P.I), "tier": "2",
        "n_d": nd, "i_d": int(pa.i_d), "i_s": int(pa.i_s),
        "horizons": [int(h) for h in P.horizons],
        "survivor_years": int(N - min(nd, N)),
        "n595": [int(v) for v in P.n595],
        "age_order_oldest_first": list(P.age_order),
        "eta": float(P.eta), "chi": float(pa.chi), "phi": [float(v) for v in P.phi],
        "roth_early_blocked_years": blocked_years,
        "plan_deceased_after_nd_max": (float(np.abs(b[int(pa.i_d), :, nd:N]).max()) if nd < N else 0.0),
        "per_person": {
            "conversions_total_nominal": [float(v) for v in x[:, :N].sum(1)],
            "withdrawals_total_nominal": [[float(v) for v in w[i, :, :N].sum(1)] for i in range(int(P.I))],
            "deposits_total_nominal": [float(v) for v in np.asarray(pa.d_in, float)[:, :N].sum(1)],
            "balance_max_nominal": [float(b[i, :, :N].sum(0).max()) for i in range(int(P.I))],
            "ss_total_today": [float(v) for v in np.asarray(pa.zeta_in, float)[:, :N].sum(1)],
            "start_balances": [[float(v) for v in P.b0[i]] for i in range(int(P.I))],
            "xmax_binding_plan_years": [int(np.sum(x[i, :N] >= R2.xmax - 1.0)) if R2.xmax > 0 else 0
                                        for i in range(int(P.I))],
        },
    }


def load_run_setup2(case_id, with_rules=True):
    """A cases.RunSetup for a Tier 2 case, from the Tier 2 cache only (CacheMiss otherwise: no solve, no
    write). R holds rules2.RuleParams2 per plan, rebuilt from the cached arrays; with_rules=False skips that
    (the truth cells need only the strategies)."""
    check_refused(case_id)
    blob, why = read_blob(case_id)
    if blob is None:
        raise cases.CacheMiss(f"{case_id}: {why}")
    doc = cases.get_doc(case_id)
    core = OwlCore(cases.check_supported(doc), "rules")
    R, info = {}, {}
    if with_rules:
        built = built_plan(core)
        opts = core._options()
        for w in PLANS:
            view = PlanView(blob["plan_arrays"][w], built, opts)
            R[w], facts = rules2.rule_params2(view, blob["target"], blob["xmax"])
            info[w] = plan_info2(view, R[w])
            info[w].update(facts)
            info[w]["plan_extra"] = "plan_arrays"
            if w == "optimized" and blob.get("settle_info") is not None:
                info[w]["settle"] = blob["settle_info"]
    meta = {"tier": "2", "mapping": "tier2", "key": blob["key"], "date": blob["date"],
            "tier2_rev": rules2.TIER2_REV, "reversed": case_id.endswith(REV)}
    return cases.RunSetup(case_id, blob["doc_hash"], core, blob["target"], blob["horizon"], blob["year0"],
                          blob["xmax"], R, blob["strategies"], info, from_cache=True,
                          plan_arrays=blob["plan_arrays"], meta=meta, code_rev=blob["code_rev"])


def tier2_from_tier1_cache(case_id):
    """(checks E8) Tier 2 rule parameters of a married-manifest case whose Tier 1 setup is cached (no solve):
    rules2.rule_params2 on a PlanView of the cached plan arrays. Returns (Tier 1 RunSetup, {plan: R2},
    {plan: Tier 1 Params rebuilt from the same view}) - the last is compared with the cached Tier 1 Params to
    validate the view."""
    import replay_base as rb

    rs = cases.load_run_setup(case_id, require_cache=True)
    built = built_plan(rs.core)
    opts = rs.core._options()
    R2, P1 = {}, {}
    for w in PLANS:
        view = PlanView(rs.plan_arrays[w], built, opts)
        R2[w], _ = rules2.rule_params2(view, rs.target, rs.xmax)
        P1[w] = rb.params_from_plan(view, rs.target)
    return rs, R2, P1
