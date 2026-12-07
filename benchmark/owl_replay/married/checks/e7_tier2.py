"""Check E7, Tier 2 part (married/design.md E, review item 32): Owl pinned to Tier 2 V0's per-person decisions on
the mean path, for two two-holder couples (tests_couple and modest_couple), both plans.

As checks/e7_owl_pinned.py (its Owl patch, solve and bars are imported), with the pins taken per person from
rules2.replay_v2 instead of from a holder: every conversion x_in_n[i, n] and every withdrawal w_in_n[i, j, n] of
V0 on the plan's own rates is pinned on person i (rothXfixed_in and the w bounds), the deceased's flows from n_d
on included (0). Only spending and the deposits (Owl's own eta split) are left to Owl. Owl's loop is seeded with
V0's Medicare premiums. Two kinds of pin get a 5-cent range [v - 0.05, v] instead of a point, because Owl stores
its plan in cents and the replay's mean path matches it to cents: a withdrawal that empties its account, and a
Roth withdrawal that leaves the account within 5 cents of Owl's Roth maturation floor (the five-year rule on the
person's own conversions, rules2.roth_floor2; Owl's plan often sits exactly on it). A Roth withdrawal below the
floor by more than 5 cents (the replay tracks the floor, it does not enforce it) widens its range by the breach,
which is reported (roth_floor_breach_max). Three solves: loop with bequest floor 0, loop with floor 99.9% of V0's heirs, and exact
(Owl's exact tax families inside the LP) with that floor. Pass: on the exact solve Owl's first-year spending is
within $25 of the need, and the document has no conversions before year 0.
Setups from the Tier 2 cache (cases2.load_run_setup2: no solve of the setup). Under the CPU lock, 4 workers.
Output: checks/out/e7_tier2.json
usage: e7_tier2.py [--workers 4]
"""

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import mcommon as mc
import numpy as np

import grid
import e7_owl_pinned as e7

CASES = ("tests_couple", "modest_couple")
BAR = e7.BAR


def run(job):
    cid, w = job
    import cases
    import cases2
    import rules2

    grid.pin_date(cases)
    e7._patch_owl()
    np.seterr(all="ignore")
    rs = cases2.load_run_setup2(cid)
    a = rs.plan_arrays[w]
    R = rs.R[w]
    N = R.P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    o = rules2.replay_v2(R, mean, rules2.VARIANTS2["V0"], detail=True)
    heirs = float(o["bequest_real"][0])
    X = np.array(o["x_in_n"][0], float)
    I = X.shape[0]
    Ret, _ = rules2.returns2(R.P, mean)
    W = {}
    n_drained = n_roth_tight = 0
    breach = 0.0
    for i in range(I):
        for n in range(N):
            F = float(rules2.roth_floor2(R, Ret, o["x_in_n"], i, n)[0])
            for j in range(4):
                v = float(o["w_in_n"][0, i, j, n])
                avail = float(o["bal_in_n"][0, i, j, n]) - (X[i, n] if j == 1 else 0.0)
                lo = None
                if v > 0 and v >= avail - 0.01:
                    lo = max(0.0, v - 0.05)
                    n_drained += 1
                if j == 2 and v > 0 and F > 0:
                    slack = float(o["bal_in_n"][0, i, 2, n]) - v - F
                    if slack < 0.05:
                        breach = max(breach, -slack)
                        lo = max(0.0, min(lo if lo is not None else v, v - 0.05 - max(0.0, -slack)))
                        n_roth_tight += 1
                W[(i, j, n)] = (lo, v) if lo is not None else v
    seed = o["med_n"][0]
    row = {"case": cid, "plan": w, "need": rs.target, "replay_success": bool(o["success"][0]),
           "replay_heirs": mc.r2(heirs), "owl_plan_heirs": mc.r2(a["bequest"]),
           "most_negative_pin": mc.r2(min(min(e7._mid(v) for v in W.values()), float(X.min())), 4),
           "range_pins": {"drained_account": n_drained, "roth_floor_tight": n_roth_tight},
           "roth_floor_breach_max": mc.r2(breach, 4),
           "pins": {"conversions_nonzero": int(np.sum(np.abs(X) > 0)),
                    "withdrawals_nonzero": int(sum(e7._mid(v) != 0 for v in W.values())),
                    "per_person_conversions": [mc.r2(v) for v in X.sum(1)],
                    "plan_per_person_conversions": [mc.r2(v) for v in np.asarray(a["x_in"])[:, :N].sum(1)]},
           "n_d": int(R.P.n_d), "i_d": int(R.P.i_d)}
    for tag, floor, extra in (("floor0", 0.0, None), ("floor_heirs", 0.999 * heirs, None),
                              ("exact_floor_heirs", 0.999 * heirs, e7.EXACT)):
        r = e7.owl_solve(rs, a, X.copy(), W, seed, floor, extra)
        row[tag] = {k: v for k, v in r.items() if k not in ("g0", "bequest")}
        if "g0" in r:
            row[tag]["owl_g0_minus_need"] = mc.r2(r["g0"] - rs.target)
            row[tag]["owl_bequest"] = mc.r2(r["bequest"])
            row[tag]["heirs_diff_pct"] = mc.r2(100 * (heirs / r["bequest"] - 1), 4) if r["bequest"] else None
    g = row["exact_floor_heirs"].get("owl_g0_minus_need")
    row["past_conversions_zero"] = not np.any(row["floor0"].get("past_conversions", [[0]]))
    row["pass"] = bool(g is not None and abs(g) <= BAR and row["past_conversions_zero"])
    row["loop_pass"] = bool(row["floor_heirs"].get("owl_g0_minus_need") is not None
                            and abs(row["floor_heirs"]["owl_g0_minus_need"]) <= BAR)
    return row


