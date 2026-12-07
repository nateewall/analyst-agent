"""Loader integration: run_cell's case loading against broad/cases/load.py and manifest.json.

1. Every id in manifest.json: the status run_cell would give it without running a cell (the
   manifest's own status for a non-ok case; for an ok case, whether the document loads, is single
   and builds a OwlCase). Married specs that were never built (married_specs_excluded) are refused
   by id. Couples in vcases are refused before any solve.
2. A full cell for one draw of every single spec (BU-1, BU-2, BU-3, BU-5, IV-4; r0), both plans,
   base scenario, mc100, V0: status, the seven figures, wall time, counters present.
Output: checks/out/loader_cases.json
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import cases  # noqa: E402
import run_cell  # noqa: E402

loader = cases._broad_loader()
m = loader.manifest()
res = {"manifest_counts": m["counts"], "plan_start_year": m["plan_start_year"], "ids": {}}
for e in m["cases"]:
    cid = e["id"]
    st = cases.manifest_status(cid)
    if st[0] != "ok":
        res["ids"][cid] = {"status": st[0], "source": "manifest"}
        continue
    doc = cases.get_doc(cid)
    try:
        case = cases.check_single(doc)
        res["ids"][cid] = {"status": "ok", "people": len(case.names), "has_hsa": bool(
            (doc.body["case"]["savings_assets"].get("hsa_savings_balances") or [0])[0] > 0)}
    except cases.Excluded as error:
        res["ids"][cid] = {"status": error.status, "reason": str(error)}
for cid in ["BR-7_r0", "SR-1_r3", "modest_couple", "tests_couple", "age_gap_couple"]:
    try:
        cases.load_run_setup(cid)
        res["ids"][cid] = {"status": "RAN (unexpected)"}
    except cases.Excluded as error:
        res["ids"][cid] = {"status": error.status, "reason": str(error)}
cells = {}
for cid in ["BU-1_r0", "BU-2_r0", "BU-3_r0", "BU-5_r0", "IV-4_r0"]:
    t0 = time.perf_counter()
    rs = cases.load_run_setup(cid)
    setup_s = time.perf_counter() - t0
    inputs = cases.scenario_inputs(rs, "base", "mc100")
    for p in ("optimized", "base"):
        c = run_cell.cell(rs, p, "base", "mc100", "V0", inputs=inputs)
        cells[f"{cid}/{p}"] = {"status": c["status"], "figures": c.get("figures"), "ties": c.get("ties"),
                               "wall_s": c.get("wall_s"), "setup_s": round(setup_s, 2),
                               "counters_present": "counters" in c,
                               "per_path_keys": sorted(c.get("per_path", {}))[:40]}
        print(cid, p, {k: cells[f"{cid}/{p}"][k] for k in ("status", "figures", "wall_s", "setup_s")}, flush=True)
res["cells"] = cells
res["SUMMARY"] = {
    "ids_by_status": {s: sum(1 for v in res["ids"].values() if v["status"] == s)
                      for s in sorted({v["status"] for v in res["ids"].values()})},
    "persona_cells_ok": sum(1 for v in cells.values() if v["status"] == "ok"),
    "persona_cells": len(cells),
}
json.dump(res, open(f"{HERE}/out/loader_cases.json", "w"), indent=1)
print(res["SUMMARY"])
