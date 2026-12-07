"""Read the top-up run's raw outputs once and write compact tables to topup/analysis/data/.

Reads only raw/replay/<case>/<plan>__<scenario>__<bank>__<V0|V6|V7>.json, the Owl truth cells
raw/truth/<case>/<plan>__<scenario>__mc100__owl-F03.json, and cases/manifest.json (status ok = 52 cases).
Runs no replay and no Owl solve. Pattern of broad/analysis/extract.py, restricted to V0, V6 and V7, with the
four top-up events added (topup_pretax_in_room, topup_pretax_over_cap, roth_while_pretax_left,
topup_raised_income_over_cap).

Outputs (parquet, in topup/analysis/data/):
- cells.parquet        one row per replay cell (V0, V6, V7; both banks; 11 scenarios): figures, main counters
- paths_mc100.parquet  one row per path of every mc100 replay cell
- paths_1000.parquet   one row per path of every s1001x1000 replay cell (fewer columns)
- truth_cells.parquet  one row per Owl F03 truth cell (mc100)
- truth_paths.parquet  one row per path of every truth cell
Run under the CPU lock: flock <scratch>/perf/cpu.lock python extract.py
"""

import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from tu_common import ACCT, BANKS, BROAD, DATA, PLANS, PP_EVENTS, RAW, SCEN11, VARS

FIGS = ("probability_of_success", "shortfall_severity", "sustainable_spending", "median_net_to_heirs",
        "healthcare_risk", "early_retirement_risk", "inflation_risk")
USD_1000 = ("topup_pretax_over_cap", "roth_while_pretax_left", "topup_raised_income_over_cap", "topup_roth",
            "topup_pretax")


def manifest():
    with open(os.path.join(BROAD, "cases", "manifest.json")) as f:
        m = json.load(f)
    ok = [c["id"] for c in m["cases"] if c["status"] == "ok"]
    grp = {c["id"]: (c["source"] if c["source_kind"] == "record" else "vcases") for c in m["cases"]}
    return ok, grp


OK, GROUP = manifest()


def _arr(v, dtype=float):
    return np.array([np.nan if x is None else x for x in v], dtype=dtype)


def replay_cell(job):
    case, plan, scen, bank, var = job
    path = os.path.join(RAW, "replay", case, f"{plan}__{scen}__{bank}__{var}.json")
    head = {"case": case, "plan": plan, "scenario": scen, "bank": bank, "variant": var, "group": GROUP[case]}
    if not os.path.exists(path):
        return {**head, "status": "missing"}, None
    with open(path) as f:
        c = json.load(f)
    row = {**head, "status": c["status"], "rules_rev": c.get("rules_rev")}
    if c["status"] != "ok":
        return row, None
    for k in ("target", "horizon", "age0", "n_paths", "stress_paths", "xmax", "hsa_start", "ties", "wall_s"):
        row[k] = c.get(k)
    for k in FIGS:
        row["fig_" + k] = c["figures"][k]
    pi = c["plan_info"]
    row["plan_conv_total_nominal"] = pi["conversions_total_nominal"]
    row["plan_bequest_real"] = pi["bequest_real"]
    cm = c["counters"]["main"]
    row["py_total"] = cm["path_years_total"]
    row["paths_total"] = cm["paths_total"]
    for ev, e in cm["events"].items():
        row[f"ev_{ev}_computed"] = e["computed"]
        row[f"ev_{ev}_py"] = e["path_years"]
        row[f"ev_{ev}_paths"] = e["paths"]
        row[f"ev_{ev}_usd"] = e["usd_real"]
        row[f"ev_{ev}_by_year"] = json.dumps(e["by_year"])
    pp = c["per_path"]
    n = len(pp["success"])
    P = {"case": [case] * n, "plan": [plan] * n, "scenario": [scen] * n, "variant": [var] * n,
         "path": np.arange(n, dtype=np.int32)}
    P["success"] = np.array(pp["success"], np.int8)
    P["tie"] = np.array(pp["tie"], np.int8)
    P["spending"] = _arr(pp["spending"])
    P["heirs"] = _arr(pp["heirs"])
    P["first_fail_year"] = np.array(pp["first_fail_year"], np.int16)
    P["first_fail_age"] = np.array(pp["first_fail_age"], np.int16)
    P["min_spend_ratio"] = _arr(pp["min_spend_ratio"])
    P["lifetime_tax"] = _arr(pp["lifetime_tax"])
    if bank == "mc100":
        for a in ACCT:
            P[f"fail_start_{a}"] = _arr(pp["fail_bal_start"][a])
            P[f"fail_left_{a}"] = _arr(pp["fail_bal_left"][a])
            P[f"end_{a}"] = _arr(pp["end_bal"][a])
        P["stranded_hsa"] = _arr(pp["stranded_hsa"])
        P["lifetime_medicare"] = _arr(pp["lifetime_medicare"])
        P["lifetime_conversions"] = _arr(pp["lifetime_conversions"])
        for ev in PP_EVENTS:
            P[f"pp_{ev}_years"] = np.array(pp["events"][ev]["years"], np.int16)
            P[f"pp_{ev}_usd"] = _arr(pp["events"][ev]["usd_real"])
    else:
        P["lifetime_conversions"] = _arr(pp["lifetime_conversions"])
        for ev in PP_EVENTS:
            P[f"pp_{ev}_years"] = np.array(pp["events"][ev]["years"], np.int16)
        for ev in USD_1000:
            P[f"pp_{ev}_usd"] = _arr(pp["events"][ev]["usd_real"]).astype(np.float32)
    return row, pd.DataFrame(P)


