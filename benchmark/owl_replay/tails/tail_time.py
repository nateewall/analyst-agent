"""Part 3 (and the Owl values for part 2): the tail check, timed.

usage: CFG=today|F03 tail_time.py <bank> <case> [reps] [shock]
  bank   mc100 | s2002x200 | s1001x1000
  shock  none (default) | social_security_cut | higher_inflation | early_drop   (part 4)

For each plan (base = plan as it stands, optimized = settled optimum):
  1. replay every path (perf/replay/replay.py, mode "fallback"), rank by S3 = replay sustainable
     spending (12-step bisection on [0, 4 x need]); bottom 10% and top 10% of paths;
  2. Owl re-solves on those paths exactly as OwlCore.simulate does a path (the same template,
     pins = OWL_SIMULATOR_CARRY, the same options): maxSpending on every tail path, then
     maxBequest at the need on the tail paths Owl funds (the heirs solves).
Timed with time.perf_counter: the replay ranking, each Owl batch, and the whole tail check.
Owl batches run through the adapter's _many as patched by vpatch (CFG=today: the adapter's
4-thread pool, Owl as committed; F03: warm start + relTol 1e-3 + 4-process fork pool).
Output: out/tail_<cfg>_<bank>_<case>[_<shock>].json and .npz
"""

import dataclasses
import json
import sys
import time

from tcommon import OUT, PLANS, Setup, np, rp, sustainable, tails  # first: imports vpatch (CFG)
import vpatch  # noqa: E402
from analyst_agent.engines.owl import market
from analyst_agent.engines.owl.core import EARLY_SHOCK, EARLY_YEARS

BANK, CASE = sys.argv[1], sys.argv[2]
REPS = int(sys.argv[3]) if len(sys.argv) > 3 else 1
SHOCK = sys.argv[4] if len(sys.argv) > 4 else "none"
CFG = vpatch.CFG


def shocked(s):
    """(scenario for the Owl template, rates, replay params per plan) under the shock."""
    lib = market.owl_library()
    if SHOCK in ("none", "early_drop"):
        scen = s.base_scenario
    else:
        scen = lib.resolve(SHOCK)
    R = s.rates(BANK, scenario=scen)
    P = dict(s.P)
    if SHOCK == "early_drop":
        R = R.copy()
        R[:, :EARLY_YEARS, 0] += EARLY_SHOCK
    if SHOCK == "social_security_cut":
        # the plan's schedule is unchanged (the strategy is fixed); only the benefits change
        zeta = s.core.build(scen).zeta_in[0, : s.P["base"].N].copy()
        P = {w: dataclasses.replace(p, zeta=zeta) for w, p in P.items()}
    if SHOCK == "faster_healthcare_costs":
        excess = (1.02) ** np.arange(s.P["base"].N)
        P = {w: dataclasses.replace(p, med_excess=p.med_excess * excess) for w, p in P.items()}
    return scen, R, P


def run_once():
    t_all = time.perf_counter()
    s = Setup(CASE)
    t_setup = time.perf_counter() - t_all
    core = s.core
    scen, R, P = shocked(s)
    need = s.target
    out = {"case": CASE, "bank": BANK, "shock": SHOCK, "cfg": vpatch.describe(), "target": need, "n_paths": len(R),
           "setup_s": round(t_setup, 3)}
    arrays = {}
    tail_total = 0.0
    for w in PLANS:
        rec = {}
        t = time.perf_counter()
        base_run = rp.replay(P[w], R, mode="fallback")
        sr = sustainable(P[w], R, hi_mult=4.0, iters=12)
        bot, top = tails(sr)
        rec["replay_rank_s"] = round(time.perf_counter() - t, 3)
        idx = np.union1d(bot, top)
        t0 = time.perf_counter()
        template = s.template(w, scen)
        t = time.perf_counter()
        so = np.array([v or 0.0 for v in core._many(template, list(R[idx]), "maxSpending", core._spending_options())])
        rec["owl_spending_s"] = round(time.perf_counter() - t, 3)
        rec["owl_spending_solves"] = int(len(idx))
        funded = idx[so >= need * (1 - 1e-6)]
        t = time.perf_counter()
        beq = core._many(template, list(R[funded]), "maxBequest", core._bequest_options())
        rec["owl_heirs_s"] = round(time.perf_counter() - t, 3)
        rec["owl_heirs_solves"] = int(len(funded))
        rec["owl_heirs_infeasible"] = int(sum(b is None for b in beq))
        rec["tail_check_s"] = round(time.perf_counter() - t0, 3)
        tail_total += time.perf_counter() - t0
        heirs = np.zeros(len(R))
        heirs[funded] = [b or 0.0 for b in beq]
        s_o = np.full(len(R), np.nan)
        s_o[idx] = so
        diags = [d for c in vpatch.CALLS[-2:] for d in c["diags"]]
        rec["owl_loop_iters_median"] = float(np.median([d.get("iters", 0) for d in diags])) if diags else None
        rec["replay_success"] = float(base_run["success"].mean())
        rec["replay_p10_sustainable"] = float(np.quantile(sr, 0.10))
        rec["replay_median_heirs"] = float(np.median(np.where(base_run["success"], base_run["bequest_real"], 0.0)))
        out[w] = rec
        arrays[f"{w}_bottom"], arrays[f"{w}_top"] = bot, top
        arrays[f"{w}_s_r"], arrays[f"{w}_s_o"] = sr, s_o
        arrays[f"{w}_W_r"] = base_run["bequest_real"]
        arrays[f"{w}_replay_success"] = base_run["success"]
        arrays[f"{w}_heirs_o"] = heirs
        arrays[f"{w}_owl_funded_mask"] = np.isin(np.arange(len(R)), funded)
    out["tail_check_both_plans_s"] = round(tail_total, 3)
    out["wall_s"] = round(time.perf_counter() - t_all, 3)
    return out, arrays


runs = []
for r in range(REPS):
    out, arrays = run_once()
    runs.append(out)
    print(f"{CFG} {BANK} {CASE} {SHOCK} rep{r}: tail check both plans {out['tail_check_both_plans_s']} s "
          f"(base {out['base']['tail_check_s']} = {out['base']['owl_spending_solves']} spend + {out['base']['owl_heirs_solves']} heirs; "
          f"opt {out['optimized']['tail_check_s']} = {out['optimized']['owl_spending_solves']} + {out['optimized']['owl_heirs_solves']}); "
          f"rank {out['base']['replay_rank_s']}+{out['optimized']['replay_rank_s']} s", flush=True)
tag = f"{CFG}_{BANK}_{CASE}" + ("" if SHOCK == "none" else f"_{SHOCK}")
summary = {"runs": runs, "tail_check_both_plans_s_median": float(np.median([x["tail_check_both_plans_s"] for x in runs]))}
with open(f"{OUT}/tail_{tag}.json", "w") as f:
    json.dump(summary, f, indent=1, default=float)
np.savez(f"{OUT}/tail_{tag}.npz", **arrays)
