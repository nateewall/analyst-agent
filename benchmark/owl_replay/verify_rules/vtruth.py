"""Owl ground truth via core.simulate, unchanged; per-path batches recorded by wrapping core._many on the instance.
usage: vtruth.py <case> <bank>"""
import json, sys, time
from vsetup import OUT, OWL_SIMULATOR_CARRY, VSetup, np

case, bank = sys.argv[1], sys.argv[2]
s = VSetup(case)
core = s.core
calls = []
orig = core._many
def rec(template, path_rates, objective, options):
    t = time.perf_counter(); out = orig(template, path_rates, objective, options)
    calls.append((objective, [None if v is None else float(v) for v in out], time.perf_counter() - t)); return out
core._many = rec
arrays, meta = {}, {"case": case, "bank": bank, "target": s.target}
b = s.bank(bank)
for which in ("optimized", "base"):
    strat, plan = s.plan(which)
    calls.clear(); t = time.perf_counter()
    res = core.simulate(strat, s.scenario, b, OWL_SIMULATOR_CARRY)
    wall = time.perf_counter() - t
    arrays[f"{which}_spending"] = res.per_path["spending"]; arrays[f"{which}_success"] = res.per_path["success"]
    arrays[f"{which}_heirs"] = res.per_path["net_to_heirs"]
    for k, c in zip(("healthcare", "early", "inflation"), calls[2:]):
        arrays[f"{which}_stress_{k}"] = np.array([v or 0.0 for v in c[1]])
    meta[which] = {"figures": res.figures, "wall_s": round(wall, 2), "batches": [(c[0], len(c[1]), round(c[2], 2)) for c in calls],
                   "bequest_none_on_funded": sum(v is None for v in calls[1][1])}
    print(case, bank, which, round(wall, 1), res.figures, flush=True)
np.savez(f"{OUT}/truth_{bank}_{case}.npz", **arrays)
json.dump(meta, open(f"{OUT}/truth_{bank}_{case}.json", "w"), indent=1, default=float)
