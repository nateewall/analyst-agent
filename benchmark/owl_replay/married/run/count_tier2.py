"""Build raw/run_counts_tier2.json: the counts of the Tier 2 cell sets registered in grid_married.py (run/grid_tier2.py:
tier2, tier2_rev, tier2_truth_f03, tier2_truth_today), as build_index_married.py does for the Tier 1 sets (which leaves
the Tier 2 sets out). Light work: it reads cell files only; no Owl import, no lock.

A replay cell is finished when its file exists with status ok, skipped, owl_failed, excluded or unsupported, and it is
counted as current only if it carries tier "2", mapping "tier2", the date pin, the current Tier 2 rule id
(rules/rules2.TIER2_REV, read from the source) and the shared rules_rev of the rest of the grid
(rules/run_cell.RULES_REV); a VM4 cell also has
to carry the current VM4 threshold rule id (rules/run_cell.IRMAA_GUARD_RULE). Any other value is reported as a
status of its own (stale_tier2_rev, stale_vm4_rule, wrong_date_pin, wrong_tier). A truth cell needs the date pin,
tier "2" and its CFG; an F03 truth cell also its decisions file. Truth cells carry the Tier 2 rule id that was current
when they were made: Owl's truth does not read rules2.py, so that stamp is listed, not checked.

Also listed: ERROR lines of raw/run.log from the Tier 2 drivers, temporary files and files no Tier 2 set lists in
the twelve couple directories, the driver runs (raw/tier2_grid.out start, finish and exit lines), the tier2-1 cells
kept in raw/replay_tier2-1 for the audit's identity check, and the summed cell time.

usage: count_tier2.py
"""

import ast
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402
import grid_married as gm  # noqa: E402
import grid_tier2  # noqa: E402

FINISHED = ("ok", "skipped", "owl_failed", "excluded", "unsupported")
SETS = ("tier2", "tier2_rev", "tier2_truth_f03", "tier2_truth_today")
T2_START = "2026-12-07 09:52:11"  # the first Tier 2 setup line in run.log (cases/run_tier2.py)
NOTES = {
    "tier2": "the six vcases couples (rules/rules2.py, Tier 2): grid.replay_cells (252: V0-V7) plus VM1, VM5, VM3 "
             "and VS1 (22 each: mc100 x 10 scenarios x 2 plans + base s1001x1000 x 2 plans) and VM4, VM2, VM2r "
             "(11 each, optimized plan); 373 a couple",
    "tier2_rev": "the spouse-order test (design E9): <couple>@rev, base scenario mc100, V0 and VM3 on both plans, "
                 "VM2 on the optimized plan (5 a couple)",
    "tier2_truth_f03": "Owl per-path truth CFG=F03, the six couples, 10 scenarios x 2 plans",
    "tier2_truth_today": "Owl per-path truth CFG=today (Owl as committed), the six couples, base scenario x 2 plans",
}


def src_const(path, name):
    with open(path) as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def rel(path):
    return os.path.relpath(path, grid.RAW) if path else None


def bump(d, k, st):
    d.setdefault(k, {}).setdefault(st, 0)
    d[k][st] += 1


def driver_runs():
    out_file = os.path.join(grid.RAW, "tier2_grid.out")
    lines = open(out_file).read().splitlines() if os.path.exists(out_file) else []
    keep = re.compile(r"(^\S+ \S+ (start|replay exit|truth exit|truth F03 exit|truth today exit|no time left))"
                      r"|finished:|cells missing")
    return [ln for ln in lines if keep.search(ln)]


def log_errors():
    if not os.path.exists(grid.LOG):
        return []
    rx = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) \[[^\]]+\] (.*)$")
    out, cur = [], None
    for ln in open(grid.LOG).read().splitlines():
        m = rx.match(ln)
        if m:
            cur = None
            if m.group(1) >= T2_START and m.group(2).startswith("ERROR") and "tier2" in m.group(2):
                cur = ln
                out.append(cur)
        elif cur is not None:
            out[-1] += "\n" + ln
    return out


