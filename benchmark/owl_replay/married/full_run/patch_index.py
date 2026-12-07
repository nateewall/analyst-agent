import re
p = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/run/build_index_married.py"
s = open(p).read()
def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old, s.count(old))
    s = s.replace(old, new)

rep('''usage: build_index_married.py
"""''', '''(full grid run) --full: raw/run_counts_full.json counts the full_* sets only (the full grid, run/run_full.sh), with
the run_full chunks and steps from run.log and the ERROR lines logged since the full run started; raw/index.json is
rebuilt with every set (pilot and full_*; each cell carries its set). Without --full the counts and the index hold the
pilot sets only, as the pilot built them (raw/index_pilot.json is the pilot's index as it stood when the pilot ended).

usage: build_index_married.py [--full]
"""''')

rep('''PILOT_START = "2026-12-07 06:02:13"  # run_pilot.sh chunk A start (run.log)''',
'''PILOT_START = "2026-12-07 06:02:13"  # run_pilot.sh chunk A start (run.log)
FULL_TAG = "run_full"  # (full grid run) run_full.sh's log tag''')

rep('''    "truth_xmax167": "CFG=F03, <record>@xmax167, base scenario, optimized plan",
}''', '''    "truth_xmax167": "CFG=F03, <record>@xmax167, base scenario, optimized plan",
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
}''')

rep('''def steps_and_errors(events):
    """The pilot run's steps (run_pilot.sh start/end lines), each driver's finish line, and the ERROR lines logged
    since the pilot run started."""
    t_start = datetime.strptime(PILOT_START, "%Y-%m-%d %H:%M:%S")''',
'''def full_start(events):
    """(full grid run) The time of the first run_full.sh log line (None before the full run started)."""
    for t, who, _ in events:
        if who.startswith(FULL_TAG):
            return t
    return None


def steps_and_errors(events, tag="run_pilot", start=PILOT_START):
    """The pilot run's steps (run_pilot.sh start/end lines), each driver's finish line, and the ERROR lines logged
    since the pilot run started. (full grid run) tag="run_full" and start=the full run's first log line: the same
    for run_full.sh."""
    t_start = start if isinstance(start, datetime) else datetime.strptime(start, "%Y-%m-%d %H:%M:%S")''')

rep('''        if who.startswith("run_pilot"):''', '''        if who.startswith(tag):''')

rep('''def main():
    rule = replay_married.vm4_rule()
    pilot_t = time.mktime(time.strptime(PILOT_START, "%Y-%m-%d %H:%M:%S"))
    cells, by_set = [], {}''',
'''def main(full=False):
    rule = replay_married.vm4_rule()
    pilot_t = time.mktime(time.strptime(PILOT_START, "%Y-%m-%d %H:%M:%S"))
    events = log_events()
    f_start = full_start(events)
    full_t = time.mktime(f_start.timetuple()) if f_start else None
    all_sets = list(gm.REPLAY_SETS) + list(gm.TRUTH_SETS)
    index_sets = all_sets if full else [n for n in all_sets if not n.startswith("full_")]
    count_sets = [n for n in all_sets if n.startswith("full_")] if full else index_sets
    cells, by_set = [], {}''')

rep('''    for name in list(gm.REPLAY_SETS) + list(gm.TRUTH_SETS):
        kind = "replay" if name in gm.REPLAY_SETS else "truth"''',
'''    for name in index_sets:
        is_full = name.startswith("full_")
        kind = "replay" if name in gm.REPLAY_SETS else "truth"''')

rep('''             "cell_s": 0.0, "made_before_pilot_run": 0}''',
'''             "cell_s": 0.0, "made_before_full_run" if is_full else "made_before_pilot_run": 0}''')

rep('''                    if os.path.getmtime(path) < pilot_t:
                        d["made_before_pilot_run"] = True
                        s["made_before_pilot_run"] += 1''',
'''                    if not is_full and os.path.getmtime(path) < pilot_t:
                        d["made_before_pilot_run"] = True
                        s["made_before_pilot_run"] += 1
                    if is_full and (full_t is None or os.path.getmtime(path) < full_t):
                        d["made_before_full_run"] = True
                        s["made_before_full_run"] += 1''')

rep('''                        if kind == "replay":
                            d["ties"] = j.get("ties")
                            compute["replay_cell_s"] += w
                        else:
                            compute[f"truth_{v}_cell_s"] += w''',
'''                        if kind == "replay":
                            d["ties"] = j.get("ties")
                            if name in count_sets:
                                compute["replay_cell_s"] += w
                        else:
                            if name in count_sets:
                                compute[f"truth_{v}_cell_s"] += w''')

rep('''    steps, chunks, finish, errors = steps_and_errors(log_events())''',
'''    if full:
        steps, chunks, finish, errors = steps_and_errors(events, FULL_TAG, f_start or datetime.now())
    else:
        steps, chunks, finish, errors = steps_and_errors(events)''')

rep('''    for d in cells:
        bump(by_case.setdefault(d["case"], {}), d["set"], d["status"])
    totals = {}
    for name, s in by_set.items():''',
'''    for d in cells:
        if d["set"] in count_sets:
            bump(by_case.setdefault(d["case"], {}), d["set"], d["status"])
    totals = {}
    for name, s in by_set.items():
        if name not in count_sets:
            continue''')

rep('''                for d in cells if d["status"] not in FINISHED]''',
'''                for d in cells if d["status"] not in FINISHED and d["set"] in count_sets]''')

rep('''    counts = {
        "built": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pilot": "IV-1 r0-r7 (8 married records) and their arms; the single side grid on the 52 broad single cases",
        "date_pin": grid.DATE_PIN,
        "vm4_rule": rule,
        "complete": all(s["complete"] for s in by_set.values()),
        "totals": totals,
        "by_set": by_set,
        "by_case": by_case,
        "errors": {"log_error_lines_since_pilot_start": errors, "cells_not_finished": problems,
                   "stale_files": stale_files, "tmp_files": tmp_files, "stray_files": stray},''',
'''    counts = {
        "built": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pilot": "IV-1 r0-r7 (8 married records) and their arms; the single side grid on the 52 broad single cases",
        "date_pin": grid.DATE_PIN,
        "vm4_rule": rule,
        "complete": all(by_set[n]["complete"] for n in count_sets),
        "totals": totals,
        "by_set": {n: by_set[n] for n in count_sets},
        "by_case": by_case,
        "errors": {"log_error_lines_since_pilot_start": errors, "cells_not_finished": problems,
                   "stale_files": stale_files, "tmp_files": tmp_files, "stray_files": stray},''')

rep('''    grid.write_json(os.path.join(grid.RAW, "run_counts.json"), counts)''',
'''    if full:  # (full grid run)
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
        counts["wall"]["full_wall_min_sum_of_chunks"] = counts["wall"].pop("pilot_wall_min_sum_of_chunks")
        grid.write_json(os.path.join(grid.RAW, "run_counts_full.json"), counts)
    else:
        grid.write_json(os.path.join(grid.RAW, "run_counts.json"), counts)''')

rep('''        "counts": {name: s["status"] for name, s in by_set.items()},
        "totals": totals,''',
'''        "counts": {name: s["status"] for name, s in by_set.items()},
        "totals": totals,  # (full grid run) with --full: the full_* sets only (the pilot's are in index_pilot.json)''')

rep('''    main()''', '''    main(full="--full" in sys.argv)''')
open(p, "w").write(s)
print("patched")
