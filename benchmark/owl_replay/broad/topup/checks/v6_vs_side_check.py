"""V6 grid cells against the side check, on all 104,000 paths (every ok case x both plans x the 10 scenarios
that count, mc100).

Source of truth: raw/checks/topup_order_paths.parquet (rerun/topup_order_check.py, unrounded floats from
rules.replay_v). The grid cells store per-path dollars rounded to cents and the min ratio to 6 decimals
(run_cell._c, np.round), so the side check's values are rounded the same way before an exact comparison:
  success          per_path.success            == v6_success
  first fail year  per_path.first_fail_year    == v6_first_fail_year
  lifetime tax     per_path.lifetime_tax       == np.round(v6_lifetime_tax, 2)
  bequest          per_path.heirs              == np.round(where(v6_success, v6_bequest_real, 0), 2)
  min ratio        per_path.min_spend_ratio    == np.round(v6_min_ratio, 6)
The V0 grid cells are compared the same way against the side check's V0 columns, and the V7 grid cells against
the build checks' unrounded V7 columns (topup/checks/out/b_paths_v0_v6_v7.parquet). Totals of failing paths
are compared with raw/checks/topup_order_check.json.

Writes topup/checks/out/v6_vs_side_check.json and topup/checks/out/grid_paths_v0_v6_v7_mc100.parquet (the
grid's per-path columns for the 104,000 paths). Light work; run under the CPU lock.
"""
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import pandas as pd

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
OUT = f"{B}/topup/checks/out"
SCEN10 = ["base", "stress_early", "stress_inflation", "stress_healthcare", "lower_returns", "higher_inflation",
          "higher_volatility", "resampled_history", "social_security_cut", "tax_cuts_expire_early"]
PLANS = ("optimized", "base")
FIELDS = {"success": "success", "first_fail_year": "first_fail_year", "lifetime_tax": "lifetime_tax",
          "heirs": "heirs", "min_spend_ratio": "min_spend_ratio"}


def ok_cases():
    m = json.load(open(f"{B}/cases/manifest.json"))
    return [e["id"] for e in m["cases"] if e["status"] == "ok"]


def load_case(cid):
    frames = []
    for sc in SCEN10:
        for plan in PLANS:
            d = None
            for v in ("V0", "V6", "V7"):
                with open(f"{B}/raw/replay/{cid}/{plan}__{sc}__mc100__{v}.json") as f:
                    c = json.load(f)
                assert c["status"] == "ok", (cid, plan, sc, v, c["status"])
                pp = c["per_path"]
                n = len(pp["success"])
                if d is None:
                    d = {"case": [cid] * n, "plan": [plan] * n, "scenario": [sc] * n, "path": np.arange(n)}
                for k in FIELDS:
                    d[f"{v.lower()}_{k}"] = np.asarray(pp[k], dtype=np.int64 if k in ("success", "first_fail_year")
                                                       else float)
            frames.append(pd.DataFrame(d))
    return pd.concat(frames, ignore_index=True)


def expected(df, vn, success, first_fail, tax, bequest, ratio):
    """The side's values in the grid's stored form."""
    s = df[success].to_numpy().astype(np.int64)
    return {"success": s, "first_fail_year": df[first_fail].to_numpy().astype(np.int64),
            "lifetime_tax": np.round(df[tax].to_numpy(float), 2),
            "heirs": np.round(np.where(s == 1, df[bequest].to_numpy(float), 0.0), 2),
            "min_spend_ratio": np.round(df[ratio].to_numpy(float), 6)}


def cmp(m, vn, exp):
    out = {}
    for k in FIELDS:
        a = m[f"{vn}_{k}"].to_numpy()
        b = exp[k]
        ne = a != b
        out[k] = {"paths_compared": int(len(a)), "mismatches": int(ne.sum())}
        if ne.any():
            out[k]["max_abs_diff"] = float(np.max(np.abs(a[ne].astype(float) - b[ne].astype(float))))
            out[k]["examples"] = m.loc[ne, ["case", "plan", "scenario", "path"]].head(5).to_dict("records")
    return out


