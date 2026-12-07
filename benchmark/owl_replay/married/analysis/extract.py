"""Read the married pilot's raw outputs once and write compact tables to analysis/data/.

Reads only:
- married/raw/index.json and every replay and truth cell it lists (ok cells; the 96 skipped V4-on-the-base-plan
  cells are kept as rows with their status);
- broad/raw/index.json and the stored Owl truth cells of the 52 single cases (F03 and today, mc100), read only,
  for the single side grid (design F.4: the side grid reuses the stored single truth);
- married/cases/manifest.json (records, arms) and broad/cases/manifest.json (spec groups of the single cases).
Runs no replay and no Owl solve. Pattern of broad/analysis/extract.py and broad/topup/analysis/extract.py.

Outputs (parquet, in analysis/data/):
- cells.parquet        one row per replay cell: set, arm, record, group, figures, plan facts, main counters
- paths_mc100.parquet  one row per path of every ok mc100 replay cell
- paths_1000.parquet   one row per path of every ok s1001x1000 replay cell (fewer columns)
- truth_cells.parquet  one row per Owl truth cell (married F03 and today; single side F03 and today)
- truth_paths.parquet  one row per path of every ok truth cell
"""

import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from common import ACCT, BROAD, BROAD_RAW, DATA, FULL, MARRIED, RAW, spec_of

# (full married grid) the full grid's set names pooled with the pilot's (full mode only): the arm is in the case id, so
# pooled sets never mix arms; S2 base-scenario-only cells pool with the S2 cells (the scenario column tells them apart)
POOL = {"full_m1": "m1", "full_single_version": "single_version", "full_s2": "s2", "full_s2_base": "s2",
        "full_s2_dir": "s2_dir", "full_s2_60": "s2_60", "full_s1": "s1",
        "full_truth_m1_f03": "truth_m1_f03", "full_truth_m1_today": "truth_m1_today",
        "full_truth_single_version": "truth_single_version", "full_truth_s2": "truth_s2",
        "full_truth_s2_base": "truth_s2", "full_truth_s2_60": "truth_s2_60", "full_truth_s1": "truth_s1"}

FIGS = ("probability_of_success", "shortfall_severity", "sustainable_spending", "median_net_to_heirs",
        "healthcare_risk", "early_retirement_risk", "inflation_risk")
# per-path events of the married rules (rules.PP_EVENTS: broad's 16, the top-up's 4, design B.5's 11)
PP_EVENTS = ("income_cap_binding", "income_cap_conv_cut", "cap_cut_then_topup_pretax", "rmd_floor", "rmd_over_cap",
             "xmax", "topup_any", "topup_pretax", "topup_hsa", "topup_roth", "hsa_cap_shares", "hsa_cap_topup",
             "deposit", "plan_edge_pretax", "plan_edge_hsa", "share_on_empty_pretax",
             "topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left", "topup_raised_income_over_cap",
             "roth_retainer_breach", "income_cap_cut_headroom", "irmaa_tier_above_plan", "irmaa_guard_cut",
             "irmaa_guard_undone", "death_transfer", "survivor_rmd_unmodeled", "rmd_over_cap_p1", "rmd_over_cap_p2",
             "irmaa_guard_short", "irmaa_guard_missed")
USD_1000 = ("topup_pretax", "topup_roth", "topup_pretax_over_cap", "roth_while_pretax_left", "roth_retainer_breach",
            "irmaa_tier_above_plan", "income_cap_cut_headroom", "rmd_over_cap")


def _groups():
    with open(os.path.join(BROAD, "cases", "manifest.json")) as f:
        m = json.load(f)
    g = {c["id"]: (c["source"] if c["source_kind"] == "record" else "vcases") for c in m["cases"]}
    ok = [c["id"] for c in m["cases"] if c["status"] == "ok"]
    return g, ok


GROUP, SINGLE_OK = _groups()


def record_of(case):
    return case.split("@")[0]


def arm_of(entry):
    m = entry.get("mapping")
    return {"broad_single": "broad_single"}.get(m, m)


def group_of(case):
    r = record_of(case)
    return GROUP.get(r, r.split("_")[0])


def _arr(v, dtype=float):
    return np.array([np.nan if x is None else x for x in v], dtype=dtype)


