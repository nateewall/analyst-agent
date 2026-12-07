"""Check (a): V0 is unchanged by the top-up work.

Part 1, against the stored cells (raw/replay): V0 with counters on, through run_cell.cell exactly as the
grid wrote the cells, on 134 cells: every ok case x both plans on the base scenario, mc100 (104); 10 cells
on s1001x1000; 20 mc100 cells from the other scenarios (2 per scenario, case and plan drawn with seed
20261207). Every key of the stored cell is compared exactly after a JSON round trip (figures, ties,
per-path arrays, counters, plan info, labels); only wall_s and setup_s are skipped. New keys are allowed
only for the four new events, in per_path.events and in counters.<replay>.events.

Part 2, unrounded, against the archived module (archive/2026-12-07_before_topup/rules/rules.py) in the
same process: figures_v with per-path arrays and counters (V0, the 30 non-base-set cells of part 1 plus
10 base cells), and replay_v with detail (V0..V5, 8 cells): every array compared with np.array_equal
(NaN equal), tax_evals included, old counter keys only.

Writes out/a_v0_regression.json. usage: flock <lock> python a_v0_regression.py
"""
import importlib.util
import json
import multiprocessing as mp
import random
import sys
import time

sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/checks")
from tchk_common import (B, NEW_EVENTS, PLANS, SCEN11, cases, np, ok_cases, rules, run_cell, setup,  # noqa: E402
                         stored_cell, write_json)

SKIP_TOP = {"wall_s", "setup_s"}


def compare(new, old, path="", out=None, added=None):
    """Exact recursive comparison; returns (diffs, added_keys)."""
    out = [] if out is None else out
    added = [] if added is None else added
    if isinstance(old, dict):
        if not isinstance(new, dict):
            out.append((path, "type", type(new).__name__))
            return out, added
        for k in old:
            if path == "" and k in SKIP_TOP:
                continue
            if k not in new:
                out.append((f"{path}/{k}", "missing in new", None))
                continue
            compare(new[k], old[k], f"{path}/{k}", out, added)
        for k in new:
            if path == "" and k in SKIP_TOP:
                continue
            if k not in old:
                if path.endswith("/events") and k in NEW_EVENTS:
                    added.append(f"{path}/{k}")
                else:
                    out.append((f"{path}/{k}", "unexpected new key", None))
        return out, added
    if isinstance(old, list):
        if not isinstance(new, list) or len(new) != len(old):
            out.append((path, "list length", (len(old), len(new) if isinstance(new, list) else None)))
            return out, added
        if old and not isinstance(old[0], (dict, list)):
            bad = [i for i, (a, b) in enumerate(zip(new, old)) if not (a == b and type(a) is type(b))]
            if bad:
                out.append((path, f"{len(bad)} elements differ", [(i, old[i], new[i]) for i in bad[:3]]))
            return out, added
        for i, (a, b) in enumerate(zip(new, old)):
            compare(a, b, f"{path}[{i}]", out, added)
        return out, added
    if not (new == old and type(new) is type(old)):
        out.append((path, "value", (old, new)))
    return out, added


def cell_list():
    ids = ok_cases()
    base = [(c, p, "base", "mc100") for c in ids for p in PLANS]
    big = [("demo", "optimized", "base"), ("BU-1_r0", "optimized", "base"), ("BU-2_r3", "base", "base"),
           ("BU-3_r0", "optimized", "stress_early"), ("BU-5_r6", "optimized", "base"),
           ("IV-4_r0", "optimized", "base"), ("IV-4_r4", "base", "stress_healthcare"),
           ("torpedo_single", "optimized", "lower_returns"), ("widow72_FL", "base", "social_security_cut"),
           ("BU-5_r0", "optimized", "tax_cuts_expire_early")]
    big = [(c, p, s, "s1001x1000") for c, p, s in big]
    rng = random.Random(20261207)
    other = []
    for sc in SCEN11[1:]:
        for _ in range(2):
            other.append((rng.choice(ids), rng.choice(PLANS), sc, "mc100"))
    return base, big, other


