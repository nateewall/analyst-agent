"""Part 5: engine time of a run whose simulator is the replay, plus the tail check.

usage: CFG=F03|today latency.py <bank> <case> [reps]

Each rep, a fresh OwlCore (imports excluded, timed separately):
  A. optimum: OwlCore.settle on the base scenario (2 Owl solves), as the optimizer does;
  B. base schedule: the plan as it stands solved once with zero conversions pinned (1 solve);
  C. replay parameters for both plans; the bank's paths;
  D. the seven figures for both plans from replays: rp.figures(with_spending=False) (success,
     heirs, the 3 stress tests on the first quarter of paths) plus followup.py's cheap
     bisection (10 steps, failing paths only) for sustainable spending and shortfall
     -> FIRST ANSWER (what the run shows today, from a replay);
  E. the tail ranking: S3 = replay sustainable spending, 12-step bisection on [0, 4 x need],
     every path, both plans; bottom and top 10%;
  F. the tail check: per plan, Owl maxSpending on the tail paths and maxBequest at the need on
     the tail paths Owl funds, through the adapter's _many (vpatch CFG).
Output: out/latency_<cfg>_<bank>_<case>.json
"""

import json
import sys
import time

T_IMPORT = time.perf_counter()
from tcommon import OUT, PLANS, np, rp, sustainable, tails, market_set  # noqa: E402  first: vpatch
import vpatch  # noqa: E402
import vcases  # noqa: E402
from analyst_agent.counterfactual import BASE, Carry, StrategyForm  # noqa: E402
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402

IMPORT_S = time.perf_counter() - T_IMPORT
BANK, CASE = sys.argv[1], sys.argv[2]
REPS = int(sys.argv[3]) if len(sys.argv) > 3 else 2


def cheap_spending(P, rates, success):
    """followup.py's spending_figures, verbatim logic: 10 steps on failing paths only."""
    target = P.need_real
    spending = np.full(len(rates), np.nan)
    idx = np.flatnonzero(~success)
    lo, hi = np.zeros(len(idx)), np.full(len(idx), target)
    sub = rates[idx]
    for _ in range(10):
        mid = 0.5 * (lo + hi)
        ok = rp.replay(P, sub, need_real=mid)["success"]
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    spending[idx] = lo
    spending[success] = target
    short = np.clip((target - spending[~success]) / target, 0, 1)
    return {"shortfall_severity": float(np.median(short)) if (~success).any() else 0.0,
            "sustainable_spending": float(np.quantile(spending, 0.10))}


def one_run():
    t = {}
    t0 = time.perf_counter()
    core = OwlCore(OwlCase.from_document(vcases.CASES[CASE]()), "latency")
    sc = market.owl_library().resolve(BASE)
    need = core.target()
    sol = core.settle(lambda: core.build(sc))
    t["A_optimum_s"] = time.perf_counter() - t0
    tb = time.perf_counter()
    base_strategy = core.as_it_stands()
    base = core.solve(core.build(sc), pins=core.pins(base_strategy, Carry(StrategyForm.SCHEDULE)))
    t["B_base_schedule_s"] = time.perf_counter() - tb
    tc = time.perf_counter()
    P = {"optimized": rp.params_from_plan(sol.plan, need), "base": rp.params_from_plan(base.plan, need)}
    strategies = {"optimized": core.strategy(sol, "Recommended", "recommended", BASE), "base": base_strategy}
    rates = market.paths(sc, market.bank_for(market_set(BANK), core.horizon()), core.horizon())
    t["C_params_paths_s"] = time.perf_counter() - tc
    td = time.perf_counter()
    figures = {}
    for w in PLANS:
        f = rp.figures(P[w], rates, with_spending=False)
        success = rp.replay(P[w], rates)["success"]
        f.update(cheap_spending(P[w], rates, success))
        figures[w] = f
    t["D_seven_figures_both_s"] = time.perf_counter() - td
    t["first_answer_s"] = time.perf_counter() - t0
    te = time.perf_counter()
    sets = {}
    for w in PLANS:
        sr = sustainable(P[w], rates, hi_mult=4.0, iters=12)
        sets[w] = np.union1d(*tails(sr))
    t["E_tail_ranking_both_s"] = time.perf_counter() - te
    tf = time.perf_counter()
    counts = {}
    for w in PLANS:
        template = core.build(sc)
        core.pins(strategies[w], OWL_SIMULATOR_CARRY)(template)
        idx = sets[w]
        so = np.array([v or 0.0 for v in core._many(template, list(rates[idx]), "maxSpending", core._spending_options())])
        funded = idx[so >= need * (1 - 1e-6)]
        core._many(template, list(rates[funded]), "maxBequest", core._bequest_options())
        counts[w] = {"spending_solves": int(len(idx)), "heirs_solves": int(len(funded))}
    t["F_tail_check_both_s"] = time.perf_counter() - tf
    t["total_s"] = time.perf_counter() - t0
    return {k: round(v, 3) for k, v in t.items()}, figures, counts


runs = [one_run() for _ in range(REPS)]
timings = [r[0] for r in runs]
med = {k: round(float(np.median([x[k] for x in timings])), 3) for k in timings[0]}
out = {"cfg": vpatch.describe(), "bank": BANK, "case": CASE, "import_s": round(IMPORT_S, 2), "reps": REPS,
       "median": med, "runs": timings, "figures": runs[0][1], "tail_solves": runs[0][2]}
print(json.dumps({"cfg": vpatch.CFG, "bank": BANK, "case": CASE, "median": med, "tail_solves": runs[0][2]}), flush=True)
with open(f"{OUT}/latency_{vpatch.CFG}_{BANK}_{CASE}.json", "w") as f:
    json.dump(out, f, indent=1, default=float)