def replay_cell(entry):
    path = os.path.join(RAW, entry["file"])
    head = {k: entry[k] for k in ("set", "case", "plan", "scenario", "bank", "variant", "status")}
    head.update(arm=arm_of(entry), record=record_of(entry["case"]), group=group_of(entry["case"]),
                tier=entry.get("tier"), date_pin=entry.get("date_pin"), rules_rev=entry.get("rules_rev"))
    if FULL:  # (full grid) pooled set name, the raw set and the spec
        head["set_raw"] = entry["set"]
        head["set"] = POOL.get(entry["set"], entry["set"])
        head["spec"] = spec_of(entry["case"]) if "@" in entry["case"] or "_r" in entry["case"] else entry["case"]
    if entry["status"] != "ok":
        return head, None
    with open(path) as f:
        c = json.load(f)
    row = dict(head)
    for k in ("target", "horizon", "age0", "birth_year", "n_paths", "stress_paths", "xmax", "hsa_start", "ties",
              "wall_s", "married_rev"):
        row[k] = c.get(k)
    for k in FIGS:
        row["fig_" + k] = c["figures"][k]
    pi = c["plan_info"]
    row["plan_conv_total_nominal"] = pi["conversions_total_nominal"]
    row["plan_bequest_real"] = pi["bequest_real"]
    row["plan_first_spending_real"] = pi.get("first_spending_real")
    for a, v in pi["plan_empty_years"].items():
        row[f"plan_empty_years_{a}"] = v
    row["people"] = pi.get("people", 1)
    for k in ("n_d", "i_d", "i_s", "survivor_years", "plan_years_head_ge_5k", "plan_years_at_bracket_edge",
              "plan_years_G_zero", "irmaa_plan_tier_fixes"):
        row[k] = pi.get(k)
    row["horizons"] = json.dumps(pi.get("horizons"))
    row["holder_switch_years"] = json.dumps(pi.get("holder_switch_years"))
    tier = pi.get("irmaa_plan_tier")
    row["plan_years_irmaa_tier_pos"] = None if tier is None else int(np.sum(np.array(tier) > 0))
    head_n = pi.get("head_n")
    row["head_n"] = None if head_n is None else json.dumps(head_n)
    row["irmaa_plan_tier"] = None if tier is None else json.dumps(tier)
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
    P = {"case": [entry["case"]] * n, "plan": [entry["plan"]] * n, "scenario": [entry["scenario"]] * n,
         "variant": [entry["variant"]] * n, "path": np.arange(n, dtype=np.int32)}
    P["success"] = np.array(pp["success"], np.int8)
    P["tie"] = np.array(pp["tie"], np.int8)
    P["spending"] = _arr(pp["spending"])
    P["heirs"] = _arr(pp["heirs"])
    P["first_fail_year"] = np.array(pp["first_fail_year"], np.int16)
    P["first_fail_age"] = np.array(pp["first_fail_age"], np.int16)
    P["first_fail_age_p2"] = np.array(pp.get("first_fail_age_p2", [-1] * n), np.int16)
    P["min_spend_ratio"] = _arr(pp["min_spend_ratio"])
    P["lifetime_tax"] = _arr(pp["lifetime_tax"])
    P["lifetime_conversions"] = _arr(pp["lifetime_conversions"])
    ev = pp["events"]
    if entry["bank"] == "mc100":
        P["lifetime_medicare"] = _arr(pp["lifetime_medicare"])
        for a in ACCT:
            P[f"fail_start_{a}"] = _arr(pp["fail_bal_start"][a])
            P[f"fail_left_{a}"] = _arr(pp["fail_bal_left"][a])
            P[f"end_{a}"] = _arr(pp["end_bal"][a])
        for e in PP_EVENTS:
            if e in ev:
                P[f"pp_{e}_years"] = np.array(ev[e]["years"], np.int16)
                P[f"pp_{e}_usd"] = _arr(ev[e]["usd_real"]).astype(np.float32)
            else:
                P[f"pp_{e}_years"] = np.full(n, -1, np.int16)
                P[f"pp_{e}_usd"] = np.full(n, np.nan, np.float32)
    else:
        for e in PP_EVENTS:
            P[f"pp_{e}_years"] = np.array(ev[e]["years"], np.int16) if e in ev else np.full(n, -1, np.int16)
        for e in USD_1000:
            P[f"pp_{e}_usd"] = (_arr(ev[e]["usd_real"]) if e in ev else np.full(n, np.nan)).astype(np.float32)
    return row, pd.DataFrame(P)