def main(argv):
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
    jobs = [(c, w) for c in CASES for w in ("optimized", "base")]
    t0 = time.perf_counter()
    res = {}
    with grid.cpu_lock("married E7 Tier 2"):
        with ProcessPoolExecutor(workers, initializer=grid.drop_inherited_lock) as ex:
            for row in ex.map(run, jobs):
                res[f"{row['case']} {row['plan']}"] = row
                f0, f1, f2 = row["floor0"], row["floor_heirs"], row["exact_floor_heirs"]
                print(row["case"], row["plan"], "PASS" if row["pass"] else "FAIL", "floor0", f0.get("status"),
                      f0.get("owl_g0_minus_need"), "| floor", f1.get("status"), f1.get("owl_g0_minus_need"),
                      f1.get("heirs_diff_pct"), "| exact", f2.get("status"), f2.get("owl_g0_minus_need"),
                      f2.get("heirs_diff_pct"), f2.get("solve_s"), flush=True)
    rows = list(res.values())

    def rng(tag):
        v = [r[tag].get("owl_g0_minus_need") for r in rows if r[tag].get("owl_g0_minus_need") is not None]
        return [min(v), max(v)] if v else None

    summ = {"cells": len(rows), "pass": sum(r["pass"] for r in rows),
            "exact_floor_heirs_g0_minus_need_range": rng("exact_floor_heirs"),
            "floor_heirs_g0_minus_need_range": rng("floor_heirs"), "floor0_g0_minus_need_range": rng("floor0"),
            "loop_floor_heirs_within_bar": sum(r["loop_pass"] for r in rows),
            "not_solved": [f"{k} {t}" for k, r in res.items() for t in ("floor0", "floor_heirs", "exact_floor_heirs")
                           if r[t].get("status") != "solved"],
            "past_conversions_all_zero": all(r["past_conversions_zero"] for r in rows),
            "wall_s": round(time.perf_counter() - t0, 1)}
    ok = summ["pass"] == summ["cells"]
    import rules2

    out = {"check": "E7 Tier 2", "ok": ok, "tier2_rev": rules2.TIER2_REV, "bar_usd": BAR, "date_pin": mc.DATE_PIN, "summary": summ,
           "failing": [k for k, r in res.items() if not r["pass"]], "cells": res}
    print(summ, "ok:", ok, "->", mc.jdump(out, "e7_tier2.json"), flush=True)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main(sys.argv[1:])
