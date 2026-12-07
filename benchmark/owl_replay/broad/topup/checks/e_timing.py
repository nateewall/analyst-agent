"""Check (e): timing of one full cell (run_cell.cell: seven figures, per-path arrays, counters on, as the grid runs
it), demo optimized base, on mc100 and s1001x1000, for V0, V6 and V7. Three repeats each, serial, single-threaded
BLAS, under the CPU lock. The cells are written to out/timing_cells/ (not to raw/replay). V0's figures are also
compared with the stored cells. Writes out/e_timing.json. usage: flock <lock> python e_timing.py
"""
import json
import os
import statistics
import sys
import time

sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/checks")
from tchk_common import OUT, cases, rules, run_cell, setup, stored_cell, write_json  # noqa: E402

REPS = 3


def main():
    rs = setup("demo")
    res = {}
    os.makedirs(f"{OUT}/timing_cells/demo", exist_ok=True)
    for bank in ("mc100", "s1001x1000"):
        inputs = cases.scenario_inputs(rs, "base", bank)
        for vn in ("V0", "V6", "V7"):
            walls = []
            for _ in range(REPS):
                t = time.perf_counter()
                c = run_cell.cell(rs, "optimized", "base", bank, vn, rules.PRIMARY, True, inputs)
                walls.append(time.perf_counter() - t)
            with open(f"{OUT}/timing_cells/demo/optimized__base__{bank}__{vn}.json", "w") as f:
                json.dump(c, f, separators=(",", ":"))
            row = {"wall_s_runs": [round(w, 3) for w in walls], "wall_s_median": round(statistics.median(walls), 3),
                   "figures": c["figures"], "ties": c["ties"]}
            if vn == "V0":
                old = stored_cell("demo", "optimized", "base", bank, "V0")
                row["stored_wall_s"] = old["wall_s"]
                row["figures_equal_stored"] = old["figures"] == json.loads(json.dumps(c["figures"]))
            res[f"{bank}/{vn}"] = row
            print(bank, vn, row["wall_s_runs"], c["figures"]["probability_of_success"], flush=True)
    print(write_json("e_timing.json", {"case": "demo", "plan": "optimized", "scenario": "base", "reps": REPS,
                                       "cells": res}))


if __name__ == "__main__":
    main()
