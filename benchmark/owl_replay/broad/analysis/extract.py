"""Read the broad run's raw outputs once and write compact tables to analysis/data/.

Reads only raw/ (replay cells, Owl truth cells, Owl decision files), raw/index.json and
cases/manifest.json. Runs no replay and no Owl solve. The mc100 market paths are regenerated
(no solve) only to turn Owl's nominal decisions into real dollars with each path's price level.

Outputs (parquet):
- cells.parquet        one row per replay cell (any status), figures and main-replay counters
- paths_mc100.parquet  one row per path of every ok mc100 replay cell (all variants)
- paths_1000.parquet   one row per path of every ok s1001x1000 replay cell (fewer columns)
- truth_cells.parquet  one row per Owl truth cell (F03 and today)
- truth_paths.parquet  one row per path of every ok truth cell
- owl_dec.parquet      per path of every F03 truth cell: Owl's conversions and withdrawals, real
"""

import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BROAD = os.path.dirname(HERE)
RAW = os.path.join(BROAD, "raw")
DATA = os.path.join(HERE, "data")
ACCT = ("taxable", "pretax", "roth", "hsa")
PP_EVENTS = ("income_cap_binding", "income_cap_conv_cut", "cap_cut_then_topup_pretax", "rmd_floor", "rmd_over_cap",
             "xmax", "topup_any", "topup_pretax", "topup_hsa", "topup_roth", "hsa_cap_shares", "hsa_cap_topup",
             "deposit", "plan_edge_pretax", "plan_edge_hsa", "share_on_empty_pretax")
FIGS = ("probability_of_success", "shortfall_severity", "sustainable_spending", "median_net_to_heirs",
        "healthcare_risk", "early_retirement_risk", "inflation_risk")


def groups():
    with open(os.path.join(BROAD, "cases", "manifest.json")) as f:
        m = json.load(f)
    return {c["id"]: (c["source"] if c["source_kind"] == "record" else "vcases") for c in m["cases"]}


GROUP = groups()


def _arr(v, dtype=float):
    return np.array([np.nan if x is None else x for x in v], dtype=dtype)


def replay_cell(entry):
    path = os.path.join(RAW, entry["file"])
    head = {k: entry[k] for k in ("case", "plan", "scenario", "bank", "variant", "status")}
    head["group"] = GROUP.get(entry["case"], "?")
    if entry["status"] != "ok":
        return head, None
    with open(path) as f:
        c = json.load(f)
    row = dict(head)
    for k in ("target", "horizon", "age0", "n_paths", "stress_paths", "xmax", "hsa_start", "other_medical_k",
              "medical_excess", "ties", "pass_at_old_test_1e-3", "wall_s"):
        row[k] = c.get(k)
    for k in FIGS:
        row["fig_" + k] = c["figures"][k]
    pi = c["plan_info"]
    row["plan_conv_total_nominal"] = pi["conversions_total_nominal"]
    row["plan_bequest_real"] = pi["bequest_real"]
    row["plan_share_over_1_years"] = pi["share_over_1_plan_years"]
    row["plan_withdraws_from_empty_years"] = pi["plan_withdraws_from_empty_years"]
    for a, v in pi["plan_empty_years"].items():
        row[f"plan_empty_years_{a}"] = v
    row["scenario_notes"] = json.dumps(c.get("scenario_notes", {}))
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
         "variant": [entry["variant"]] * n, "path": np.arange(n)}
    P["success"] = np.array(pp["success"], np.int8)
    P["tie"] = np.array(pp["tie"], np.int8)
    P["spending"] = _arr(pp["spending"])
    P["heirs"] = _arr(pp["heirs"])
    P["first_fail_year"] = np.array(pp["first_fail_year"], np.int16)
    P["first_fail_age"] = np.array(pp["first_fail_age"], np.int16)
    P["min_spend_ratio"] = _arr(pp["min_spend_ratio"])
    for a in ACCT:
        P[f"fail_start_{a}"] = _arr(pp["fail_bal_start"][a])
        P[f"fail_left_{a}"] = _arr(pp["fail_bal_left"][a])
        P[f"end_{a}"] = _arr(pp["end_bal"][a])
    P["stranded_hsa"] = _arr(pp["stranded_hsa"])
    P["lifetime_tax"] = _arr(pp["lifetime_tax"])
    P["lifetime_medicare"] = _arr(pp["lifetime_medicare"])
    P["lifetime_conversions"] = _arr(pp["lifetime_conversions"])
    for ev in PP_EVENTS:
        P[f"pp_{ev}_years"] = np.array(pp["events"][ev]["years"], np.int16)
        P[f"pp_{ev}_usd"] = _arr(pp["events"][ev]["usd_real"])
    k = len(pp["stress_early"])
    for s in ("stress_healthcare", "stress_early", "stress_inflation"):
        v = np.full(n, -1, np.int8)
        v[:k] = pp[s]
        P[s] = v
    return row, pd.DataFrame(P)


