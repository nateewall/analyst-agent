"""(full grid) Diagnostic for the E7 cells that failed (checks/out/full_e7_owl_pinned.json "failing"). Not a gate and
not a change to E7: E7's result stands as recorded. For each failing cell, E7's exact solve (Owl's exact tax families,
maxSpending) is repeated with
  - the bequest floor at E7's 99.9% of V0's heirs and at 99.999% (the 0.1% floor slack: on a large bequest Owl can
    move 0.1% of the heirs into spending; the M1 base cells end at the floor exactly), and
  - every withdrawal pin widened to a band of +-d around V0's value, d = 0 (E7 as run), $0.05 and $1 (the S2 cells
    are infeasible with exact pins: V0's one-holder RMD and last-year draws sit cents off Owl's per-person bounds).
Owl solves under the CPU lock, 4 workers. Output: checks/out/full_e7_relaxed_diag.json."""
import copy
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc  # noqa: E402
import numpy as np  # noqa: E402
import grid  # noqa: E402
import rules  # noqa: E402
import e7_owl_pinned as e7  # noqa: E402

FLOORS = (0.999, 0.99999)
WIDTHS = (0.0, 0.05, 1.0)


def widen(W, d):
    if d == 0.0:
        return W
    out = {}
    for k, v in W.items():
        lo, hi = (v, v) if not isinstance(v, tuple) else v
        out[k] = (max(0.0, lo - d), hi + d)
    return out


def run(job):
    key = job
    cid, w = key.rsplit(" ", 1)
    grid.pin_date(mc.cases)
    e7._patch_owl()
    rs = mc.rs(cid)
    a = rs.plan_arrays[w]
    R = rs.R[w]
    N = R.P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    o = rules.replay_v(R, mean, e7.V0, rules.PRIMARY, detail=True)
    heirs = float(o["bequest_real"][0])
    X, W, _ = e7.pins_for(a, R, o)
    seed = o["med_n"][0]
    res = {"case": key, "need": mc.r2(rs.target), "replay_heirs": mc.r2(heirs), "solves": {}}
    for f in FLOORS:
        for d in WIDTHS:
            t = time.perf_counter()
            r = e7.owl_solve(rs, a, copy.deepcopy(X), widen(W, d), seed, f * heirs, e7.EXACT)
            s = {"status": r["status"], "convergence": r.get("convergence"), "s": round(time.perf_counter() - t, 1)}
            if "g0" in r:
                s["owl_g0_minus_need"] = mc.r2(r["g0"] - rs.target)
                s["heirs_diff_pct"] = mc.r2(100 * (heirs / r["bequest"] - 1), 4) if r["bequest"] else None
                s["w_pinned_back_max"] = mc.r2(r["w_pinned_back"], 4)
            res["solves"][f"floor {f} width {d}"] = s
    return res


def main():
    e = json.load(open(f"{mc.OUT}/full_e7_owl_pinned.json"))
    jobs = list(e["failing"])
    rows = []
    with grid.cpu_lock("married full E7 relaxed diagnostic"):
        with ProcessPoolExecutor(4) as ex:
            for r in ex.map(run, jobs):
                rows.append(r)
                print(r["case"], {k: (v["status"], v.get("owl_g0_minus_need"), v.get("heirs_diff_pct"))
                                  for k, v in r["solves"].items()}, flush=True)

    def within(r, key):
        s = r["solves"][key]
        return s.get("owl_g0_minus_need") is not None and abs(s["owl_g0_minus_need"]) <= e7.BAR

    summ = {k: sum(within(r, k) for r in rows) for k in rows[0]["solves"]} if rows else {}
    out = {"check": "full grid: E7 failing cells re-solved with a tighter bequest floor and widened pins (diagnostic, "
                    "not a gate; E7's own result stands)", "date_pin": mc.DATE_PIN, "bar_usd": e7.BAR,
           "cells": len(rows), "within_bar_by_setting": summ, "rows": rows}
    print(summ, "->", mc.jdump(out, "full_e7_relaxed_diag.json"))


if __name__ == "__main__":
    main()