def truth_cell(args):
    entry, raw, source = args
    path = os.path.join(raw, entry["file"])
    head = {"source": source, "set": entry.get("set", "broad_truth"), "case": entry["case"], "plan": entry["plan"],
            "scenario": entry["scenario"], "cfg": entry["owl_cfg"], "status": entry["status"],
            "record": record_of(entry["case"]), "group": group_of(entry["case"]),
            "arm": entry.get("mapping", "broad_single"), "date_pin": entry.get("date_pin")}
    if FULL:  # (full grid) pooled set name and the raw set
        head["set_raw"] = head["set"]
        head["set"] = POOL.get(head["set"], head["set"])
    if entry["status"] != "ok":
        return head, None
    with open(path) as f:
        t = json.load(f)
    row = dict(head)
    row["target"] = t["target"]
    row["n_paths"] = t["n_paths"]
    row["wall_s"] = t.get("wall_s")
    for k in FIGS:
        row["fig_" + k] = t["figures"].get(k, np.nan)
    pp = t["per_path"]
    row["bequest_infeasible_on_funded"] = pp.get("bequest_infeasible_on_funded")
    d = t.get("spending_batch_diag")
    if d:
        row["diag_fallback"] = int(np.sum(d["fallback"]))
        row["diag_walkback"] = int(np.sum(d["walkback"]))
        row["diag_cv_kinds"] = json.dumps(sorted(set(str(x).split(" (")[0] for x in d["cv"])))
    n = len(pp["success"])
    P = {"case": [entry["case"]] * n, "plan": [entry["plan"]] * n, "scenario": [entry["scenario"]] * n,
         "cfg": [entry["owl_cfg"]] * n, "path": np.arange(n, dtype=np.int32),
         "owl_success": np.array(pp["success"], np.int8), "owl_spending": _arr(pp["spending"]),
         "owl_heirs": _arr(pp["heirs"])}
    return row, pd.DataFrame(P)


def main():
    # (full grid) the pilot reads the pilot's index (raw/index_pilot.json, the index its tables were built from); the
    # full scope reads raw/index.json (pilot sets plus the full_* sets; the Tier 2 cells are not in it)
    ix_name = "index.json" if FULL else "index_pilot.json"
    if not FULL and not os.path.exists(os.path.join(RAW, ix_name)):
        ix_name = "index.json"
    with open(os.path.join(RAW, ix_name)) as f:
        ix = json.load(f)
    rep = [c for c in ix["cells"] if c["kind"] == "replay"]
    tru = [(c, RAW, "married") for c in ix["cells"] if c["kind"] == "truth"]
    keys = [(c["case"], c["plan"], c["scenario"], c["bank"], c["variant"]) for c in rep]
    assert len(set(keys)) == len(keys), "duplicate replay cell keys"
    print("married index cells", len(ix["cells"]), "replay", len(rep), "truth", len(tru), flush=True)
    with Pool(4) as pool:
        res = pool.map(replay_cell, rep, chunksize=16)
    rows = pd.DataFrame([r for r, _ in res])
    rows.to_parquet(os.path.join(DATA, "cells.parquet"))
    print(rows.groupby(["set", "bank"]).status.value_counts().to_string(), flush=True)
    small = [p for (r, p) in res if p is not None and r["bank"] == "mc100"]
    big = [p for (r, p) in res if p is not None and r["bank"] == "s1001x1000"]
    del res
    pd.concat(small, ignore_index=True).to_parquet(os.path.join(DATA, "paths_mc100.parquet"))
    pd.concat(big, ignore_index=True).to_parquet(os.path.join(DATA, "paths_1000.parquet"))
    del small, big
    print("replay done", flush=True)
    # the single side grid's stored truth (broad run, read only): F03 and today, mc100, the 52 ok single cases
    with open(os.path.join(BROAD_RAW, "index.json")) as f:
        bix = json.load(f)
    side = set(SINGLE_OK)
    btru = [(c, BROAD_RAW, "broad") for c in bix["cells"]
            if c["kind"] == "truth" and c["case"] in side and c["bank"] == "mc100"]
    print("broad truth cells for the 52 single cases", len(btru), flush=True)
    with Pool(4) as pool:
        tres = pool.map(truth_cell, tru + btru, chunksize=16)
    tr = pd.DataFrame([r for r, _ in tres])
    tr.to_parquet(os.path.join(DATA, "truth_cells.parquet"))
    print(tr.groupby(["source", "cfg"]).status.value_counts().to_string(), flush=True)
    pd.concat([p for _, p in tres if p is not None], ignore_index=True).to_parquet(
        os.path.join(DATA, "truth_paths.parquet"))
    info = {"married_index_built": ix.get("built"), "broad_index_built": bix.get("built"),
            "replay_cells": len(rep), "truth_cells_married": len(tru), "truth_cells_broad": len(btru),
            "married_root": MARRIED}
    if FULL:
        info.update(scope="full", index_file=ix_name, pooled_sets=POOL)
    with open(os.path.join(DATA, "extract_info.json"), "w") as f:
        json.dump(info, f, indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    sys.exit(main())