def truth_cell(entry):
    path = os.path.join(RAW, entry["file"])
    cfg = entry["owl_cfg"]
    head = {"case": entry["case"], "plan": entry["plan"], "scenario": entry["scenario"], "cfg": cfg,
            "status": entry["status"], "group": GROUP.get(entry["case"], "?")}
    if entry["status"] != "ok":
        return head, None, None
    with open(path) as f:
        t = json.load(f)
    row = dict(head)
    row["target"] = t["target"]
    row["n_paths"] = t["n_paths"]
    row["wall_s"] = t.get("wall_s")
    row["reused"] = bool(t.get("reused_from"))
    for k in FIGS:
        row["fig_" + k] = t["figures"].get(k, np.nan)
    pp = t["per_path"]
    row["bequest_infeasible_on_funded"] = pp.get("bequest_infeasible_on_funded")
    d = t.get("spending_batch_diag")
    if d:
        row["diag_fallback"] = int(np.sum(d["fallback"]))
        row["diag_walkback"] = int(np.sum(d["walkback"]))
        row["diag_not_converged"] = int(sum(1 for x in d["cv"] if not str(x).startswith(("converged", "oscillatory"))))
        row["diag_cv_kinds"] = json.dumps(sorted(set(str(x).split(" (")[0] for x in d["cv"])))
    n = len(pp["success"])
    P = {"case": [entry["case"]] * n, "plan": [entry["plan"]] * n, "scenario": [entry["scenario"]] * n,
         "cfg": [cfg] * n, "path": np.arange(n), "owl_success": np.array(pp["success"], np.int8),
         "owl_spending": _arr(pp["spending"]), "owl_heirs": _arr(pp["heirs"])}
    sp = t.get("stress_per_path")
    if sp:
        for s, v in sp.items():
            a = np.full(n, -1, np.int8)
            a[:len(v["success"])] = v["success"]
            P["owl_" + s] = a
    dec = None
    df = t.get("decisions_file")
    if df:
        dec = (os.path.join(os.path.dirname(path), df), np.array(pp["success"], bool))
    return row, pd.DataFrame(P), dec


_GAMMA = {}


def gamma_for(scenario, H):
    """Price level per path and year (mc100), as the replay builds it, for real-dollar conversion."""
    key = (scenario, H)
    if key not in _GAMMA:
        os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
        from analyst_agent.counterfactual import BASE
        from analyst_agent.engines.owl import market
        from analyst_agent.placeholders import MARKET_SETS
        lib = market.owl_library()
        sc = lib.resolve(BASE if scenario in ("base", "stress_early", "stress_inflation", "stress_healthcare")
                         else scenario)
        rates = market.paths(sc, market.bank_for(MARKET_SETS["owl-mc-v0"], H), H)
        if scenario == "stress_inflation":
            rates = rates.copy()
            rates[:, :, 3] += 0.02
        g = np.ones((rates.shape[0], H + 1))
        g[:, 1:] = np.cumprod(1.0 + rates[:, :, 3], axis=1)
        _GAMMA[key] = g[:, :H]
    return _GAMMA[key]


