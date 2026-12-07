"""Audit of the Tier 2 build, part 2 (under the CPU lock; writes only checks/audit_t2/out):
1. T4 attribution: rmd_over_cap_p1/p2 path-years on V0 mc100 base, both plans, every couple: how many path-years are
   counted for both spouses at once, the older spouse's share by path-years (what t2_summary's T4 reads) and by dollars.
2. VM2 after the household income cap: how much of VM2's moved conversion survives to the year's final conversion.
3. Roth early block against Owl's roth_early_basis row: the plan's own cumulative Roth withdrawals in the blocked years
   versus the starting Roth (what Owl would allow), so the block's strictness is visible."""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("OMP_NUM_THREADS", "1")

import mcommon as mc  # noqa: E402,F401
import numpy as np  # noqa: E402

import grid  # noqa: E402

np.seterr(all="ignore")


def t4(cid, w):
    import cases
    import cases2
    import rules2

    rs = cases2.load_run_setup2(cid)
    rates, R, _ = cases.scenario_inputs(rs, "base", grid.BANK_SMALL)
    R = R[w]
    P = R.P
    V = rules2.VARIANTS2["V0"]
    C = rules2.Counters2(len(rates), P.N)
    rules2.replay_v2(R, rates, V, C=C)
    ev = C.summary(V)["events"]
    o = int(P.age_order[0])
    y = 1 - o
    tot = ev["rmd_over_cap"]
    po, py = ev[f"rmd_over_cap_p{o + 1}"], ev[f"rmd_over_cap_p{y + 1}"]
    both = po["path_years"] + py["path_years"] - tot["path_years"]
    usd_o, usd_y = po["usd_real"], py["usd_real"]
    return {"rmd_over_cap_path_years": tot["path_years"], "older_py": po["path_years"], "younger_py": py["path_years"],
            "path_years_counted_for_both": int(both),
            "older_share_by_path_years": (po["path_years"] / (po["path_years"] + py["path_years"])
                                          if po["path_years"] + py["path_years"] else None),
            "older_share_by_usd": usd_o / (usd_o + usd_y) if usd_o + usd_y else None,
            "rmd_first_year_by_person": [int(np.flatnonzero(P.rho[i] > 0)[0]) if np.any(P.rho[i] > 0) else None
                                         for i in range(2)],
            "older": o, "n_d": int(P.n_d)}


def vm2(cid):
    import cases
    import cases2
    import rules2

    rs = cases2.load_run_setup2(cid)
    rates, R, _ = cases.scenario_inputs(rs, "base", grid.BANK_SMALL)
    R = R["optimized"]
    out = {}
    res = {}
    for v in ("V0", "VM2"):
        V = rules2.VARIANTS2[v]
        C = rules2.Counters2(len(rates), R.P.N)
        o = rules2.replay_v2(R, rates, V, detail=True, C=C)
        ev = C.summary(V)["events"]
        res[v] = o
        out[v] = {"conv_total_real_mean": float((o["x_n"] / o["gamma"][:, :-1]).sum(1).mean()),
                  "success": float(o["success"].mean()),
                  "heirs_median": float(np.median(np.where(o["success"], o["bequest_real"], 0.0))),
                  "xmax_other_room_py": ev["xmax_other_room"]["path_years"],
                  "xmax_other_room_usd": ev["xmax_other_room"]["usd_real"],
                  "vm2_moved_py": ev["vm2_moved"]["path_years"], "vm2_moved_usd": ev["vm2_moved"]["usd_real"],
                  "income_cap_conv_cut_usd": ev["income_cap_conv_cut"]["usd_real"]}
    out["VM2_minus_V0_conv_real_per_path"] = out["VM2"]["conv_total_real_mean"] - out["V0"]["conv_total_real_mean"]
    out["VM2_moved_real_per_path"] = out["VM2"]["vm2_moved_usd"] / len(rates)
    out["paths_success_differ"] = int(np.sum(res["V0"]["success"] != res["VM2"]["success"]))
    return out


def roth_block(cid, w):
    import cases2
    import rules2

    rs = cases2.load_run_setup2(cid)
    a = rs.plan_arrays[w]
    P = rs.R[w].P
    out = {}
    for i in range(2):
        yrs = [n for n in range(P.N) if i in rules2.roth_blocked_persons(P, n)]
        if not yrs:
            continue
        wr = np.asarray(a["w_ijn"])[i, 2, :]
        out[f"p{i + 1}"] = {"years": yrs, "roth_start": float(P.b0[i, 2]),
                            "plan_roth_withdrawn_in_blocked_years": float(wr[yrs].sum()),
                            "plan_x_in_blocked_years": float(np.asarray(a["x_in"])[i, yrs].sum())}
    return out


def main():
    t0 = time.perf_counter()
    import cases2

    out = {"t4": {}, "vm2": {}, "roth_block": {}}
    with grid.cpu_lock("audit tier2 part 2"):
        print("lock after", round(time.perf_counter() - t0, 1), flush=True)
        for cid in cases2.TIER2_CASES:
            for w in ("optimized", "base"):
                out["t4"][f"{cid} {w}"] = r = t4(cid, w)
                print("T4", cid, w, r, flush=True)
                out["roth_block"][f"{cid} {w}"] = rb_ = roth_block(cid, w)
                if rb_:
                    print("RB", cid, w, rb_, flush=True)
            out["vm2"][cid] = r = vm2(cid)
            print("VM2", cid, r, flush=True)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "audit2.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    print("done", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
