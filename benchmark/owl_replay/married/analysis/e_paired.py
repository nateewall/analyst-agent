"""E. Married against single, paired (trigger T6, design D.1): each married IV-1 record (mapping M1) against its own
single version (<record>@single: same money, need and draws; single filing, one SS stream, one premium), on the
same 100 market paths, 10 scenarios, both plans, V0 only.

Per record: rule failures per 100 paths at 0.1% and at b_m (and the other bands), all failures, Owl failures, the
median heirs gap to Owl on paths both fund (per path, rule heirs / Owl heirs - 1), and the mapping offsets of
checks/out/mapping_offsets.csv. The differences married minus single carry a record-cluster bootstrap 95% CI (8
records). T6 fires when the CI of the rule-failure difference lies above 0, or the married heirs gap is more than 2
points worse than the single one.

For context only (unpaired; the funded ratios differ): married IV-1 against the 8 single IV-4 cases of the broad run
(single side grid V0 with the stored truth). Writes tables/E_*.csv, E_t6.json and E.md.
"""

import json
import os

import numpy as np
import pandas as pd

from common import BANDS, MARRIED, PLANS, RECORDS, bands_with_bm, bm, bname, fmt_ci, load, md, rule_fail, \
    rule_funds_owl_fails, save, save_json, write_md, DATA, cluster_boot_fast

N_BOOT_MEDIAN = 4000


def per_path(W, v="V0"):
    """Per-path flags of one variant against Owl: rule failure at each band, failure, Owl failure, heirs gap."""
    out = W[["case", "plan", "scenario", "path", "target", "owl_success", "owl_spending", "owl_heirs"]].copy()
    out["fail"] = (W[f"{v}_success"] == 0).astype(int)
    out["owl_fail"] = (W.owl_success == 0).astype(int)
    for b in bands_with_bm():
        out[f"rf_{bname(b)}"] = rule_fail(W, f"{v}_spending", f"{v}_success", b).astype(int)
    out["rf_bm"] = rule_fail(W, f"{v}_spending", f"{v}_success", bm()).astype(int)
    out["rfof"] = rule_funds_owl_fails(W, f"{v}_success", 0.001).astype(int)
    both = (W[f"{v}_success"] == 1) & (W.owl_success == 1) & (W.owl_heirs > 0)
    out["both_fund"] = both.astype(int)
    out["heirs"] = W[f"{v}_heirs"]
    out["heirs_gap_pct"] = np.where(both, 100 * (W[f"{v}_heirs"] / W.owl_heirs.where(W.owl_heirs > 0) - 1), np.nan)
    return out


def summarise(P, keys):
    cols = [c for c in P.columns if c.startswith("rf_")]
    agg = {"paths": ("path", "size"), "fail": ("fail", "sum"), "owl_fail": ("owl_fail", "sum"),
           "rfof": ("rfof", "sum"), "both_fund": ("both_fund", "sum"),
           "median_heirs_gap_pct": ("heirs_gap_pct", "median"), "median_heirs": ("heirs", "median")}
    agg.update({c: (c, "sum") for c in cols})
    g = P.groupby(keys).agg(**agg).reset_index()
    g["fail_pct"] = 100 * g.fail / g.paths
    g["owl_fail_pct"] = 100 * g.owl_fail / g.paths
    for c in cols:
        g[f"{c}_per100"] = 100 * g[c] / g.paths
    return g