def dec_rows(args):
    case, plan, scenario, H, dec_path, success = args
    z = np.load(dec_path)
    g = gamma_for(scenario, H)
    n = len(success)
    out = {"case": [case] * n, "plan": [plan] * n, "scenario": [scenario] * n, "path": np.arange(n)}
    sx, sw = z["spend_x"], z["spend_w"]
    out["owl_spend_conv_real"] = np.sum(sx / g, axis=1)
    for j, a in enumerate(ACCT):
        out[f"owl_spend_w_{a}_real"] = np.sum(sw[:, j, :] / g, axis=1)
    bx = np.full(n, np.nan)
    bw = {a: np.full(n, np.nan) for a in ACCT}
    b10 = np.full(n, np.nan)
    idx = np.flatnonzero(success)
    beq_nan = np.zeros(n, np.int8)
    if len(idx):
        gx = g[idx]
        # np.sum, not np.nansum: a failed maxBequest solve leaves every decision NaN, and must read as
        # missing, not as $0 of conversions (2026-12-06 fix)
        bx[idx] = np.sum(z["beq_x"] / gx, axis=1)
        b10[idx] = np.sum(z["beq_x"][:, :10] / gx[:, :10], axis=1)
        for j, a in enumerate(ACCT):
            bw[a][idx] = np.sum(z["beq_w"][:, j, :] / gx, axis=1)
        beq_nan[idx] = np.isnan(z["beq_x"]).any(axis=1)
    out["owl_beq_nan"] = beq_nan
    out["owl_beq_conv_real"] = bx
    out["owl_beq_conv10_real"] = b10
    for a in ACCT:
        out[f"owl_beq_w_{a}_real"] = bw[a]
    out["owl_spend_nan"] = np.isnan(sx).any(axis=1).astype(np.int8)
    return pd.DataFrame(out)


def main():
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(RAW, "index.json")) as f:
        ix = json.load(f)
    rep = [c for c in ix["cells"] if c["kind"] == "replay"]
    tru = [c for c in ix["cells"] if c["kind"] == "truth"]
    print("index cells", len(ix["cells"]), "replay", len(rep), "truth", len(tru), flush=True)
    with Pool(4) as pool:
        res = pool.map(replay_cell, rep, chunksize=16)
    rows = [r for r, _ in res]
    pd.DataFrame(rows).to_parquet(os.path.join(DATA, "cells.parquet"))
    small = [p for (r, p) in res if p is not None and r["bank"] == "mc100"]
    big = [p for (r, p) in res if p is not None and r["bank"] == "s1001x1000"]
    pd.concat(small, ignore_index=True).to_parquet(os.path.join(DATA, "paths_mc100.parquet"))
    keep = ["case", "plan", "scenario", "variant", "path", "success", "tie", "spending", "first_fail_year",
            "first_fail_age", "stranded_hsa", "lifetime_tax", "lifetime_conversions",
            *[f"fail_start_{a}" for a in ACCT], *[f"fail_left_{a}" for a in ACCT],
            *[f"pp_{e}_years" for e in PP_EVENTS]]
    pd.concat([p[keep] for p in big], ignore_index=True).to_parquet(os.path.join(DATA, "paths_1000.parquet"))
    del res, small, big
    print("replay done", flush=True)
    with Pool(4) as pool:
        tres = pool.map(truth_cell, tru, chunksize=16)
    pd.DataFrame([r for r, _, _ in tres]).to_parquet(os.path.join(DATA, "truth_cells.parquet"))
    pd.concat([p for _, p, _ in tres if p is not None], ignore_index=True).to_parquet(
        os.path.join(DATA, "truth_paths.parquet"))
    horizon = {r["case"]: r["horizon"] for r in rows if r.get("horizon")}
    jobs = [(r["case"], r["plan"], r["scenario"], horizon[r["case"]], d[0], d[1])
            for r, _, d in tres if d is not None]
    print("dec files", len(jobs), flush=True)
    with Pool(4) as pool:
        dres = pool.map(dec_rows, jobs, chunksize=8)
    pd.concat(dres, ignore_index=True).to_parquet(os.path.join(DATA, "owl_dec.parquet"))
    print("done", flush=True)


if __name__ == "__main__":
    sys.exit(main())
