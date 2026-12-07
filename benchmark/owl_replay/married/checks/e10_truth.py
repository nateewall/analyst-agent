"""Check E10 (married/design.md E): truth sanity.

Section A, mean path (run with CFG=F03): Owl F03 on the mean path (the plan's own rates) funds 100% for
  every ok plan. For each ok case and plan: the path template is built under the BASE scenario and the
  strategy pinned exactly as the truth pins it on a path (core.pins(strategy, OWL_SIMULATOR_CARRY): the
  optimized plan's first-year conversion, the base plan's zero conversions in every year), then one
  maxSpending solve on the plan's own rates (core._many, vpatch's F03). Pass: spending >= need x (1 - 1e-6),
  as the truth's success test. The maxBequest solve at the need on the same path is reported next to the
  plan's bequest.
Section B, per-person decisions (after run/truth_phase.py wrote the sample cells): for a couple, the truth's
  per-person x_in and w_ijn are recorded and their sum against the household keys is reported (a recording
  check only: truth_phase.py builds the household keys as that sum, so it says nothing about Owl); for the
  single version, the household keys are there and no per-person keys. The cells carry date_pin and come from
  the setup cache. What is gated about Owl (audit round 1): under M1 and xmax167 p2 holds nothing, so p2's
  conversions and withdrawals on every solved truth path must be exactly 0; for the survivor arms, each
  person's decisions are split at n_d (read from the cached plan): what the deceased does from n_d must be 0.

(full grid) --full: section A on every ok case of the full grid (manifest entries with grid_step "full"), and section B
on the cases named; output full_e10_truth.json. Section B needs truth cells, so before the full grid's truth phase
only section A runs, and "pass" is section A's (noted in the file).
(full grid, after the truth phase) --full --all-truth: section B on every Owl F03 truth cell of the full grid's six F03
truth sets (run/grid_married.py full_truth_m1_f03, full_truth_single_version, full_truth_s2, full_truth_s2_base,
full_truth_s2_60, full_truth_s1), every scenario, not only the base scenario; a missing cell fails the section. No
solve: it reads the cells, their .dec.npz files and the cached plans (n_d, the deceased).
usage: CFG=F03 e10_truth.py --mean [--full]     (holds the CPU lock)
       e10_truth.py --decisions CASE[,CASE...] [--full]
       e10_truth.py --full --all-truth           (holds the CPU lock while it reads the cells)
Output: checks/out/e10_truth.json (both sections; each run updates its own section; full_e10_truth.json)
"""

import json
import os
import sys
import time

CFG = os.environ.get("CFG", "today")
if "--mean" in sys.argv:
    assert CFG == "F03", "run the mean-path section with CFG=F03"
import mcommon as mc  # noqa: E402

if CFG != "today":
    sys.path.insert(0, f"{mc.S}/perf/damping/verify")
    import vpatch  # noqa: F401,E402  installs F03 on Owl and the adapter (as rules/truth_cell.py does)

import numpy as np  # noqa: E402
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market  # noqa: E402

OUTNAME = mc.out_name("e10_truth", sys.argv[1:])  # (full grid) full_e10_truth.json with --full
FULL = mc.mode_of(sys.argv[1:]) == "full"


def load_out():
    p = os.path.join(mc.OUT, OUTNAME)
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return {"check": "E10", "date_pin": mc.DATE_PIN}


def part_mean():
    lib = market.owl_library()
    base_sc = lib.resolve(mc.cases.BASE)
    rows = []
    t0 = time.perf_counter()
    with mc.grid.cpu_lock("married E10 mean path F03"):
        for cid in (mc.full_ok_ids() if FULL else mc.ok_ids()):
            r = mc.rs(cid)
            core = r.core
            for plan in ("optimized", "base"):
                a = r.plan_arrays[plan]
                N = a["N_n"]
                mean = a["tau_kn"][:, :N].T.copy()
                template = core.build(base_sc)
                core.pins(r.strategies[plan], OWL_SIMULATOR_CARRY)(template)
                t = time.perf_counter()
                g = core._many(template, [mean], "maxSpending", core._spending_options())[0]
                funded = g is not None and g >= r.target * (1 - 1e-6)
                beq = core._many(template, [mean], "maxBequest", core._bequest_options())[0] if funded else None
                rows.append({"case": cid, "plan": plan, "need": mc.r2(r.target), "owl_f03_spending": mc.r2(g),
                             "spending_minus_need": None if g is None else mc.r2(g - r.target, 4),
                             "funds": bool(funded), "owl_f03_heirs_at_need": mc.r2(beq),
                             "plan_bequest": mc.r2(a["bequest"]),
                             "heirs_minus_plan_pct": None if beq is None else mc.r2(100 * (beq / a["bequest"] - 1), 4),
                             "wall_s": round(time.perf_counter() - t, 2)})
    n_f = sum(x["funds"] for x in rows)
    return {"cfg": CFG, "plans": len(rows), "funded": n_f, "pass": n_f == len(rows),
            "min_spending_minus_need": min((x["spending_minus_need"] for x in rows if x["spending_minus_need"] is not None),
                                           default=None),
            "heirs_minus_plan_pct_min_max": [min(x["heirs_minus_plan_pct"] for x in rows if x["heirs_minus_plan_pct"] is not None),
                                             max(x["heirs_minus_plan_pct"] for x in rows if x["heirs_minus_plan_pct"] is not None)],
            "wall_s": round(time.perf_counter() - t0, 1), "rows": rows}


