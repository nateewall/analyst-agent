"""When do the top-up departures happen? Every mc100 cell (52 cases x 2 plans x 10 scenarios), main replay only,
V0 and V7 (and V6), from the setup cache with the date pinned to 2026-12-06. No Owl solve and no change to
broad/rules: rules._record is wrapped in this process to read the year's arrays, then the original runs.

For every path-year it reads three start-of-year conditions:
- tx_gone: the path's taxable account is empty (<= $1) while the plan draws from taxable that year
  (the broad run's 'share_on_empty_taxable' condition: the plan's taxable draw > $1);
- L0: the income cap's room L for more pre-tax is <= $1 (the cap already binds, or the shares sit at it);
- cap_cut: the income cap cut pre-tax outflow this year (cut + withdrawal cut > $1).
and counts, per path, the years and real dollars of:
- roth_while_pretax_left (as rules._record: Roth drawn > $1 while pre-tax top-up room > $1 is left)
- topup_pretax_over_cap (pre-tax top-up above L), topup_roth, topup_pretax
split by tx_gone (yes/no). The replay's success and lifetime tax are checked against the grid cells.
Writes data/attrib_paths.parquet (one row per path x variant) and data/attrib_check.json.
Run under the CPU lock: flock <scratch>/perf/cpu.lock python c_attrib.py
"""

import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "checks"))
from tchk_common import cases, ok_cases, rules, setup  # noqa: E402

from tu_common import DATA, KEY, SCEN, load  # noqa: E402

EPS = rules.EPS
ACC = {}


def _wrap():
    orig = rules._record

    def rec(C, Y, V, s, g, w, x, d, spend, need, fail, info):
        P, n, b = Y.P, Y.n, Y.b
        real = 1.0 / g
        take, rooms = info["take"], info["rooms"]
        tx_gone = (P.w_plan[0, n] > EPS) & (b[:, 0] <= EPS)
        L0 = info["L"] <= EPS
        cut = (info["cut"] + info["wcut"]) > EPS
        rw = (take[:, 2] > EPS) & ((rooms[:, 1] - take[:, 1]) > EPS)
        in_room = np.minimum(take[:, 1], info["L"])
        over = take[:, 1] - in_room
        ev = {"rwpl": (rw, take[:, 2]), "over_cap": (over > EPS, over), "roth": (take[:, 2] > EPS, take[:, 2]),
              "pretax": (take[:, 1] > EPS, take[:, 1]), "topup": (info["E"] > EPS, info["E"])}
        A = ACC
        for nm, cond in (("txgone", tx_gone), ("txok", ~tx_gone)):
            A[f"years_{nm}"] += cond
            for e, (m, usd) in ev.items():
                mm = m & cond
                A[f"{e}_{nm}_years"] += mm
                A[f"{e}_{nm}_usd"] += np.where(mm, usd * real, 0.0)
        for e, (m, usd) in ev.items():
            A[f"{e}_L0_years"] += m & L0
            A[f"{e}_cut_years"] += m & cut
        A["years_L0"] += L0
        A["years_cut"] += cut
        return orig(C, Y, V, s, g, w, x, d, spend, need, fail, info)

    rules._record = rec


def reset(Pn):
    ACC.clear()
    for nm in ("txgone", "txok"):
        ACC[f"years_{nm}"] = np.zeros(Pn, int)
        for e in ("rwpl", "over_cap", "roth", "pretax", "topup"):
            ACC[f"{e}_{nm}_years"] = np.zeros(Pn, int)
            ACC[f"{e}_{nm}_usd"] = np.zeros(Pn)
    for e in ("rwpl", "over_cap", "roth", "pretax", "topup"):
        ACC[f"{e}_L0_years"] = np.zeros(Pn, int)
        ACC[f"{e}_cut_years"] = np.zeros(Pn, int)
    ACC["years_L0"] = np.zeros(Pn, int)
    ACC["years_cut"] = np.zeros(Pn, int)


def main():
    t0 = time.perf_counter()
    _wrap()
    stored = load("paths_mc100", columns=[*KEY, "variant", "success", "lifetime_tax"])
    stored = stored[stored.scenario.isin(SCEN)].set_index([*KEY, "variant"]).sort_index()
    frames = []
    ids = sys.argv[sys.argv.index("--cases") + 1].split(",") if "--cases" in sys.argv else ok_cases()
    for case in ids:
        rs = setup(case)
        for scen in SCEN:
            rates, R, _ = cases.scenario_inputs(rs, scen, "mc100")
            for plan in ("optimized", "base"):
                Rp = R[plan]
                for var in ("V0", "V6", "V7"):
                    reset(len(rates))
                    C = rules.Counters(len(rates), Rp.P.N)
                    r = rules.replay_v(Rp, rates, rules.VARIANTS[var], rules.PRIMARY, C=C)
                    d = {"case": case, "plan": plan, "scenario": scen, "path": np.arange(len(rates)), "variant": var,
                         "success": r["success"].astype(np.int8), "lifetime_tax": np.round(r["lifetime_tax"], 2),
                         "horizon": Rp.P.N}
                    d.update({k: v.copy() for k, v in ACC.items()})
                    frames.append(pd.DataFrame(d))
        print(case, round(time.perf_counter() - t0, 1), flush=True)
    A = pd.concat(frames, ignore_index=True)
    A.to_parquet(os.path.join(DATA, "attrib_paths.parquet"))
    m = A.set_index([*KEY, "variant"]).sort_index().join(stored, rsuffix="_grid", how="left")
    out = {"rows": int(len(A)), "success_mismatches": int((m.success != m.success_grid).sum()),
           "tax_max_abs_diff": float((m.lifetime_tax - m.lifetime_tax_grid).abs().max()),
           "wall_s": round(time.perf_counter() - t0, 1)}
    out["ok"] = out["success_mismatches"] == 0 and out["tax_max_abs_diff"] < 0.006
    with open(os.path.join(DATA, "attrib_check.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
