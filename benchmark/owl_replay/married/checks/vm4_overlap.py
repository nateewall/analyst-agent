"""(final report check) Where VM4's IRMAA guard acts, year by year: do the top-up's 'undone' years fall in years the
guard cut, or elsewhere? The grid's counters are totals per path and per year across paths, so they cannot say
whether irmaa_guard_undone and irmaa_guard_cut fall in the same path-year. This check replays VM4's main replay
(rules.replay_v, rules.PRIMARY) on the same cells with rules._record wrapped to count, per path-year:
  cut            the guard cut a conversion (info['irmaa_cut'] > EPS, as irmaa_guard_cut)
  undone         the top-up lifted MAGI above max(threshold, MAGI before the top-up) (as irmaa_guard_undone)
  short          MAGI before the top-up still above the threshold (as irmaa_guard_short)
  undone_and_cut, short_and_cut, undone_with_conversion (x > 0 after the guard)
and checks that cut, undone, short and missed equal the grid's own cell counters (married/raw, via
analysis/data/cells.parquet), so the instrumented run is the grid's run.

Cells: VM4, optimized plan, mc100, the 10 scenarios (faster_healthcare_costs left out, as the analysis):
  m1             IV-1 r0-r7 (80 cells)
  single_version IV-1 r0-r7 @single (80 cells)
  side_vm        the 52 broad single cases (520 cells)
(full grid) two more sets, run on request (python vm4_overlap.py full_m1 full_single_version):
  full_m1              the full grid's ok M1 records (62; the pilot's IV-1 records are the set m1)
  full_single_version  the full grid's ok single versions (24)
their grid counters are read from analysis/data_full/cells.parquet (the full extract, set_raw = the set name). The
pilot's three sets are kept as they are.
No Owl solve, no optimizer: the cached setups (require_cache); the date pinned (mcommon -> grid.pin_date); the CPU lock
held. Tracking only: the wrapper calls the original _record unchanged and nothing feeds back into the replay.
Output: checks/out/vm4_overlap.json (resumable: finished sets are kept).
"""

import json
import os
import sys

import mcommon as mc
import numpy as np

import grid
import rules

np.seterr(all="ignore")
SC10 = [s for s in grid.SCENARIOS if s != "faster_healthcare_costs"]
OUT = os.path.join(mc.OUT, "vm4_overlap.json")
KEYS = ("cut", "undone", "short", "undone_and_cut", "short_and_cut", "undone_with_conversion", "missed",
        "above_plan")

TOT = None


def wrapped(orig):
    def rec(C, Y, V, s, g, w, x, d, spend, need, fail, info):
        if V.irmaa_guard and TOT is not None:
            c = info["irmaa_cut"] > rules.EPS
            u = info["irmaa_undone"] > rules.TOL
            sh = info["irmaa_short"] > rules.TOL
            TOT["cut"] += int(c.sum())
            TOT["undone"] += int(u.sum())
            TOT["short"] += int(sh.sum())
            TOT["undone_and_cut"] += int((u & c).sum())
            TOT["short_and_cut"] += int((sh & c).sum())
            TOT["undone_with_conversion"] += int((u & (x > 1e-9)).sum())
        return orig(C, Y, V, s, g, w, x, d, spend, need, fail, info)
    return rec


def run_set(ids):
    global TOT
    import cases

    V = rules.VARIANTS["VM4"]
    tot = {k: 0 for k in KEYS}
    for cid in ids:
        r = mc.rs(cid)
        for sc in SC10:
            rates, Rs, _ = cases.scenario_inputs(r, sc, "mc100")
            R = Rs["optimized"]
            C = rules.Counters(rates.shape[0], R.P.N)
            TOT = tot
            rules.replay_v(R, rates, V, rules.PRIMARY, C=C)
            TOT = None
            ev = C.summary(V)["events"]
            tot["missed"] += int(ev["irmaa_guard_missed"]["path_years"])
            tot["above_plan"] += int(ev["irmaa_tier_above_plan"]["path_years"])
    return tot


def grid_totals(set_name):
    import pandas as pd

    if set_name.startswith("full_"):
        c = pd.read_parquet(os.path.join(mc.MARRIED, "analysis", "data_full", "cells.parquet"))
        c = c[c.set_raw == set_name]
    else:
        c = pd.read_parquet(os.path.join(mc.MARRIED, "analysis", "data", "cells.parquet"))
        c = c[c.set == set_name]
    c = c[(c.variant == "VM4") & (c.bank == "mc100") & (c.plan == "optimized")
          & (c.status == "ok") & c.scenario.isin(SC10)]
    return {"cells": int(len(c)), "cut": int(c.ev_irmaa_guard_cut_py.sum()),
            "undone": int(c.ev_irmaa_guard_undone_py.sum()), "short": int(c.ev_irmaa_guard_short_py.sum()),
            "missed": int(c.ev_irmaa_guard_missed_py.sum()), "above_plan": int(c.ev_irmaa_tier_above_plan_py.sum())}


def main():
    rules._record = wrapped(rules._record)
    sets = {"m1": [f"IV-1_r{k}" for k in range(8)],
            "single_version": [f"IV-1_r{k}@single" for k in range(8)],
            "side_vm": grid.single_ok_cases(),
            "full_m1": mc.full_ok_ids(["M1"]),
            "full_single_version": mc.full_ok_ids(["single"])}
    want = sys.argv[1:] or ["m1", "single_version", "side_vm"]
    out = {}
    if os.path.exists(OUT):
        with open(OUT) as f:
            out = json.load(f)
    out.update({"check": "vm4_overlap", "date_pin": mc.DATE_PIN,
                "cells": "VM4, optimized, mc100, 10 scenarios (faster_healthcare_costs left out)"})
    out.setdefault("sets", {})
    for name in want:
        if name in out["sets"]:
            print("kept", name, out["sets"][name])
            continue
        with grid.cpu_lock(f"vm4_overlap {name}"):
            t = run_set(sets[name])
        g = grid_totals(name)
        t["grid"] = g
        t["matches_grid"] = all(t[k] == g[k] for k in ("cut", "undone", "short", "missed", "above_plan"))
        t["cases"] = len(sets[name])
        out["sets"][name] = t
        print(name, t, flush=True)
        mc.jdump(out, "vm4_overlap.json")
    print("->", OUT)


if __name__ == "__main__":
    sys.exit(main())