def truth_cell(job):
    case, plan, scen = job
    path = os.path.join(RAW, "truth", case, f"{plan}__{scen}__mc100__owl-F03.json")
    head = {"case": case, "plan": plan, "scenario": scen, "group": GROUP[case]}
    if not os.path.exists(path):
        return {**head, "status": "missing"}, None
    with open(path) as f:
        t = json.load(f)
    row = {**head, "status": t["status"]}
    if t["status"] != "ok":
        return row, None
    row["target"] = t["target"]
    row["n_paths"] = t["n_paths"]
    for k in FIGS:
        row["fig_" + k] = t["figures"].get(k, np.nan)
    pp = t["per_path"]
    row["bequest_infeasible_on_funded"] = pp.get("bequest_infeasible_on_funded")
    n = len(pp["success"])
    P = {"case": [case] * n, "plan": [plan] * n, "scenario": [scen] * n, "path": np.arange(n, dtype=np.int32),
         "owl_success": np.array(pp["success"], np.int8), "owl_spending": _arr(pp["spending"]),
         "owl_heirs": _arr(pp["heirs"])}
    return row, pd.DataFrame(P)


def main():
    jobs = [(c, p, s, b, v) for c in OK for p in PLANS for s in SCEN11 for b in BANKS for v in VARS]
    print("replay cells expected", len(jobs), flush=True)
    with Pool(4) as pool:
        res = pool.map(replay_cell, jobs, chunksize=16)
    rows = pd.DataFrame([r for r, _ in res])
    rows.to_parquet(os.path.join(DATA, "cells.parquet"))
    print(rows.groupby(["variant", "bank"]).status.value_counts().to_string(), flush=True)
    small = [p for (r, p) in res if p is not None and r["bank"] == "mc100"]
    big = [p for (r, p) in res if p is not None and r["bank"] == "s1001x1000"]
    del res
    pd.concat(small, ignore_index=True).to_parquet(os.path.join(DATA, "paths_mc100.parquet"))
    pd.concat(big, ignore_index=True).to_parquet(os.path.join(DATA, "paths_1000.parquet"))
    del small, big
    tjobs = [(c, p, s) for c in OK for p in PLANS for s in SCEN11]
    with Pool(4) as pool:
        tres = pool.map(truth_cell, tjobs, chunksize=16)
    tr = pd.DataFrame([r for r, _ in tres])
    tr.to_parquet(os.path.join(DATA, "truth_cells.parquet"))
    print("truth", tr.status.value_counts().to_dict(), flush=True)
    pd.concat([p for _, p in tres if p is not None], ignore_index=True).to_parquet(
        os.path.join(DATA, "truth_paths.parquet"))
    print("done", flush=True)


if __name__ == "__main__":
    sys.exit(main())