def _maxabs(a):
    return float(np.nanmax(np.abs(a))) if np.size(a) and not np.isnan(a).all() else 0.0


def _person_info(cid):
    a = mc.rs(cid).plan_arrays["optimized"]
    couple = int(a["N_i"]) == 2
    nd = int(a["n_d"]) if couple else None
    i_d = int(a["i_d"]) if couple and nd < int(a["N_n"]) else None
    return couple, nd, i_d


def part_decisions(cids, cells=None):
    """Section B on the base-scenario F03 cell of each case (cells=None), or on the given (case, plan, scenario)
    cells ((full grid) --all-truth: every scenario; a missing cell is a failing row)."""
    rows = []
    if cells is None:
        cells = [(cid, plan, "base") for cid in cids for plan in ("optimized", "base")]
        missing_fails = False
    else:
        missing_fails = True
    info = {}
    for cid, plan, scen in cells:
        if cid not in info:
            info[cid] = _person_info(cid)
        couple, nd, i_d = info[cid]
        path = mc.grid.truth_path(cid, plan, scen, mc.grid.BANK_SMALL, "F03")
        if not os.path.exists(path):
            if missing_fails:
                rows.append({"case": cid, "plan": plan, "scenario": scen, "status": "missing", "pass": False})
            continue
        with open(path) as f:
            cell = json.load(f)
        dpath = path[:-5] + ".dec.npz"
        d = np.load(dpath)
        row = {"case": cid, "plan": plan, "scenario": scen, "people": 2 if couple else 1, "status": cell.get("status"),
               "date_pin": cell.get("date_pin"), "married_rev": cell.get("married_rev"),
               "setup_from_cache": cell.get("setup_from_cache"), "mapping": cell.get("mapping"),
               "success_rate": (cell.get("figures") or {}).get("probability_of_success"),
               "keys": sorted(d.files)}
        ok = bool(cell.get("status") == "ok" and cell.get("date_pin") == mc.DATE_PIN and cell.get("setup_from_cache"))
        for tag in ("spend", "beq"):
            x, w = d[f"{tag}_x"], d[f"{tag}_w"]
            solved = ~np.isnan(x).all(axis=1)
            if not couple:
                row[tag] = {"paths": int(len(x)), "solved_paths": int(solved.sum()),
                            "per_person_keys_absent": f"{tag}_x_i" not in d.files}
                ok &= f"{tag}_x_i" not in d.files and bool(solved.any())
                continue
            if f"{tag}_x_i" not in d.files:
                row[tag] = "per-person keys missing"
                ok = False
                continue
            xi, wi = d[f"{tag}_x_i"][solved], d[f"{tag}_w_i"][solved]
            # per-person rows are rounded to cents separately, so the sum can differ from the household
            # key (rounded once) by at most half a cent per person
            dx = _maxabs(xi.sum(axis=1) - x[solved])
            dw = _maxabs(wi.sum(axis=1) - w[solved])
            t = {"paths": int(len(x)), "solved_paths": int(solved.sum()),
                 "x_sum_minus_household_max": mc.r2(dx, 4), "w_sum_minus_household_max": mc.r2(dw, 4),
                 "sum_check_note": "recording check (truth_phase builds the household keys as this sum)",
                 "p2_conversion_max": mc.r2(_maxabs(xi[:, 1]), 2),
                 "p2_withdrawal_max": mc.r2(_maxabs(wi[:, 1]), 2)}
            ok &= bool(dx <= 0.011 and dw <= 0.011)
            if cell.get("mapping") in ("M1", "xmax167"):  # (audit round 1) gated: p2 holds nothing
                t["p2_exactly_zero"] = bool(_maxabs(xi[:, 1]) == 0.0 and _maxabs(wi[:, 1]) == 0.0)
                ok &= t["p2_exactly_zero"]
            if i_d is not None:  # survivor arms: split at n_d
                i_s = 1 - i_d
                t["n_d"] = nd
                t["p2_conversion_max_before_n_d"] = mc.r2(_maxabs(xi[:, 1, :nd]), 2)
                t["p2_withdrawal_max_before_n_d"] = mc.r2(_maxabs(wi[:, 1, :, :nd]), 2)
                t["deceased_conversion_max_from_n_d"] = mc.r2(_maxabs(xi[:, i_d, nd:]), 2)
                t["deceased_withdrawal_max_from_n_d"] = mc.r2(_maxabs(wi[:, i_d, :, nd:]), 2)
                t["survivor_conversion_max_from_n_d"] = mc.r2(_maxabs(xi[:, i_s, nd:]), 2)
                t["deceased_zero_from_n_d"] = bool(_maxabs(xi[:, i_d, nd:]) <= 0.01
                                                   and _maxabs(wi[:, i_d, :, nd:]) <= 0.01)
                ok &= t["deceased_zero_from_n_d"]
            row[tag] = t
        row["pass"] = bool(ok)
        rows.append(row)
    return {"cells": len(rows), "pass": bool(rows) and all(r["pass"] for r in rows), "rows": rows}