def work(job):
    cid, scen, bank, plans = job
    rs = setup(cid)
    inputs = cases.scenario_inputs(rs, scen, bank)
    res = []
    for p in plans:
        t = time.perf_counter()
        c = run_cell.cell(rs, p, scen, bank, "V0", rules.PRIMARY, True, inputs)
        new = json.loads(json.dumps(c, separators=(",", ":")))
        old = stored_cell(cid, p, scen, bank, "V0")
        diffs, added = compare(new, old)
        res.append({"case": cid, "plan": p, "scenario": scen, "bank": bank, "n_diffs": len(diffs),
                    "diffs": [list(map(str, d)) for d in diffs[:5]], "n_added": len(added),
                    "added_keys": sorted({a.split("/")[-1] for a in added}),
                    "stored_rules_rev": old.get("rules_rev"), "wall_s": round(time.perf_counter() - t, 2)})
    return res


def load_old_rules():
    spec = importlib.util.spec_from_file_location(
        "rules_before_topup", f"{B}/archive/2026-12-07_before_topup/rules/rules.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def arr_eq(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return False
    if a.dtype.kind == "f" or b.dtype.kind == "f":
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


def part2(cells_fig, cells_detail):
    old_rules = load_old_rules()
    rep = {"figures_v": [], "replay_v_detail": []}
    cache = {}

    def inputs(cid, scen, bank):
        key = (cid, scen, bank)
        if key not in cache:
            cache.clear()
            cache[key] = cases.scenario_inputs(setup(cid), scen, bank)
        return cache[key]

    for cid, p, scen, bank in cells_fig:
        rates, R, _ = inputs(cid, scen, bank)
        Rp = R[p]
        o_new, e_new, pp_new, c_new = rules.figures_v(Rp, rates, rules.VARIANTS["V0"], rules.PRIMARY, True, True)
        o_old, e_old, pp_old, c_old = old_rules.figures_v(Rp, rates, old_rules.VARIANTS["V0"], old_rules.PRIMARY,
                                                          True, True)
        bad = []
        if o_new != o_old:
            bad.append("figures")
        if e_new != e_old:
            bad.append("extra")
        for k, v in pp_old.items():
            if k == "events":
                for ev, d in v.items():
                    if not (arr_eq(pp_new["events"][ev]["years"], d["years"])
                            and arr_eq(pp_new["events"][ev]["usd_real"], d["usd_real"])):
                        bad.append(f"pp.events.{ev}")
            elif not arr_eq(pp_new[k], v):
                bad.append(f"pp.{k}")
        extra_pp = sorted(set(pp_new) - set(pp_old)) + sorted(set(pp_new["events"]) - set(pp_old["events"]))
        for rk, summ in c_old.items():
            for ev, d in summ["events"].items():
                if c_new[rk]["events"][ev] != d:
                    bad.append(f"counters.{rk}.{ev}")
            if {k: v for k, v in c_new[rk].items() if k != "events"} != {k: v for k, v in summ.items() if k != "events"}:
                bad.append(f"counters.{rk}.head")
        rep["figures_v"].append({"case": cid, "plan": p, "scenario": scen, "bank": bank, "mismatches": bad,
                                 "new_keys": extra_pp})
    for cid, p, scen, bank in cells_detail:
        rates, R, _ = inputs(cid, scen, bank)
        Rp = R[p]
        for vn in ("V0", "V1", "V2", "V3", "V4", "V5"):
            Cn = rules.Counters(len(rates), Rp.P.N)
            Co = old_rules.Counters(len(rates), Rp.P.N)
            rn = rules.replay_v(Rp, rates, rules.VARIANTS[vn], rules.PRIMARY, detail=True, C=Cn)
            ro = old_rules.replay_v(Rp, rates, old_rules.VARIANTS[vn], old_rules.PRIMARY, detail=True, C=Co)
            # and without counters (tracking off): the same arrays again
            rn0 = rules.replay_v(Rp, rates, rules.VARIANTS[vn], rules.PRIMARY, detail=True)
            bad = [k for k in ro if not arr_eq(rn[k], ro[k])]
            bad += [f"track_off.{k}" for k in rn0 if not arr_eq(rn0[k], ro[k])]
            so, sn = Co.summary(old_rules.VARIANTS[vn]), Cn.summary(rules.VARIANTS[vn])
            bad += [f"counter.{ev}" for ev, d in so["events"].items() if sn["events"][ev] != d]
            rep["replay_v_detail"].append({"case": cid, "plan": p, "scenario": scen, "bank": bank, "variant": vn,
                                           "mismatches": bad, "tax_evals_new": int(rn["tax_evals"]),
                                           "tax_evals_old": int(ro["tax_evals"])})
    return rep


def main():
    t0 = time.perf_counter()
    base, big, other = cell_list()
    allc = base + big + other
    groups = {}
    for cid, p, sc, bank in allc:
        groups.setdefault((cid, sc, bank), []).append(p)
    jobs = [(cid, sc, bank, ps) for (cid, sc, bank), ps in groups.items()]
    jobs.sort(key=lambda j: j[2] != "s1001x1000")
    res = []
    with mp.get_context("fork").Pool(4) as pool:
        for r in pool.imap_unordered(work, jobs):
            res.extend(r)
    res.sort(key=lambda r: (r["bank"], r["scenario"], r["case"], r["plan"]))
    part1 = {"cells": len(res), "cells_base_mc100": len(base), "cells_s1001x1000": len(big),
             "cells_other_scenarios": len(other),
             "cells_with_diffs": sum(r["n_diffs"] > 0 for r in res),
             "added_keys_seen": sorted({k for r in res for k in r["added_keys"]}),
             "stored_rules_rev": sorted({r["stored_rules_rev"] for r in res}),
             "rows": res}
    print("part 1:", part1["cells"], "cells,", part1["cells_with_diffs"], "with differences;",
          "added", part1["added_keys_seen"], flush=True)
    t1 = time.perf_counter()
    fig_cells = big + other + [base[i] for i in range(0, len(base), 11)]
    det_cells = [("demo", "optimized", "base", "mc100"), ("BU-5_r0", "optimized", "stress_healthcare", "mc100"),
                 ("BU-3_r2", "base", "stress_inflation", "mc100"), ("IV-4_r3", "optimized", "stress_early", "mc100"),
                 ("BU-5_r6", "base", "base", "mc100"), ("torpedo_single", "optimized", "social_security_cut", "mc100"),
                 ("BU-1_r4", "optimized", "tax_cuts_expire_early", "mc100"),
                 ("widow72_FL", "optimized", "faster_healthcare_costs", "mc100")]
    p2 = part2(fig_cells, det_cells)
    p2_sum = {"figures_v_cells": len(p2["figures_v"]),
              "figures_v_cells_with_mismatch": sum(bool(r["mismatches"]) for r in p2["figures_v"]),
              "replay_v_detail_runs": len(p2["replay_v_detail"]),
              "replay_v_detail_runs_with_mismatch": sum(bool(r["mismatches"]) for r in p2["replay_v_detail"]),
              "tax_evals_equal_all": all(r["tax_evals_new"] == r["tax_evals_old"] for r in p2["replay_v_detail"])}
    print("part 2:", p2_sum, flush=True)
    ok = (part1["cells_with_diffs"] == 0 and set(part1["added_keys_seen"]) <= set(NEW_EVENTS)
          and p2_sum["figures_v_cells_with_mismatch"] == 0 and p2_sum["replay_v_detail_runs_with_mismatch"] == 0
          and p2_sum["tax_evals_equal_all"])
    path = write_json("a_v0_regression.json", {
        "ok": ok, "part1_stored_cells": part1, "part2_against_archived_module": {**p2_sum, **p2},
        "wall_s": {"part1": round(t1 - t0, 1), "part2": round(time.perf_counter() - t1, 1)}})
    print("V0 regression ok:", ok, "->", path)


if __name__ == "__main__":
    main()
