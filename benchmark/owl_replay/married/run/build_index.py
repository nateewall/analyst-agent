"""Build raw/index.json: every cell of the broad grid with its status and file, plus case-level
statuses for the cases the replay cannot run, and compute-time totals.

Cell statuses: ok, skipped (V4 on the base plan), error (logged in run.log), missing (not run),
or the case's own status (owl_failed, unsupported, excluded) for a case the replay cannot run.
Light work; no lock.
"""

import glob
import json
import os
import re
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402


def rel(path):
    return os.path.relpath(path, grid.RAW) if path else None


def case_status_files(m):
    """One status JSON per case the replay cannot run, with the reason run_cell would write."""
    out = {}
    for e in m["cases"]:
        if e["status"] == "ok":
            continue
        path = os.path.join(grid.REPLAY_OUT, e["id"], "_case_status.json")
        doc = {"case": e["id"], "status": e["status"], "reason": f"broad/cases/manifest.json: {e.get('error')}",
               "source_kind": e["source_kind"], "source": e["source"],
               "note": "the replay and Owl truth do not run for this case; every grid cell of it carries this status"}
        if not os.path.exists(path):
            grid.write_json(path, doc)
        out[e["id"]] = (doc, path)
    return out


def phase_walls():
    """Phase wall times from run.log (start and finish lines of run_all.sh and the phase drivers)."""
    lines = open(grid.LOG).read().splitlines() if os.path.exists(grid.LOG) else []
    rx = re.compile(r"^(\S+ \S+) \[(\S+)\] (.*)$")
    events = []
    for ln in lines:
        mm = rx.match(ln)
        if mm:
            events.append((datetime.strptime(mm.group(1), "%Y-%m-%d %H:%M:%S"), mm.group(2), mm.group(3)))
    out = []
    starts = {}
    for t, who, msg in events:
        if who == "run_all" and msg.startswith("stopped at the 2-hour background limit"):
            for key in [k for k in starts if k == "phase 5"]:
                t0, label = starts.pop(key)
                out.append({"phase": label, "start": str(t0), "end": str(t),
                            "wall_min": round((t - t0).total_seconds() / 60, 2),
                            "exit": "stopped at the 2-hour background limit; the rest ran in chunks"})
        elif who == "run_all" and msg.startswith("phase ") and ":" in msg:
            key = msg.split(":")[0]
            starts[key] = (t, msg)
        elif who == "run_all" and msg.startswith("phase ") and " exit " in msg:
            key = msg.split(" exit ")[0]
            if key in starts:
                t0, label = starts.pop(key)
                out.append({"phase": label, "start": str(t0), "end": str(t), "wall_min": round((t - t0).total_seconds() / 60, 2),
                            "exit": msg.split(" exit ")[1]})
    for key, (t0, label) in starts.items():
        out.append({"phase": label, "start": str(t0), "end": None, "wall_min": None, "exit": "interrupted or running"})
    return out