FULL_F03_SETS = ("full_truth_m1_f03", "full_truth_single_version", "full_truth_s2", "full_truth_s2_base",
                 "full_truth_s2_60", "full_truth_s1")


def part_decisions_all_truth():
    """(full grid) Section B on every F03 truth cell of the full grid, every scenario. Rows are summarised by set
    (cells, pass, the largest p2 decision under M1, the largest decision of the deceased from n_d, the largest
    per-person sum residual); failing rows are kept in full."""
    import grid_married as gm  # married/run (on the path through mcommon)
    sets = {}
    for name in FULL_F03_SETS:
        cells = [(c, p, sc) for c, p, sc, cfg in gm.truth_cells(name)]
        assert all(cfg == "F03" for *_, cfg in gm.truth_cells(name)), name
        res = part_decisions(None, cells=cells)
        rows = res["rows"]
        worst = {"p2_under_M1": 0.0, "deceased_from_n_d": 0.0, "sum_minus_household": 0.0}
        for r in rows:
            for tag in ("spend", "beq"):
                t = r.get(tag)
                if not isinstance(t, dict) or "x_sum_minus_household_max" not in t:
                    continue
                worst["sum_minus_household"] = max(worst["sum_minus_household"], t["x_sum_minus_household_max"],
                                                   t["w_sum_minus_household_max"])
                if "p2_exactly_zero" in t:
                    worst["p2_under_M1"] = max(worst["p2_under_M1"], t["p2_conversion_max"], t["p2_withdrawal_max"])
                if "deceased_zero_from_n_d" in t:
                    worst["deceased_from_n_d"] = max(worst["deceased_from_n_d"], t["deceased_conversion_max_from_n_d"],
                                                     t["deceased_withdrawal_max_from_n_d"])
        sets[name] = {"cells_expected": len(cells), "cells": len(rows), "pass_cells": sum(r["pass"] for r in rows),
                      "scenarios": sorted({sc for _, _, sc in cells}), "worst": worst,
                      "failing_rows": [r for r in rows if not r["pass"]]}
    n = sum(v["cells"] for v in sets.values())
    n_pass = sum(v["pass_cells"] for v in sets.values())
    return {"scope": "every F03 truth cell of the full grid, every scenario (" + ", ".join(FULL_F03_SETS) + ")",
            "gates": "status ok, date_pin, setup from the cache; per-person sums equal the household keys within "
                     "$0.011; under M1 p2's conversions and withdrawals exactly 0 on every solved path; in the "
                     "survivor arms the deceased's conversions and withdrawals at most $0.01 from n_d",
            "cells": n, "pass_cells": n_pass, "pass": bool(n) and n == n_pass, "sets": sets}


def main(argv):
    out = load_out()
    if "--mean" in argv:
        out["A_mean_path_f03"] = part_mean()
        a = out["A_mean_path_f03"]
        print("E10 A:", a["funded"], "/", a["plans"], "funded; min spending - need", a["min_spending_minus_need"],
              "heirs vs plan %", a["heirs_minus_plan_pct_min_max"], f"{a['wall_s']}s")
    if "--decisions" in argv:
        cids = argv[argv.index("--decisions") + 1].split(",")
        out["B_truth_per_person"] = part_decisions(cids)
        b = out["B_truth_per_person"]
        print("E10 B:", b["cells"], "cells, pass", b["pass"])
        for r in b["rows"]:
            print("  ", r["case"], r["plan"], r.get("spend"), r.get("beq"))
    if "--all-truth" in argv:  # (full grid) after the truth phase: every F03 truth cell
        assert FULL, "--all-truth goes with --full"
        with mc.grid.cpu_lock("married E10 B all truth cells (reads only)"):
            out["B_truth_per_person"] = part_decisions_all_truth()
        b = out["B_truth_per_person"]
        print("E10 B (all truth cells):", b["pass_cells"], "/", b["cells"], "pass", b["pass"])
        for k, v in b["sets"].items():
            print("  ", k, v["pass_cells"], "/", v["cells"], "of", v["cells_expected"], v["worst"])
    if FULL and "B_truth_per_person" not in out:  # (full grid) before the truth phase: section A only
        out["pass"] = bool(out.get("A_mean_path_f03", {}).get("pass", False))
        out["pass_note"] = "section A only: section B needs the full grid's truth cells (not run yet)"
    else:
        out["pass"] = all(out.get(k, {}).get("pass", False) for k in ("A_mean_path_f03", "B_truth_per_person"))
        out.pop("pass_note", None)
    mc.jdump(out, OUTNAME)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
