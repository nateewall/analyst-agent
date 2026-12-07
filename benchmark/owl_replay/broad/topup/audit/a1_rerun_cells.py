"""Rerun a few V6/V7 (and V0) cells with the current rules.py and compare exactly with the stored grid cells."""
import json
import sys
import time
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/audit")
from acommon import cases, rules, run_cell, setup, stored, write  # noqa

CELLS = [("demo", "optimized", "base", "mc100", "V7"),
         ("torpedo_single", "optimized", "stress_inflation", "mc100", "V7"),
         ("IV-4_r3", "optimized", "stress_healthcare", "mc100", "V6"),
         ("BU-5_r6", "base", "stress_early", "s1001x1000", "V7"),
         ("BU-3_r1", "optimized", "faster_healthcare_costs", "s1001x1000", "V7"),
         ("BU-2_r4", "optimized", "higher_volatility", "s1001x1000", "V6"),
         ("BU-1_r2", "base", "social_security_cut", "mc100", "V0")]


def cmp(a, b, path, diffs):
    if isinstance(b, dict):
        for k in set(a) | set(b):
            if path == "" and k in ("wall_s", "setup_s"):
                continue
            if k not in a or k not in b:
                diffs.append((path + "/" + k, "missing"))
                continue
            cmp(a[k], b[k], path + "/" + k, diffs)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            diffs.append((path, "len"))
            return
        for i, (x, y) in enumerate(zip(a, b)):
            cmp(x, y, f"{path}[{i}]", diffs)
    else:
        if not (a == b and type(a) is type(b)):
            diffs.append((path, a, b))


rows = []
for cid, plan, scen, bank, var in CELLS:
    t = time.perf_counter()
    rs = setup(cid)
    new = json.loads(json.dumps(run_cell.cell(rs, plan, scen, bank, var)))
    old = stored(cid, plan, scen, bank, var)
    d = []
    cmp(new, old, "", d)
    rows.append({"cell": [cid, plan, scen, bank, var], "n_diffs": len(d), "examples": [list(map(str, x)) for x in d[:5]],
                 "variant_label_stored": old.get("variant_label"), "rules_rev": old.get("rules_rev"),
                 "wall": round(time.perf_counter() - t, 1)})
    print(rows[-1], flush=True)
print(write("a1_rerun_cells.json", rows))
