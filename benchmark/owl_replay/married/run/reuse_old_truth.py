"""Reuse the saved Owl truth in replay_scope/rules/out/truth_mc100_<case>.{json,npz} (Owl as
committed, base scenario, mc100, OwlCore.simulate unchanged) as CFG=today truth cells, but only
where the configuration matches the broad run's: same target and horizon, and both plans'
deterministic bequest bit-identical to the broad run's setup cache (so the same strategies).
Writes raw/truth/<case>/<plan>__base__mc100__owl-today.json in truth_cell.py's format, with
"reused_from". No CPU-heavy work. Light: run without the lock.
"""

import json
import os
import pickle
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402

OLD = os.path.join(grid.SCR, "replay_scope", "rules", "out")
CASES7 = ["demo", "widow72_FL", "modest_single", "torpedo_single", "late_claim_62_70", "other_inc_single",
          "demo_ns58"]


def main():
    sys.path.insert(0, grid.RULES)
    import replay_base  # noqa: F401  for unpickling
    import rules  # noqa: F401

    report = {}
    for c in CASES7:
        old = json.load(open(os.path.join(OLD, f"truth_mc100_{c}.json")))
        arr = np.load(os.path.join(OLD, f"truth_mc100_{c}.npz"))
        blob = pickle.load(open(os.path.join(grid.RULES, "out", "setup_cache", f"{c}.pkl"), "rb"))
        checks = {"target": old["target"] == blob["target"], "horizon": old["horizon"] == blob["horizon"]}
        for p in grid.PLANS:
            checks[f"{p}_bequest_bit_identical"] = old[p]["deterministic_plan_bequest"] == blob["plan_info"][p]["bequest_real"]
        ok = all(checks.values())
        report[c] = {"config_matches": ok, "checks": checks}
        if not ok:
            continue
        T = old["target"]
        for p in grid.PLANS:
            path = grid.truth_path(c, p, "base", "mc100", "today")
            if os.path.exists(path):
                continue
            success = arr[f"{p}_success"].astype(int).tolist()
            o = {"case": c, "plan": p, "scenario": "base", "bank": "mc100", "owl_cfg": "today", "target": T,
                 "status": "ok", "figures": old[p]["figures"], "n_paths": len(success),
                 "per_path": {"success": success, "spending": arr[f"{p}_spending"].tolist(),
                              "heirs": arr[f"{p}_heirs"].tolist(),
                              "bequest_infeasible_on_funded": int(old[p]["bequest_none_on_funded"])},
                 "stress_per_path": {k: {"spending": arr[f"{p}_{k}"].tolist(),
                                         "success": [int(x >= T * (1 - 1e-6)) for x in arr[f"{p}_{k}"]]}
                                     for k in ("stress_healthcare", "stress_early", "stress_inflation")},
                 "wall_s": old[p]["wall_s"],
                 "reused_from": f"replay_scope/rules/out/truth_mc100_{c}.json and .npz (rules/truth.py, "
                                "Owl as committed, computed 2026-12-06 12:2x)",
                 "reuse_checks": checks}
            grid.write_json(path, o)
    grid.write_json(os.path.join(grid.RAW, "checks", "reused_truth_today.json"), report)
    grid.log(f"reused CFG=today truth: {sum(r['config_matches'] for r in report.values())} of {len(report)} cases match")


if __name__ == "__main__":
    main()
