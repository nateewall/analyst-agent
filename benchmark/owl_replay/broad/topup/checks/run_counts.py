"""Cell counts of the top-up run, from the rebuilt raw/index.json (run/build_index.py) and topup/run_topup.log.

For every replay variant and bank: cells by status (ok / error / skipped / missing) over the 52 ok cases, and
separately the cells of the cases the replay cannot run (their case status). For V0, V6 and V7 also: the
summed cell time (wall_s in the cells), the failing paths summed over the 10 scenarios that count
(faster_healthcare_costs left out) and over all 11, from each cell's probability_of_success x n_paths.
Writes topup/checks/out/run_counts.json. Light work.
"""
import collections
import json
import os
import re

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
OUT = f"{B}/topup/checks/out"
LOG = f"{B}/topup/run_topup.log"
N_PATHS = {"mc100": 100, "s1001x1000": 1000}


def main():
    idx = json.load(open(f"{B}/raw/index.json"))
    ok_ids = {c for c, e in idx["cases"].items() if e["status"] == "ok"}
    rep = [c for c in idx["cells"] if c["kind"] == "replay"]
    by = collections.defaultdict(collections.Counter)
    other = collections.defaultdict(collections.Counter)
    for c in rep:
        k = f"{c['variant']}/{c['bank']}"
        (by if c["case"] in ok_ids else other)[k][c["status"]] += 1
    counts = {k: {"ok": v.get("ok", 0), "error": v.get("error", 0), "skipped": v.get("skipped", 0),
                  "missing": v.get("missing", 0), **{s: n for s, n in v.items()
                                                      if s not in ("ok", "error", "skipped", "missing")}}
              for k, v in sorted(by.items())}
    topup = {}
    for v in ("V0", "V6", "V7"):
        for b in ("mc100", "s1001x1000"):
            cells = [c for c in rep if c["variant"] == v and c["bank"] == b and c["case"] in ok_ids]
            okc = [c for c in cells if c["status"] == "ok"]
            fails10 = sum(round((1 - c["success"]) * N_PATHS[b]) for c in okc if c["scenario"] != "faster_healthcare_costs")
            fails11 = sum(round((1 - c["success"]) * N_PATHS[b]) for c in okc)
            topup[f"{v}/{b}"] = {"cells": len(cells), "ok": len(okc),
                                 "paths_10_scenarios": N_PATHS[b] * sum(c["scenario"] != "faster_healthcare_costs"
                                                                        for c in okc),
                                 "failing_paths_10_scenarios": fails10, "failing_paths_11_scenarios": fails11,
                                 "summed_cell_wall_s": round(sum(c.get("wall_s") or 0 for c in okc), 1)}
    lines = open(LOG).read().splitlines() if os.path.exists(LOG) else []
    errors = [ln for ln in lines if " ERROR " in ln]
    fin = [ln for ln in lines if "finished:" in ln]
    starts = [ln for ln in lines if "replay phase all:" in ln and "jobs" in ln]
    out = {
        "source": "raw/index.json (rebuilt by run/build_index.py after the top-up run) and topup/run_topup.log",
        "index_built": idx["built"],
        "ok_cases": len(ok_ids), "cases_in_manifest": len(idx["cases"]),
        "replay_cells_ok_cases_by_variant_bank": counts,
        "replay_cells_non_ok_cases_by_variant_bank": {k: dict(v) for k, v in sorted(other.items())},
        "topup_run_V0_V6_V7": topup,
        "topup_run_expected_cells_per_variant_bank": 52 * 2 * 11,
        "topup_run_all_ok": all(topup[k]["ok"] == 52 * 2 * 11 for k in topup),
        "log_error_lines": len(errors),
        "log_error_examples": errors[:5],
        "log_start_lines": starts,
        "log_finish_lines": fin,
        "index_counts": idx["counts"],
        "stray_files": len(idx["stray_files"]),
    }
    m = [re.search(r"finished: (\d+) cells, (\d+) errors, ([\d.]+) min wall, (\d+)s summed", ln) for ln in fin]
    out["log_finished"] = [{"cells": int(x.group(1)), "errors": int(x.group(2)), "wall_min": float(x.group(3)),
                            "summed_cell_s": int(x.group(4))} for x in m if x]
    os.makedirs(OUT, exist_ok=True)
    path = f"{OUT}/run_counts.json"
    with open(path + ".tmp", "w") as f:
        json.dump(out, f, indent=1)
    os.replace(path + ".tmp", path)
    print(path)
    print(json.dumps({k: v for k, v in out.items() if k != "index_counts"}, indent=1))


if __name__ == "__main__":
    main()