def median_boot(Pm, Ps, n_boot=N_BOOT_MEDIAN, seed=20261207):
    """Record-cluster bootstrap of (married median heirs gap) - (single median heirs gap), pooled over paths."""
    recs = sorted(Pm.record.unique())
    gm = {r: Pm.loc[Pm.record == r, "heirs_gap_pct"].dropna().to_numpy() for r in recs}
    gs = {r: Ps.loc[Ps.record == r, "heirs_gap_pct"].dropna().to_numpy() for r in recs}
    est = np.median(np.concatenate(list(gm.values()))) - np.median(np.concatenate(list(gs.values())))
    rng = np.random.default_rng(seed)
    vals = np.empty(n_boot)
    for b in range(n_boot):
        pick = rng.integers(0, len(recs), len(recs))
        vals[b] = (np.median(np.concatenate([gm[recs[i]] for i in pick]))
                   - np.median(np.concatenate([gs[recs[i]] for i in pick])))
    return float(est), float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def main():
    b_m = bm()
    Wm = pd.read_parquet(os.path.join(DATA, "c_m1_paths.parquet"))
    Ws = pd.read_parquet(os.path.join(DATA, "c_sv_paths.parquet"))
    Pm = per_path(Wm)
    Pm["record"] = Pm.case
    Ps = per_path(Ws)
    Ps["record"] = Ps.case.str.replace("@single", "", regex=False)
    Pm["side"], Ps["side"] = "married", "single version"
    P = pd.concat([Pm, Ps], ignore_index=True)

    R = summarise(P, ["side", "record", "plan"])
    Rb = summarise(P, ["side", "record"]).assign(plan="both")
    Rall = summarise(P, ["side", "plan"]).assign(record="all")
    Rall2 = summarise(P, ["side"]).assign(record="all", plan="both")
    R = pd.concat([R, Rb, Rall, Rall2], ignore_index=True)
    save(R, "E_t6_by_record")

    # wide per record: married minus single
    rf_cols = ["rf_0.1%", "rf_bm", "fail", "owl_fail"]
    A = Rb.pivot(index="record", columns="side", values=rf_cols + ["paths", "median_heirs_gap_pct", "median_heirs"])
    A.columns = [f"{c}|{s}" for c, s in A.columns]
    A = A.reset_index()
    for c in rf_cols:
        A[f"{c}_per100_diff"] = 100 * (A[f"{c}|married"] - A[f"{c}|single version"]) / A["paths|married"]
    A["heirs_gap_diff_pp"] = A["median_heirs_gap_pct|married"] - A["median_heirs_gap_pct|single version"]
    sv_med = A["median_heirs|single version"]
    A["median_heirs_married_vs_single_pct"] = 100 * (A["median_heirs|married"] / sv_med.where(sv_med > 0) - 1)
    off = pd.read_csv(os.path.join(MARRIED, "checks", "out", "mapping_offsets.csv"))
    A = A.merge(off, on="record", how="left")
    draws = json.load(open(os.path.join(MARRIED, "map", "married_draws.json")))
    fr = {x["id"]: x["derived"].get("funded_ratio") for x in draws["records"]}
    A["funded_ratio"] = A.record.map(fr)
    save(A, "E_t6_married_minus_single")

    # record-cluster bootstrap of the differences (per 100 paths), every band and both plans
    rows = []
    for plan in ("both", *PLANS):
        X = R[(R.record != "all") & (R.plan == plan)]
        m = X[X.side == "married"].set_index("record").sort_index()
        s = X[X.side == "single version"].set_index("record").sort_index()
        assert (m.paths == s.paths).all()
        for c in [f"rf_{bname(b)}" for b in bands_with_bm()] + ["rf_bm", "fail", "owl_fail", "rfof"]:
            (e, lo, hi), = cluster_boot_fast((m[c] - s[c]).to_numpy()[:, None], m.paths.to_numpy())
            (em, _, _), = cluster_boot_fast(m[c].to_numpy()[:, None], m.paths.to_numpy())
            (es, _, _), = cluster_boot_fast(s[c].to_numpy()[:, None], s.paths.to_numpy())
            rows.append({"plan": plan, "measure": c, "married_per100": em, "single_per100": es,
                         "diff_per100": e, "lo": lo, "hi": hi, "married_count": int(m[c].sum()),
                         "single_count": int(s[c].sum()),
                         "records_married_higher": int((m[c] > s[c]).sum()),
                         "records_married_lower": int((m[c] < s[c]).sum())})
    D = pd.DataFrame(rows)
    save(D, "E_t6_diff_ci")
    hd = median_boot(Pm, Ps)
    hd_plan = {p: median_boot(Pm[Pm.plan == p], Ps[Ps.plan == p]) for p in PLANS}
    d01 = D[(D.plan == "both") & (D.measure == "rf_0.1%")].iloc[0]
    dbm = D[(D.plan == "both") & (D.measure == "rf_bm")].iloc[0]
    fires_rf = bool(d01.lo > 0) or bool(dbm.lo > 0)
    fires_heirs = hd[0] < -2
    t6 = {"band_b_m": b_m,
          "rule_fail_diff_per100_0.1%": [float(d01.diff_per100), float(d01.lo), float(d01.hi)],
          "rule_fail_diff_per100_b_m": [float(dbm.diff_per100), float(dbm.lo), float(dbm.hi)],
          "married_rule_fail_0.1%": int(d01.married_count), "single_rule_fail_0.1%": int(d01.single_count),
          "married_rule_fail_b_m": int(dbm.married_count), "single_rule_fail_b_m": int(dbm.single_count),
          "heirs_gap_diff_pp_both_plans": list(hd), "heirs_gap_diff_pp_by_plan": hd_plan,
          "median_heirs_gap_married_pct": float(Pm.heirs_gap_pct.median()),
          "median_heirs_gap_single_pct": float(Ps.heirs_gap_pct.median()),
          "fires_rule_failure_ci_above_0": fires_rf, "fires_heirs_gap_worse_than_2pp": fires_heirs,
          "T6_fires": fires_rf or fires_heirs,
          "rule": "T6 fires if the record-cluster CI of (married - single) rule failures per 100 paths lies above 0, "
                  "or the married heirs gap to Owl is more than 2 points worse than the single one"}
    save_json(t6, "E_t6")

    # failures that are the same path: married and single paired on (record, plan, scenario, path)
    J = Pm.merge(Ps, on=["record", "plan", "scenario", "path"], suffixes=("_m", "_s"))
    pair = []
    for c in ("rf_0.1%", "rf_bm", "fail", "owl_fail"):
        pair.append({"measure": c, "both": int(((J[f"{c}_m"] == 1) & (J[f"{c}_s"] == 1)).sum()),
                     "married_only": int(((J[f"{c}_m"] == 1) & (J[f"{c}_s"] == 0)).sum()),
                     "single_only": int(((J[f"{c}_m"] == 0) & (J[f"{c}_s"] == 1)).sum())})
    pair = pd.DataFrame(pair)
    save(pair, "E_t6_same_path")

    # context, unpaired: IV-1 married against IV-4 single (broad run, single side grid V0)
    Wx = pd.read_parquet(os.path.join(DATA, "c_side_paths.parquet"))
    Wx = Wx[Wx.group == "IV-4"]
    Px = per_path(Wx)
    Px["record"] = Px.case
    Px["side"] = "IV-4 single (broad)"
    Q = pd.concat([Pm.assign(side="IV-1 married (M1)"), Ps.assign(side="IV-1 single version"), Px])
    C = summarise(Q, ["side", "plan"])
    Cb = summarise(Q, ["side"]).assign(plan="both")
    C = pd.concat([C, Cb], ignore_index=True)
    sc = {x["id"]: x["funded_ratio"] for x in draws["single_calibration"]}
    C["funded_ratio_range"] = C.side.map({
        "IV-1 married (M1)": f"{min(fr[r] for r in RECORDS):.2f}-{max(fr[r] for r in RECORDS):.2f}",
        "IV-1 single version": f"{min(fr[r] for r in RECORDS):.2f}-{max(fr[r] for r in RECORDS):.2f}",
        "IV-4 single (broad)": f"{min(v for k, v in sc.items() if k.startswith('IV-4')):.2f}-"
                               f"{max(v for k, v in sc.items() if k.startswith('IV-4')):.2f}"})
    save(C, "E_iv1_vs_iv4")

    show = ["side", "plan", "paths", "fail_pct", "owl_fail_pct", "rf_0.1%", "rf_0.1%_per100", "rf_bm", "rf_bm_per100",
            "rfof", "median_heirs_gap_pct"]
    out = ["## E. Married against single, paired (T6)", "",
           f"b_m = {100 * b_m:.4f}% (tables/B_bm.json). Pooled, 8 records x 10 scenarios x 2 plans x 100 paths "
           "(tables/E_t6_by_record.csv):", "",
           md(R[R.record == "all"][show]), "",
           "Married minus single, per 100 paths, record-cluster bootstrap 95% CI (tables/E_t6_diff_ci.csv):", "",
           md(D[D.measure.isin(["rf_0.1%", "rf_bm", "fail", "owl_fail"])]), "",
           f"Heirs gap to Owl (median over paths both fund), married minus single: "
           f"{fmt_ci(*hd)} points; by plan {json.dumps({k: [round(x, 3) for x in v] for k, v in hd_plan.items()})}", "",
           f"T6 (tables/E_t6.json): {json.dumps(t6, default=str)}", "",
           "Per record (tables/E_t6_married_minus_single.csv):", "",
           md(A[["record", "funded_ratio", "rf_0.1%|married", "rf_0.1%|single version", "rf_bm|married",
                 "rf_bm|single version", "fail_per100_diff", "owl_fail_per100_diff", "heirs_gap_diff_pp",
                 "median_heirs_married_vs_single_pct", "n_gap_years", "pre65_years",
                 "ss_married_minus_record_lifetime_pct"]]), "",
           "Same path (tables/E_t6_same_path.csv):", "", md(pair), "",
           "Context, unpaired: IV-1 against IV-4 (tables/E_iv1_vs_iv4.csv):", "",
           md(C[show + ["funded_ratio_range"]]), ""]
    write_md("E", "\n".join(out))


if __name__ == "__main__":
    main()
