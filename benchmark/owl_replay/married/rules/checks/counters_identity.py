"""Counters must not change any figure. For every variant, both plans, primary settings: the seven
figures, ties and every per-path array (success, tie, spending, heirs, first-fail year, worst
spending ratio, the three stress results) with counters off and on are compared for exact equality.
Cases: the 7 original cases and the two HSA cases on mc100 (base scenario), plus the two HSA cases
under social_security_cut, faster_healthcare_costs, tax_cuts_expire_early and stress_early.
Output: checks/out/counters_identity.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cases  # noqa: E402
import rules  # noqa: E402
from cases import np  # noqa: E402

KEYS = ("success", "tie", "spending", "heirs", "first_fail", "min_ratio", "stress_healthcare", "stress_early",
        "stress_inflation")
todo = [(c, "base") for c in cases.CASES + ["demo_hsa_early", "demo_hsa_medicare"]]
todo += [(c, sc) for c in ("demo_hsa_early", "demo_hsa_medicare")
         for sc in ("social_security_cut", "faster_healthcare_costs", "tax_cuts_expire_early", "stress_early")]
res, n_cells, n_same = {}, 0, 0
for case, sc in todo:
    rs = cases.load_run_setup(case)
    rates, R, _ = cases.scenario_inputs(rs, sc, "mc100")
    for w in ("optimized", "base"):
        for v, V in rules.VARIANTS.items():
            if V.optimized_only and w != "optimized":
                continue
            f0, e0, p0, _ = rules.figures_v(R[w], rates, V, rules.PRIMARY, per_path=True, counters=False)
            f1, e1, p1, c1 = rules.figures_v(R[w], rates, V, rules.PRIMARY, per_path=True, counters=True)
            same = f0 == f1 and e0 == e1 and all(np.array_equal(p0[k], p1[k]) for k in KEYS)
            n_cells += 1
            n_same += same
            res[f"{case}/{sc}/{w}/{v}"] = same
            if not same:
                print("DIFFERENT", case, sc, w, v, f0, f1, flush=True)
    print(case, sc, "done", n_same, "/", n_cells, flush=True)
res["SUMMARY"] = {"cells": n_cells, "identical": n_same}
json.dump(res, open(f"{HERE}/out/counters_identity.json", "w"), indent=1)
print(res["SUMMARY"])