def main():
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4) as pool:
        grid = pd.concat(pool.map(load_case, ok_cases()), ignore_index=True)
    key = ["case", "plan", "scenario", "path"]
    side = pd.read_parquet(f"{B}/raw/checks/topup_order_paths.parquet")
    bpaths = pd.read_parquet(f"{OUT}/b_paths_v0_v6_v7.parquet")
    side_json = json.load(open(f"{B}/raw/checks/topup_order_check.json"))
    out = {"what": "grid cells (raw/replay, mc100, 10 scenarios) against the side check "
                   "raw/checks/topup_order_paths.parquet (V6 and V0) and the build checks' "
                   "topup/checks/out/b_paths_v0_v6_v7.parquet (V7); side values rounded as run_cell stores them "
                   "(cents; min ratio to 6 decimals), then exact equality",
           "paths_grid": int(len(grid)), "paths_side": int(len(side)), "paths_build_check": int(len(bpaths))}
    m = side.merge(grid, on=key, how="outer", suffixes=("_side", ""), indicator=True)
    out["unmatched_rows_side"] = int((m["_merge"] != "both").sum())
    m = m[m["_merge"] == "both"].drop(columns="_merge").reset_index(drop=True)
    exp6 = expected(m, "v6", "v6_success_side", "v6_first_fail_year_side", "v6_lifetime_tax_side",
                    "v6_bequest_real", "v6_min_ratio")
    exp0 = expected(m, "v0", "v0_success_side", "v0_first_fail_year_side", "v0_lifetime_tax_side",
                    "v0_bequest_real", "v0_min_ratio")
    out["v6_vs_side_check"] = cmp(m, "v6", exp6)
    out["v0_vs_side_check"] = cmp(m, "v0", exp0)
    m7 = bpaths.merge(grid, on=key, how="outer", suffixes=("_b", ""), indicator=True)
    out["unmatched_rows_build_check"] = int((m7["_merge"] != "both").sum())
    m7 = m7[m7["_merge"] == "both"].drop(columns="_merge").reset_index(drop=True)
    exp7 = expected(m7, "v7", "v7_success_b", "v7_first_fail", "v7_lifetime_tax_b", "v7_bequest_real", "v7_min_ratio")
    out["v7_vs_build_check"] = cmp(m7, "v7", exp7)
    v0f, v6f, v7f = grid.v0_success == 0, grid.v6_success == 0, grid.v7_success == 0
    tot = {"v0_fails": int(v0f.sum()), "v6_fails": int(v6f.sum()), "v7_fails": int(v7f.sum()),
           "v6_funds_where_v0_fails": int((v0f & ~v6f).sum()), "v6_fails_where_v0_funds": int((~v0f & v6f).sum()),
           "v7_funds_where_v0_fails": int((v0f & ~v7f).sum()), "v7_fails_where_v0_funds": int((~v0f & v7f).sum()),
           "v7_funds_where_v6_fails": int((v6f & ~v7f).sum()), "v7_fails_where_v6_funds": int((~v6f & v7f).sum())}
    out["grid_totals_mc100_10_scenarios"] = tot
    out["side_check_json"] = {k: side_json[k] for k in ("paths", "v0_fails", "v6_fails", "v6_funds_where_v0_fails",
                                                         "v6_fails_where_v0_funds")}
    out["totals_match_side_check_json"] = (len(grid) == side_json["paths"] and all(
        tot[k] == side_json[k] for k in ("v0_fails", "v6_fails", "v6_funds_where_v0_fails", "v6_fails_where_v0_funds")))
    b = json.load(open(f"{OUT}/b_v6_vs_side_check.json"))["counts_mc100_10_scenarios"]
    out["totals_match_build_check_b"] = all(tot[k] == b[k] for k in tot)
    out["v6_ok"] = (out["unmatched_rows_side"] == 0 and len(grid) == 104000 and
                    all(v["mismatches"] == 0 for v in out["v6_vs_side_check"].values()))
    out["v0_ok"] = all(v["mismatches"] == 0 for v in out["v0_vs_side_check"].values())
    out["v7_ok"] = (out["unmatched_rows_build_check"] == 0 and
                    all(v["mismatches"] == 0 for v in out["v7_vs_build_check"].values()))
    out["ok"] = out["v6_ok"] and out["v0_ok"] and out["v7_ok"] and out["totals_match_side_check_json"]
    out["wall_s"] = round(time.perf_counter() - t0, 1)
    grid.to_parquet(f"{OUT}/grid_paths_v0_v6_v7_mc100.parquet")
    path = f"{OUT}/v6_vs_side_check.json"
    with open(path + ".tmp", "w") as f:
        json.dump(out, f, indent=1, default=str)
    os.replace(path + ".tmp", path)
    print(path)
    print(json.dumps(out, indent=1, default=str))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
