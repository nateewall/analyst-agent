"""Check E6 (married/design.md E): counters on and off, and the new variants with their flag off, are V0 bit
for bit.

Cells: 20 single cells (the 52 broad single cases x 10 scenarios x 2 plans) and 20 married cells (the 48
pilot setups: IV-1 r0-r7 under M1, S2, S2-60, S1, the single version, xmax 167, x 10 scenarios x 2 plans),
mc100, drawn with numpy default_rng(20261207). No Owl solve: the cached setups.
Per cell, primary settings:
1. counters on and off: for V0, V7, VM1, VM5, VS1 and VM4 (optimized plan only): figures_v with counters off
   and on (the seven figures, ties, and every per-path array) and replay_v with detail (every array) are
   identical;
2. flags off: VM1 with cap_target "plan", VM4 with irmaa_guard False, VM5 with topup "order", VS1 with
   cap_target "plan" and edge_window None: figures_v with counters on equals V0's (figures, extras, every
   per-path array, and every counter: path-years, paths, dollars, by year, per path);
3. VS1 itself equals V0 on every plan with no death (n_d = N or no n_d: M1, the single version, xmax 167, the
   single cases), and VM1 with head_n set to 0 equals V0 (every counter but income_cap_cut_headroom, which
   reads head_n itself).
Under the CPU lock, 4 worker processes. Output: checks/out/e6_identity.json
"""

import dataclasses
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import mcommon as mc
import numpy as np

import grid
import grid_married as gm
import rules

SEED = 20261207
KEYS = ("success", "tie", "spending", "heirs", "first_fail", "min_ratio", "stress_healthcare", "stress_early",
        "stress_inflation", "fail_bal_start", "fail_bal_left", "lifetime_tax", "lifetime_medicare",
        "lifetime_conversions", "end_bal", "stress_healthcare_first_fail", "stress_early_first_fail",
        "stress_inflation_first_fail")
NEW = ("VM1", "VM5", "VS1", "VM4")


def flags_off():
    V = rules.VARIANTS
    return {"VM1": dataclasses.replace(V["VM1"], name="VM1_off", cap_target="plan"),
            "VM4": dataclasses.replace(V["VM4"], name="VM4_off", irmaa_guard=False),
            "VM5": dataclasses.replace(V["VM5"], name="VM5_off", topup="order"),
            "VS1": dataclasses.replace(V["VS1"], name="VS1_off", cap_target="plan", edge_window=None)}