def main():
    t2rev = src_const(os.path.join(grid.RULES, "rules2.py"), "TIER2_REV")
    vm4 = src_const(os.path.join(grid.RULES, "run_cell.py"), "IRMAA_GUARD_RULE")
    rules_rev = src_const(os.path.join(grid.RULES, "run_cell.py"), "RULES_REV")
    by_set, listed, totals = {}, set(), {}
    case_dirs = set()
    truth_rev_stamp = {}
    for name in SETS:
        kind = "replay" if name in gm.REPLAY_SETS else "truth"
        cl = gm.replay_cells(name) if kind == "replay" else gm.truth_cells(name)
        s = {"kind": kind, "note": NOTES[name], "cells": len(cl), "status": {}, "by_case": {},
             "by_variant" if kind == "replay" else "by_cfg": {}, "by_bank": {}, "by_plan": {}, "by_scenario": {},
             "cell_s": 0.0, "problems": []}
        for c in cl:
            if kind == "replay":
                case, p, sc, b, v = c
                path = grid.replay_path(case, p, sc, b, v)
            else:
                case, p, sc, v = c
                b = grid.BANK_SMALL
                path = grid.truth_path(case, p, sc, b, v)
            case_dirs.add(case)
            if not os.path.exists(path):
                st = "missing"
            else:
                listed.add(rel(path))
                try:
                    with open(path) as f:
                        j = json.load(f)
                    st = j.get("status")
                except Exception as error:  # noqa: BLE001
                    j, st = None, "error"
                if j is not None and st in FINISHED:
                    if j.get("date_pin") != grid.DATE_PIN:
                        st = "wrong_date_pin"
                    elif j.get("tier") != "2" or j.get("mapping") != "tier2":
                        st = "wrong_tier"
                    elif kind == "replay":
                        if j.get("tier2_rev") != t2rev:
                            st = "stale_tier2_rev"
                        elif j.get("rules_rev") != rules_rev:
                            st = "stale_rules_rev"
                        elif v == "VM4" and st == "ok" and j.get("irmaa_guard_rule") != vm4:
                            st = "stale_vm4_rule"
                        elif case.endswith(grid_tier2.REV) != bool(j.get("reversed")):
                            st = "wrong_reversed_flag"
                    else:
                        if j.get("owl_cfg") != v:
                            st = "wrong_cfg"
                        elif v == "F03" and st == "ok" and not (j.get("decisions_file") and os.path.exists(
                                os.path.join(os.path.dirname(path), j["decisions_file"]))):
                            st = "no_decisions_file"
                        bump(truth_rev_stamp, v, str(j.get("tier2_rev")))
                    if st == "ok":
                        s["cell_s"] += float(j.get("wall_s") or 0.0)
                if j is not None and st not in FINISHED:
                    s["problems"].append({"case": case, "plan": p, "scenario": sc, "bank": b, "variant": v,
                                          "status": st, "file": rel(path), "reason": j.get("reason")})
            if st == "missing":
                s["problems"].append({"case": case, "plan": p, "scenario": sc, "bank": b, "variant": v,
                                      "status": st, "file": None})
            s["status"][st] = s["status"].get(st, 0) + 1
            bump(s["by_case"], case, st)
            bump(s["by_variant" if kind == "replay" else "by_cfg"], v, st)
            bump(s["by_bank"], b, st)
            bump(s["by_plan"], p, st)
            bump(s["by_scenario"], sc, st)
        s["cell_s"] = round(s["cell_s"], 1)
        s["finished"] = sum(n for k, n in s["status"].items() if k in FINISHED)
        s["complete"] = s["finished"] == s["cells"]
        by_set[name] = s
        k = kind if kind == "replay" else f"truth {next(iter(s['by_cfg']))}"
        t = totals.setdefault(k, {"cells": 0, "finished": 0, "status": {}, "cell_s": 0.0})
        t["cells"] += s["cells"]
        t["finished"] += s["finished"]
        t["cell_s"] = round(t["cell_s"] + s["cell_s"], 1)
        for st, n in s["status"].items():
            t["status"][st] = t["status"].get(st, 0) + n

    tmp_files, stray = [], []
    for case in sorted(case_dirs):
        for root in (grid.REPLAY_OUT, grid.TRUTH_OUT):
            d = os.path.join(root, case)
            for f in sorted(glob.glob(os.path.join(d, "*"))):
                r = rel(f)
                if ".tmp" in os.path.basename(f):
                    tmp_files.append(r)
                elif f.endswith(".json") and r not in listed:
                    stray.append(r)
    archive = os.path.join(grid.RAW, "replay_tier2-1")
    arch = {c: len(glob.glob(os.path.join(archive, c, "*.json"))) for c in sorted(os.listdir(archive))} \
        if os.path.isdir(archive) else {}
    pid_files = sorted(os.path.basename(f) for f in glob.glob(os.path.join(grid.RAW, "tier2_*.pid")))
    errors = log_errors()
    counts = {
        "built": time.strftime("%Y-%m-%d %H:%M:%S"),
        "scope": "the Tier 2 cell sets of grid_married.py (run/grid_tier2.py): the six vcases couples "
                 "(couple_doc, tests_couple, couple50, big_ira_couple, modest_couple, age_gap_couple) under "
                 "rules/rules2.py, their spouse-reversed versions (<couple>@rev), and Owl F03 and 'today' truth; "
                 "pension_couple is refused (a pension the replay does not carry) and has no cells",
        "date_pin": grid.DATE_PIN,
        "tier2_rev": t2rev,
        "rules_rev": rules_rev,
        "vm4_rule": vm4,
        "complete": all(s["complete"] for s in by_set.values()),
        "totals": totals,
        "by_set": by_set,
        "truth_tier2_rev_stamps": truth_rev_stamp,
        "truth_tier2_rev_note": "the Tier 2 rule id current when each truth cell was made; Owl's per-path truth does "
                                "not read rules2.py, and tier2-2 left every tier2-1 array unchanged (rules2.py)",
        "errors": {"log_error_lines_tier2": errors, "tmp_files": tmp_files, "stray_files": stray,
                   "running_tier2_drivers_pid_files": pid_files},
        "replay_tier2-1_archive": {"note": "tier2-1 replay cells moved aside before the tier2-2 re-run (Tier 2 audit "
                                           "round 1) for checks/audit_t2/cell_identity.py; not counted above",
                                   "cells_by_case": arch, "cells": sum(arch.values())},
        "driver_runs": driver_runs(),
    }
    out = os.path.join(grid.RAW, "run_counts_tier2.json")
    with open(out + ".tmp", "w") as f:
        json.dump(counts, f, indent=1)
    os.replace(out + ".tmp", out)
    print(json.dumps({"complete": counts["complete"], "totals": totals, "truth_stamps": truth_rev_stamp,
                      "errors": len(errors), "tmp": len(tmp_files), "stray": len(stray), "pid_files": pid_files,
                      "archive": counts["replay_tier2-1_archive"]["cells"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
