"""Build raw/index.json and raw/run_counts.json for the married pilot grid (grid_married.py sets), as
broad/run/build_index.py does for the broad grid. Light work; no lock.

raw/index.json: every cell of every pilot set (replay and Owl truth) with its status, file and headline figures,
the cases, the counts, compute totals, the run's steps (from run.log), and files on disk that no set lists.
raw/run_counts.json: counts by set, case, variant (replay) or cfg (truth), bank and status; errors (ERROR lines of
run.log since the pilot run started, cells that are missing or unreadable); summed cell time; wall time.

Cell statuses: ok, skipped (V4 on the base plan, not in any pilot set), excluded / unsupported / owl_failed (as the
cell file says), error (unreadable file), missing (not run). A cell is finished when its file exists with status
ok, skipped, owl_failed, excluded or unsupported. A VM4 cell also has to carry the current VM4 threshold rule id
(rules/run_cell.IRMAA_GUARD_RULE); one without it is reported as stale_vm4_rule.

(full grid run) --full: raw/run_counts_full.json counts the full_* sets only (the full grid, run/run_full.sh), with
the run_full chunks and steps from run.log and the ERROR lines logged since the full run started; raw/index.json is
rebuilt with every set (pilot and full_*; each cell carries its set). Without --full the counts and the index hold the
pilot sets only, as the pilot built them (raw/index_pilot.json is the pilot's index as it stood when the pilot ended).
Sets registered in grid_married.py by the Tier 2 step (tier2*, run/grid_tier2.py) are left out of both: their own
drivers count them.

usage: build_index_married.py [--full]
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
import grid_married as gm  # noqa: E402
import replay_married  # noqa: E402

FINISHED = ("ok", "skipped", "owl_failed", "excluded", "unsupported")
PILOT_START = "2026-12-07 06:02:13"  # run_pilot.sh chunk A start (run.log)
FULL_TAG = "run_full"  # (full grid run) run_full.sh's log tag
PILOT_SETS = ("m1", "single_version", "side_e1", "side_vm", "s2", "s2_dir", "s2_60", "s1", "xmax167", "truth_m1_f03",
              "truth_m1_today", "truth_single_version", "truth_s2", "truth_s2_60", "truth_s1", "truth_xmax167")
SET_NOTES = {
    "m1": "F.3: the 8 IV-1 records under mapping M1: the single grid (V0-V7, grid.replay_cells, 252 a record) "
          "plus VM1, VM5 (22 each) and VM4 (optimized plan, 11)",
    "single_version": "F.4: <record>@single, V0, V6, V7, VM1, VM5 on mc100 x 10 scenarios x 2 plans, VM4 optimized",
    "side_e1": "F.4: the 52 broad single cases, E1 cells (V0 on mc100 x 11 scenarios x 2 plans; V1-V7 on base mc100; "
               "V0 on base s1001x1000); run by the audit's E1b re-run (2026-12-07 05:33), before this pilot run",
    "side_vm": "F.4: the 52 broad single cases, VM1 and VM5 (mc100 x 10 scenarios x 2 plans + base s1001x1000) and "
               "VM4 (optimized plan)",
    "s2": "F.4 (override, in full): <record>@S2, V0, V7, VS1 on mc100 x 10 scenarios x 2 plans + V0 base s1001x1000",
    "s2_dir": "(audit round 1) <record>@S2, VS1 and V7 on base s1001x1000 x 2 plans (design D.3 item 5)",
    "s2_60": "F.4: <record>@S2-60, base scenario, V0, V7, VS1 on mc100 x 2 plans",
    "s1": "F.4: <record>@S1, base scenario, V0, V7, VS1 on mc100 x 2 plans",
    "xmax167": "F.4: <record>@xmax167, base scenario, optimized plan, V0 and V7 on mc100",
    "truth_m1_f03": "Owl per-path truth CFG=F03, the 8 M1 records, 10 scenarios x 2 plans",
    "truth_m1_today": "Owl per-path truth CFG=today (Owl as committed), the 8 M1 records, base scenario x 2 plans",
    "truth_single_version": "CFG=F03, <record>@single, 10 scenarios x 2 plans",
    "truth_s2": "CFG=F03, <record>@S2, 10 scenarios x 2 plans",
    "truth_s2_60": "CFG=F03, <record>@S2-60, base scenario x 2 plans",
    "truth_s1": "CFG=F03, <record>@S1, base scenario x 2 plans",
    "truth_xmax167": "CFG=F03, <record>@xmax167, base scenario, optimized plan",
    # (full grid run) the full_* sets (grid_married.py; run/run_full.sh)
    "full_m1": "full grid, F.3: every ok M1 record of the 11 other specs (draws r0-r7): grid.replay_cells (252) + VM1, "
               "VM5 (22 each) + VM4 (optimized plan, 11), 307 a record",
    "full_single_version": "full grid, F.4: <record>@single for draws r0-r3 where both the single version and the M1 "
                           "record are ok (the T6 pairs): V0, V6, V7, VM1, VM5 on mc100 x 10 scenarios x 2 plans + "
                           "VM4 optimized (110)",
    "full_s2": "full grid: <record>@S2 in full on BU-4: V0, V7, VS1 on mc100 x 10 scenarios x 2 plans + V0 base "
               "s1001x1000 (62)",
    "full_s2_dir": "full grid: <record>@S2 on BU-4, VS1 and V7 on base s1001x1000 x 2 plans (4)",
    "full_s2_base": "full grid: <record>@S2 on every other ok record, base scenario, V0, V7, VS1 on mc100 x 2 plans (6)",
    "full_s2_60": "full grid: <record>@S2-60 on every ok record, base scenario, V0, V7, VS1 on mc100 x 2 plans (6)",
    "full_s1": "full grid: <record>@S1 on every ok record, base scenario, V0, V7, VS1 on mc100 x 2 plans (6)",
    "full_truth_m1_f03": "full grid: CFG=F03, every ok M1 record, 10 scenarios x 2 plans",
    "full_truth_m1_today": "full grid: CFG=today (Owl as committed), ok M1 records of draws r0 and r1 of every spec, "
                           "base scenario x 2 plans",
    "full_truth_single_version": "full grid: CFG=F03, the full_single_version cases, 10 scenarios x 2 plans",
    "full_truth_s2": "full grid: CFG=F03, BU-4 <record>@S2, 10 scenarios x 2 plans",
    "full_truth_s2_base": "full grid: CFG=F03, <record>@S2 of every other ok record, base scenario x 2 plans",
    "full_truth_s2_60": "full grid: CFG=F03, <record>@S2-60, base scenario x 2 plans",
    "full_truth_s1": "full grid: CFG=F03, <record>@S1, base scenario x 2 plans",
}


def rel(path):
    return os.path.relpath(path, grid.RAW) if path else None


def log_events():
    lines = open(grid.LOG).read().splitlines() if os.path.exists(grid.LOG) else []
    rx = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) \[([^\]]+)\] (.*)$")
    events, cur = [], None
    for ln in lines:
        mm = rx.match(ln)
        if mm:
            cur = [datetime.strptime(mm.group(1), "%Y-%m-%d %H:%M:%S"), mm.group(2), mm.group(3)]
            events.append(cur)
        elif cur is not None:  # a traceback line continues the previous event
            cur[2] += "\n" + ln
    return events


def full_start(events):
    """(full grid run) The time of the first run_full.sh log line (None before the full run started)."""
    for t, who, _ in events:
        if who.startswith(FULL_TAG):
            return t
    return None


def steps_and_errors(events, tag="run_pilot", start=PILOT_START):
    """The pilot run's steps (run_pilot.sh start/end lines), each driver's finish line, and the ERROR lines logged
    since the pilot run started. (full grid run) tag="run_full" and start=the full run's first log line: the same
    for run_full.sh."""
    t_start = start if isinstance(start, datetime) else datetime.strptime(start, "%Y-%m-%d %H:%M:%S")
    steps, open_, chunks, finish, errors = [], {}, {}, [], []
    last_t = cut_t = None  # the previous log event (any process); the last log line of a cut-off run
    for t, who, msg in events:
        if t < t_start:
            last_t = t
            continue
        if who.startswith(tag):
            chunk = who.split()[-1]
            if msg.startswith("start "):
                if (chunk, msg[6:]) in open_:  # (resume) the same step started again: the earlier run was cut off
                    t0 = open_.pop((chunk, msg[6:]))
                    steps.append({"chunk": chunk, "step": msg[6:], "start": str(t0), "end": str(cut_t),
                                  "exit": "interrupted (container restart); resumed below",
                                  "wall_min": round((cut_t - t0).total_seconds() / 60, 2)})
                open_[(chunk, msg[6:])] = t
            elif msg.startswith("end "):
                name, _, rc = msg[4:].partition(" exit ")
                t0 = open_.pop((chunk, name), None)
                steps.append({"chunk": chunk, "step": name, "start": str(t0), "end": str(t), "exit": rc,
                              "wall_min": round((t - t0).total_seconds() / 60, 2) if t0 else None})
            elif msg.startswith("chunk ") and " start" in msg:
                c = chunks.setdefault(chunk, {})
                if "start" in c and "end" not in c:  # (resume) the chunk was cut off before its "done" line
                    cut_t = last_t  # the last log line of the cut-off run
                    t0 = datetime.fromisoformat(c["start"])
                    c.setdefault("interrupted", []).append(
                        {"start": c["start"], "last_log": str(last_t),
                         "wall_min": round((last_t - t0).total_seconds() / 60, 2)})
                c["start"] = str(t)
            elif msg.startswith("chunk ") and msg.endswith(" done"):
                c = chunks.setdefault(chunk, {})
                c["end"] = str(t)
                if "start" in c:
                    c["wall_min"] = round((t - datetime.fromisoformat(c["start"])).total_seconds() / 60, 2)
        elif " finished: " in msg and (msg.startswith("replay phase") or msg.startswith("truth CFG=")):
            finish.append({"time": str(t), "pid": who, "line": msg})
        if msg.startswith("ERROR"):
            errors.append({"time": str(t), "pid": who, "line": msg[:4000]})
        if who != "resume":  # a note written when a run was resumed is not part of the cut-off run
            last_t = t
    for (chunk, name), t0 in open_.items():
        steps.append({"chunk": chunk, "step": name, "start": str(t0), "end": None, "exit": "running or interrupted"})
    return steps, chunks, finish, errors


def read_cell(path):
    with open(path) as f:
        return json.load(f)


def main(full=False):
    rule = replay_married.vm4_rule()
    pilot_t = time.mktime(time.strptime(PILOT_START, "%Y-%m-%d %H:%M:%S"))
    events = log_events()
    f_start = full_start(events)
    full_t = time.mktime(f_start.timetuple()) if f_start else None
    all_sets = list(gm.REPLAY_SETS) + list(gm.TRUTH_SETS)
    pilot_sets = [n for n in all_sets if n in PILOT_SETS]
    full_sets = [n for n in all_sets if n.startswith("full_")]
    index_sets = pilot_sets + full_sets if full else pilot_sets  # (full grid run) Tier 2 sets: their own drivers
    count_sets = full_sets if full else pilot_sets
    cells, by_set = [], {}
    compute = {"replay_cell_s": 0.0, "truth_F03_cell_s": 0.0, "truth_today_cell_s": 0.0}
    listed = set()

    def bump(d, k, status):
        d.setdefault(k, {}).setdefault(status, 0)
        d[k][status] += 1

    for name in index_sets:
        is_full = name.startswith("full_")
        kind = "replay" if name in gm.REPLAY_SETS else "truth"
        cl = gm.replay_cells(name) if kind == "replay" else gm.truth_cells(name)
        s = {"kind": kind, "note": SET_NOTES.get(name), "cells": len(cl), "status": {}, "by_case": {},
             "by_variant" if kind == "replay" else "by_cfg": {}, "by_bank": {}, "by_plan": {}, "by_scenario": {},
             "cell_s": 0.0, "made_before_full_run" if is_full else "made_before_pilot_run": 0}
        for c in cl:
            if kind == "replay":
                case, p, sc, b, v = c
                path = grid.replay_path(case, p, sc, b, v)
                d = {"set": name, "kind": kind, "case": case, "plan": p, "scenario": sc, "bank": b, "variant": v}
            else:
                case, p, sc, v = c
                b = grid.BANK_SMALL
                path = grid.truth_path(case, p, sc, b, v)
                d = {"set": name, "kind": kind, "case": case, "plan": p, "scenario": sc, "bank": b, "owl_cfg": v}
            if os.path.exists(path):
                listed.add(rel(path))
                try:
                    j = read_cell(path)
                except Exception as error:  # noqa: BLE001
                    j = None
                    d.update(status="error", file=rel(path), reason=f"unreadable: {error}")
                if j is not None:
                    st = j.get("status")
                    if kind == "replay" and v == "VM4" and st == "ok" and j.get("irmaa_guard_rule") != rule:
                        st = "stale_vm4_rule"
                    d.update(status=st, file=rel(path), date_pin=j.get("date_pin"), tier=j.get("tier"),
                             mapping=j.get("mapping"))
                    if kind == "replay":
                        d["rules_rev"] = j.get("rules_rev")
                        if v == "VM4":
                            d["irmaa_guard_rule"] = j.get("irmaa_guard_rule")
                    if j.get("reason"):
                        d["reason"] = j["reason"]
                    if not is_full and os.path.getmtime(path) < pilot_t:
                        d["made_before_pilot_run"] = True
                        s["made_before_pilot_run"] += 1
                    if is_full and (full_t is None or os.path.getmtime(path) < full_t):
                        d["made_before_full_run"] = True
                        s["made_before_full_run"] += 1
                    if st == "ok":
                        fig = j.get("figures") or {}
                        d["success"] = fig.get("probability_of_success")
                        d["sustainable_spending"] = fig.get("sustainable_spending")
                        d["wall_s"] = j.get("wall_s")
                        w = j.get("wall_s") or 0.0
                        s["cell_s"] += w
                        if kind == "replay":
                            d["ties"] = j.get("ties")
                            if name in count_sets:
                                compute["replay_cell_s"] += w
                        else:
                            if name in count_sets:
                                compute[f"truth_{v}_cell_s"] += w
                            if j.get("decisions_file"):
                                d["decisions_file"] = rel(os.path.join(os.path.dirname(path), j["decisions_file"]))
            else:
                d.update(status="missing", file=None)
            cells.append(d)
            st = d["status"]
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

    # (full grid run) the cells of the sets left out of this index (the Tier 2 step's sets, counted by their own
    # drivers) are not stray: their existing files are counted by set under "other_step_files"
    other_step, other_listed = {}, set()
    for name in all_sets:
        if name in index_sets:
            continue
        if name in gm.REPLAY_SETS:
            paths = [grid.replay_path(*c) for c in gm.replay_cells(name)]
        else:
            paths = [grid.truth_path(c[0], c[1], c[2], grid.BANK_SMALL, c[3]) for c in gm.truth_cells(name)]
        have = [rel(q) for q in paths if os.path.exists(q)]
        other_step[name] = {"cells": len(paths), "files": len(have)}
        other_listed.update(have)
    stray = sorted(rel(f) for f in glob.glob(os.path.join(grid.REPLAY_OUT, "*", "*.json"))
                   + glob.glob(os.path.join(grid.TRUTH_OUT, "*", "*.json"))
                   if rel(f) not in listed and rel(f) not in other_listed and not f.endswith(".stale.json"))
    stale_files = sorted(rel(f) for f in glob.glob(os.path.join(grid.REPLAY_OUT, "*", "*.stale.json")))
    tmp_files = sorted(rel(f) for f in glob.glob(os.path.join(grid.RAW, "*", "*", "*.tmp*")))
    if full:
        steps, chunks, finish, errors = steps_and_errors(events, FULL_TAG, f_start or datetime.now())
    else:
        steps, chunks, finish, errors = steps_and_errors(events)

    by_case = {}
    for d in cells:
        if d["set"] in count_sets:
            bump(by_case.setdefault(d["case"], {}), d["set"], d["status"])
    totals = {}
    for name, s in by_set.items():
        if name not in count_sets:
            continue
        k = s["kind"] if s["kind"] == "replay" else f"truth {next(iter(s['by_cfg']))}"
        t = totals.setdefault(k, {"cells": 0, "finished": 0, "status": {}})
        t["cells"] += s["cells"]
        t["finished"] += s["finished"]
        for st, n in s["status"].items():
            t["status"][st] = t["status"].get(st, 0) + n
    problems = [{k: d.get(k) for k in ("set", "case", "plan", "scenario", "bank", "variant", "owl_cfg", "status",
                                        "file", "reason")}
                for d in cells if d["status"] not in FINISHED and d["set"] in count_sets]
    pilot_wall = None
    if chunks:  # (resume) an interrupted run of a chunk counts up to its last log line before the restart
        pilot_wall = round(sum((c.get("wall_min") or 0) + sum(i["wall_min"] for i in c.get("interrupted", []))
                               for c in chunks.values()), 2)
    counts = {
        "built": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pilot": "IV-1 r0-r7 (8 married records) and their arms; the single side grid on the 52 broad single cases",
        "date_pin": grid.DATE_PIN,
        "vm4_rule": rule,
        "complete": all(by_set[n]["complete"] for n in count_sets),
        "totals": totals,
        "by_set": {n: by_set[n] for n in count_sets},
        "by_case": by_case,
        "errors": {"log_error_lines_since_pilot_start": errors, "cells_not_finished": problems,
                   "stale_files": stale_files, "tmp_files": tmp_files, "stray_files": stray,
                   "other_step_files": other_step},
        "compute": {**{k: round(v, 1) for k, v in compute.items()},
                    "note": "summed cell time = the sum of each finished cell's own wall_s (replay: the rule's "
                            "figures and counters; truth: Owl's per-path solves); driver finish lines below give each "
                            "step's summed cell time as the driver measured it (replay: cell + write)"},
        "wall": {"chunks": chunks, "pilot_wall_min_sum_of_chunks": pilot_wall, "steps": steps,
                 "driver_finish_lines": finish},
    }
    if full:  # (full grid run)
        del counts["pilot"]
        counts["full_grid"] = ("the 11 married specs other than IV-1 (BU-4, IV-2, IV-3, IV-5, IV-7, BR-7, SR-1, SR-2, "
                               "SR-3, SR-5, SR-7), draws r0-r7, mapping M1; single versions r0-r3; survivor arms S2 "
                               "(in full on BU-4), S2-60, S1; cells only for ok cases (grid_married.full_*)")
        counts["full_run_start"] = str(f_start) if f_start else None
        counts["errors"]["log_error_lines_since_full_start"] = counts["errors"].pop("log_error_lines_since_pilot_start")
        counts["cases"] = {arm_: {st: [e["id"] for e in grid.manifest()["cases"] if e.get("grid_step") == "full"
                                       and e["arm"] == arm_ and e["status"] == st]
                                  for st in sorted({e["status"] for e in grid.manifest()["cases"]
                                                    if e.get("grid_step") == "full" and e["arm"] == arm_})}
                           for arm_ in ("M1", "single", "S2", "S2-60", "S1")}
        counts["cases_not_ok"] = [  # reported, not dropped: the reason and Owl's maxSpending probe (share of the need)
            {"id": e["id"], "arm": e["arm"], "status": e["status"], "error": e.get("error"),
             "probe_share_of_need": (e.get("max_spending_probe") or {}).get("share_of_need")}
            for e in grid.manifest()["cases"] if e.get("grid_step") == "full" and e["status"] != "ok"]
        counts["wall"]["full_wall_min_sum_of_chunks"] = counts["wall"].pop("pilot_wall_min_sum_of_chunks")
        grid.write_json(os.path.join(grid.RAW, "run_counts_full.json"), counts)
    else:
        grid.write_json(os.path.join(grid.RAW, "run_counts.json"), counts)
    index = {
        "built": counts["built"],
        "grid": {
            "rule": "shares with guardrails (V0, rules_rev 2026-12-06b), variants V1-V7, the married step's VM1, VM4, "
                    "VM5, VS1; no re-solve logic of any kind (no rule calls Owl or any optimizer per path or year)",
            "pilot_records": list(gm.PILOT_RECORDS), "single_cases": len(gm.single_cases()),
            **({"full_m1_records": list(gm.full_m1()), "full_single_versions": list(gm.full_single_pairs()),
                "full_today_records": list(gm.full_today_records())} if full else {}),
            "plans": list(gm.PLANS), "scenarios_all": list(gm.SCEN11), "scenarios_new_sets": list(gm.SCEN10),
            "banks": [gm.SMALL, gm.BIG], "sets": SET_NOTES, "date_pin": grid.DATE_PIN, "vm4_rule": rule,
            "files": "replay/<case>/<plan>__<scenario>__<bank>__<variant>.json (schema broad-replay-cell-1, "
                     "written by rules/run_cell.cell); truth/<case>/<plan>__<scenario>__mc100__owl-<CFG>.json "
                     "(rules/truth_cell.run via run/truth_phase.py) with Owl's per-path decisions in .dec.npz "
                     "(F03 only; per person for a couple)",
        },
        "cases": {e["id"]: {"status": e["status"], "arm": e.get("arm"), "source": e.get("source"),
                            "draw_index": e.get("draw_index")} for e in grid.manifest()["cases"]},
        "counts": {name: s["status"] for name, s in by_set.items()},
        "totals": totals,  # (full grid run) with --full: the full_* sets only (the pilot's are in index_pilot.json)
        "compute": counts["compute"],
        "steps": steps,
        "stray_files": stray,
        "stale_files": stale_files,
        "cells": cells,
    }
    grid.write_json(os.path.join(grid.RAW, "index.json"), index)
    print(json.dumps({"complete": counts["complete"], "totals": totals, "compute": counts["compute"],
                      "errors": len(errors), "not_finished": len(problems), "stray": len(stray),
                      "stale": len(stale_files), "tmp": len(tmp_files), "chunks": chunks}, indent=1, default=str))


if __name__ == "__main__":
    main(full="--full" in sys.argv)