def eq(a, b):
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(eq(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return isinstance(b, (list, tuple)) and len(a) == len(b) and all(eq(x, y) for x, y in zip(a, b))
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        a, b = np.asarray(a), np.asarray(b)
        return a.shape == b.shape and a.dtype == b.dtype and bool(
            np.array_equal(a, b, equal_nan=a.dtype.kind == "f"))
    if isinstance(a, float) and isinstance(b, float) and a != a and b != b:
        return True
    return type(a) is type(b) and a == b


def counters_view(cnt, skip=()):
    """The counter summaries without the variant-dependent 'computed' flag (compared separately)."""
    return {k: {e: {f: v for f, v in d.items() if f != "computed"} for e, d in s["events"].items() if e not in skip}
            for k, s in cnt.items()}


def figs(R, rates, V, counters):
    out = rules.figures_v(R, rates, V, rules.PRIMARY, per_path=True, counters=counters)
    return out


def same_figs(a, b, with_counters=False, skip=()):
    fa, ea, pa = a[0], a[1], a[2]
    fb, eb, pb = b[0], b[1], b[2]
    bad = []
    if not eq(fa, fb):
        bad.append("figures")
    if not eq(ea, eb):
        bad.append("extras")
    for k in KEYS:
        if (k in pa) != (k in pb):
            continue  # counters off has no tracking arrays
        if k in pa and not eq(pa[k], pb[k]):
            bad.append(k)
    if with_counters:
        if not eq(counters_view(a[3], skip), counters_view(b[3], skip)):
            bad.append("counters")
        if not eq({e: {f: np.asarray(v) for f, v in d.items()} for e, d in pa["events"].items() if e not in skip},
                  {e: {f: np.asarray(v) for f, v in d.items()} for e, d in pb["events"].items() if e not in skip}):
            bad.append("per_path_events")
    return bad


def run(cell):
    kind, cid, sc, plan = cell
    grid.pin_date(mc.cases)
    t0 = time.perf_counter()
    rs = mc.rs(cid)
    rates, Rs, _ = mc.cases.scenario_inputs(rs, sc, grid.BANK_SMALL)
    R = Rs[plan]
    row = {"kind": kind, "case": cid, "scenario": sc, "plan": plan, "plan_extra": rs.plan_info[plan].get("plan_extra"),
           "n_d": R.n_d, "N": R.P.N, "fails": []}
    variants = ["V0", "V7", "VM1", "VM5", "VS1"] + (["VM4"] if plan == "optimized" else [])
    res = {}
    for v in variants:
        V = rules.VARIANTS[v]
        off = figs(R, rates, V, False)
        on = figs(R, rates, V, True)
        res[v] = on
        bad = same_figs(off, on)
        d0 = rules.replay_v(R, rates, V, rules.PRIMARY, detail=True)
        d1 = rules.replay_v(R, rates, V, rules.PRIMARY, detail=True, C=rules.Counters(len(rates), R.P.N))
        bad += [f"detail.{k}" for k in d0 if not eq(d0[k], d1[k])]
        row[f"counters_on_off {v}"] = bad or "identical"
        if bad:
            row["fails"].append(f"counters_on_off {v}: {bad}")
    for v, Voff in flags_off().items():
        if v == "VM4" and plan != "optimized":
            continue
        o = figs(R, rates, Voff, True)
        bad = same_figs(o, res["V0"], with_counters=True)
        comp = sorted(set(rules.computed_events(Voff)) ^ set(rules.computed_events(rules.VARIANTS["V0"])))
        if comp:
            bad.append(f"computed_events differ: {comp}")
        row[f"flag_off {v}"] = bad or "identical"
        if bad:
            row["fails"].append(f"flag_off {v}: {bad}")
    nodeath = R.n_d is None or R.n_d >= R.P.N
    if nodeath:
        bad = same_figs(res["VS1"], res["V0"], with_counters=True)
        row["VS1_no_death_eq_V0"] = bad or "identical"
        if bad:
            row["fails"].append(f"VS1 no death: {bad}")
    R0 = dataclasses.replace(R, head=np.zeros_like(R.head))
    # income_cap_cut_headroom reads head_n itself (a tracking counter): left out of this one comparison
    bad = same_figs(figs(R0, rates, rules.VARIANTS["VM1"], True), res["V0"], with_counters=True,
                    skip=("income_cap_cut_headroom",))
    row["VM1_head0_eq_V0"] = bad or "identical"
    if bad:
        row["fails"].append(f"VM1 head 0: {bad}")
    # how far the new variants move from V0 on this cell (for the record; not gated)
    row["new_vs_V0"] = {v: {"figures_equal": eq(res[v][0], res["V0"][0]),
                            "paths_success_differ": int(np.sum(res[v][2]["success"] != res["V0"][2]["success"]))}
                        for v in NEW if v in res}
    row["pass"] = not row["fails"]
    row["wall_s"] = round(time.perf_counter() - t0, 1)
    return row


def cells():
    rng = np.random.default_rng(SEED)
    single = [(c, sc, p) for c in gm.single_cases() for sc in gm.SCEN10 for p in gm.PLANS]
    married = [(c, sc, p) for c in mc.ok_ids() for sc in gm.SCEN10 for p in gm.PLANS]
    pick_s = [single[i] for i in rng.choice(len(single), 20, replace=False)]
    pick_m = [married[i] for i in rng.choice(len(married), 20, replace=False)]
    return [("single",) + c for c in pick_s] + [("married",) + c for c in pick_m]


def main(argv):
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
    todo = cells()
    t0 = time.perf_counter()
    rows = []
    with grid.cpu_lock("married E6 identity"):
        with ProcessPoolExecutor(workers) as ex:
            for row in ex.map(run, todo):
                rows.append(row)
                print(row["kind"], row["case"], row["scenario"], row["plan"], "PASS" if row["pass"] else "FAIL",
                      row["fails"][:3], row["wall_s"], flush=True)
    summ = {"cells": len(rows), "single": sum(r["kind"] == "single" for r in rows),
            "married": sum(r["kind"] == "married" for r in rows), "pass": sum(r["pass"] for r in rows),
            "married_arms": sorted({mc.rs(r["case"]).meta.get("arm") for r in rows if r["kind"] == "married"}),
            "plan_extra_sources": sorted({str(r["plan_extra"]) for r in rows}),
            "vs1_no_death_cells": sum("VS1_no_death_eq_V0" in r for r in rows),
            "comparisons": sum(sum(1 for k in r if k.startswith(("counters_on_off", "flag_off", "VS1_no", "VM1_head")))
                               for r in rows),
            "wall_s": round(time.perf_counter() - t0, 1)}
    ok = summ["pass"] == summ["cells"] and "missing" not in summ["plan_extra_sources"]
    out = {"check": "E6", "ok": ok, "seed": SEED, "summary": summ, "failing": [r for r in rows if not r["pass"]],
           "cells": rows}
    print(summ, "ok:", ok, "->", mc.jdump(out, "e6_identity.json"), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