def main():
    m = grid.manifest()
    ok = grid.ok_cases()
    personas = set(grid.persona_ok_cases())
    persona_all = [e["id"] for e in m["cases"] if e["source_kind"] == "record"]
    non_ok = case_status_files(m)
    cells = []
    counts = {}
    wall = {"replay_cells_s": 0.0, "truth_F03_cells_s": 0.0, "truth_today_cells_s": 0.0,
            "truth_today_reused_cells_s": 0.0}

    def add(kind, case, plan, sc, bank, tag, path, case_doc=None):
        d = {"kind": kind, "case": case, "plan": plan, "scenario": sc, "bank": bank}
        d["variant" if kind == "replay" else "owl_cfg"] = tag
        if case_doc is not None:
            d.update(status=case_doc[0]["status"], file=rel(case_doc[1]), reason=case_doc[0]["reason"])
        elif os.path.exists(path):
            try:
                with open(path) as f:
                    c = json.load(f)
            except Exception as error:  # noqa: BLE001
                d.update(status="error", file=rel(path), reason=f"unreadable: {error}")
                c = None
            if c is not None:
                d.update(status=c.get("status"), file=rel(path))
                if c.get("reason"):
                    d["reason"] = c["reason"]
                fig = c.get("figures") or {}
                if c.get("status") == "ok":
                    d["success"] = fig.get("probability_of_success")
                    d["sustainable_spending"] = fig.get("sustainable_spending")
                    d["wall_s"] = c.get("wall_s")
                    if kind == "replay":
                        d["ties"] = c.get("ties")
                        wall["replay_cells_s"] += c.get("wall_s") or 0
                    elif tag == "F03":
                        wall["truth_F03_cells_s"] += c.get("wall_s") or 0
                        if c.get("decisions_file"):
                            d["decisions_file"] = rel(os.path.join(os.path.dirname(path), c["decisions_file"]))
                    elif c.get("reused_from"):
                        d["reused_from"] = c["reused_from"]
                        wall["truth_today_reused_cells_s"] += c.get("wall_s") or 0
                    else:
                        wall["truth_today_cells_s"] += c.get("wall_s") or 0
        else:
            d.update(status="missing", file=None)
        cells.append(d)
        key = f"{kind}:{tag}:{d['status']}"
        counts[key] = counts.get(key, 0) + 1

    all_ids = [e["id"] for e in m["cases"]]
    for case in all_ids:
        cd = non_ok.get(case)
        for p, sc, b, v in grid.replay_cells(case):
            add("replay", case, p, sc, b, v, grid.replay_path(case, p, sc, b, v), cd)
        for sc in grid.SCENARIOS:
            for p in grid.PLANS:
                add("truth", case, p, sc, "mc100", "F03", grid.truth_path(case, p, sc, "mc100", "F03"), cd)
        if case in persona_all:
            for p in grid.PLANS:
                add("truth", case, p, "base", "mc100", "today", grid.truth_path(case, p, "base", "mc100", "today"), cd)
        elif case in ok:  # extra today cells reused from replay_scope/rules/out where the configuration matches
            for p in grid.PLANS:
                path = grid.truth_path(case, p, "base", "mc100", "today")
                if os.path.exists(path):
                    add("truth", case, p, "base", "mc100", "today", path)
    # files on disk that the grid does not list (should be none)
    listed = {c["file"] for c in cells if c.get("file")}
    stray = sorted(rel(f) for f in glob.glob(os.path.join(grid.REPLAY_OUT, "*", "*.json")) +
                   glob.glob(os.path.join(grid.TRUTH_OUT, "*", "*.json")) if rel(f) not in listed)
    index = {
        "built": time.strftime("%Y-%m-%d %H:%M:%S"),
        "grid": {
            "rule": "shares with guardrails (V0), variants V1-V5, and the top-up variants V6 and V7 (2026-12-07); "
                    "no re-solve logic of any kind",
            "cases_ok": len(ok), "cases_in_manifest": len(all_ids),
            "plans": list(grid.PLANS), "scenarios": list(grid.SCENARIOS),
            "replay": "V0-V5 on mc100 (100 paths, seed 1001) for every scenario; V0 on s1001x1000 (1,000 paths, "
                      "seed 1001) for every scenario; V1-V5 on s1001x1000 for the base scenario; V4 runs on the "
                      "optimized plan only (base plan cell: skipped); V6 (top-up taxable, HSA, Roth, pre-tax) and V7 "
                      "(cap-aware top-up: taxable, pre-tax within the income cap, HSA, Roth, pre-tax above the cap) "
                      "run like V0: both banks, every scenario, both plans (topup/run_topup.py, 2026-12-07, which "
                      "also re-ran V0; the earlier V0 cells are in archive/2026-12-07_before_topup/raw/replay)",
            "truth": "Owl per-path truth (OwlCore.simulate unchanged; evaluation yardstick only) on mc100: CFG=F03 "
                     "for every ok case, both plans, every scenario; CFG=today for the base scenario on the "
                     "persona record cases (plus 7 vcases cases reused from replay_scope/rules/out where the "
                     "configuration matches, see checks/reused_truth_today.json)",
            "files": "replay/<case>/<plan>__<scenario>__<bank>__<variant>.json (schema broad-replay-cell-1, "
                     "written by rules/run_cell.cell); truth/<case>/<plan>__<scenario>__mc100__owl-<CFG>.json "
                     "(rules/truth_cell.run) with Owl's per-path decisions in .dec.npz (F03 only); "
                     "replay/<case>/_case_status.json for a case the replay cannot run",
        },
        "cases": {e["id"]: {"status": e["status"], "source_kind": e["source_kind"], "source": e["source"],
                            **({"reason": e.get("error")} if e["status"] != "ok" else {})} for e in m["cases"]},
        "married_specs_excluded": {
            "specs": m.get("married_specs_excluded"),
            "records_not_built": 8 * len(m.get("married_specs_excluded") or []),
            "reason": "married households; the replay covers one person only and no married record is made single",
        },
        "counts": dict(sorted(counts.items())),
        "compute": {k: round(v, 1) for k, v in wall.items()},
        "phases": phase_walls(),
        "stray_files": stray,
        "cells": cells,
    }
    grid.write_json(os.path.join(grid.RAW, "index.json"), index)
    print(json.dumps({"counts": index["counts"], "compute": index["compute"], "stray": len(stray)}, indent=1))


if __name__ == "__main__":
    main()
