"""Ground truth: Owl as committed (no patch), per path, exactly as OwlCore.simulate computes it.

usage: truth.py <bank> <case,case,...>      bank: mc100 | s2002x200

For each case and plan (optimized = settled optimum, base = plan as it stands), calls
core.simulate(strategy, BASE scenario, bank, OWL_SIMULATOR_CARRY) unchanged, and records every
batch of path solves it makes (core._many is wrapped on the instance, read-only): the main
maxSpending batch, the maxBequest heirs batch on funded paths, and the three stress batches
(healthcare, early, inflation) on the first quarter of the paths.
Also Owl on its own mean-rate path with the same pins (maxSpending, and maxBequest at the need).
Output: out/truth_<bank>_<case>.npz and .json
"""

import json
import sys
import time

from cases import OUT, OWL_SIMULATOR_CARRY, Setup, market_set, np
from analyst_agent.engines.owl import market

KINDS = ["spending", "bequest", "stress_healthcare", "stress_early", "stress_inflation"]


def run(case: str, bank: str):
    s = Setup(case)
    core = s.core
    calls = []
    orig = core._many

    def recording(template, path_rates, objective, options):
        t = time.perf_counter()
        out = orig(template, path_rates, objective, options)
        calls.append({"objective": objective, "values": [None if v is None else float(v) for v in out],
                      "wall_s": time.perf_counter() - t})
        return out

    core._many = recording
    bankobj = market.bank_for(market_set(bank), core.horizon())
    arrays, meta = {}, {"case": case, "bank": bank, "target": s.target, "horizon": core.horizon()}
    for which in ("optimized", "base"):
        strategy, plan = s.plan(which)
        calls.clear()
        t = time.perf_counter()
        res = core.simulate(strategy, s.scenario, bankobj, OWL_SIMULATOR_CARRY)
        wall = time.perf_counter() - t
        assert len(calls) == 5, len(calls)
        success = res.per_path["success"]
        arrays[f"{which}_spending"] = res.per_path["spending"]
        arrays[f"{which}_success"] = success
        arrays[f"{which}_heirs"] = res.per_path["net_to_heirs"]
        for k, c in zip(KINDS[2:], calls[2:], strict=True):
            arrays[f"{which}_{k}"] = np.array([v or 0.0 for v in c["values"]])
        # Owl's bequest solves that returned None on funded paths (infeasible at the need)
        none_beq = sum(v is None for v in calls[1]["values"])
        # mean path, same pins as the simulation
        template = core.build(s.scenario)
        core.pins(strategy, OWL_SIMULATOR_CARRY)(template)
        mean = s.mean_rates()[0]
        g_mean = core._on_path(template, mean, "maxSpending", core._spending_options())
        h_mean = core._on_path(template, mean, "maxBequest", core._bequest_options())
        meta[which] = {
            "figures": res.figures,
            "wall_s": round(wall, 2),
            "batch_wall_s": [round(c["wall_s"], 2) for c in calls],
            "batch_sizes": [len(c["values"]) for c in calls],
            "bequest_none_on_funded": int(none_beq),
            "mean_path_owl_maxSpending": g_mean,
            "mean_path_owl_maxBequest_at_need": h_mean,
            "deterministic_plan_bequest": float(plan.bequest),
            "deterministic_plan_g0": float(plan.g_n[0]),
        }
        print(f"{case} {bank} {which}: {wall:.1f}s {res.figures}", flush=True)
    np.savez(f"{OUT}/truth_{bank}_{case}.npz", **arrays)
    with open(f"{OUT}/truth_{bank}_{case}.json", "w") as f:
        json.dump(meta, f, indent=1, default=float)


if __name__ == "__main__":
    bank = sys.argv[1]
    for case in sys.argv[2].split(","):
        run(case, bank)
