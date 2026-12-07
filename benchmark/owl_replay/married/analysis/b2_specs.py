"""(full married grid) B and C by spec: failure rates against Owl F03 for every variant by spec and plan, V0 by spec
and scenario, the 1,000-path set by spec (V0, V6, V7), the rule failures at 0.1%, b_m and 0.64% by spec, how short
they are and when they start, and how concentrated they are on a few records (per-record counts, the share of the
top records, the effective number of records 1 / sum(share^2)), for the married records (mapping M1), the single
versions and the single side grid (52 broad single cases) side by side.

Full scope only (MARRIED_ANALYSIS_SCOPE=full). Reads data_full/c_m1_paths.parquet, c_sv_paths.parquet,
c_side_paths.parquet (written by c_classes.py), paths_1000.parquet and tables_full/B_bm.json.
Writes tables_full/B2_*.csv, B2_concentration.json and B2.md.
"""

import os

import numpy as np
import pandas as pd

from common import DATA, FULL, SCEN_SHORT, SPEC_ORDER, bm, load, md, rule_fail, rule_funds_owl_fails, save, \
    save_json, scen_sort, spec_of, write_md

assert FULL, "b2_specs.py is a full-scope section (set MARRIED_ANALYSIS_SCOPE=full)"
M1_VARS = ("V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "VM1", "VM4", "VM5")
SV_VARS = ("V0", "V6", "V7", "VM1", "VM4", "VM5")


def spec_sort(df, col="spec"):
    d = df.copy()
    order = {s: i for i, s in enumerate(SPEC_ORDER + ("all",))}
    d["_o"] = d[col].map(lambda s: order.get(s, 50))
    keys = ["_o"] + [c for c in ("variant", "plan", "set") if c in d.columns]
    return d.sort_values(keys).drop(columns="_o")


def rates_by(W, variants, keys, b_m):
    """Per group: paths, failures and Owl failures (%), gap, rule failures at 0.1%, b_m and 0.64% (count and per
    100 paths), and the 'rule funds, Owl fails' paths at 0.1%."""
    rows = []
    for v in variants:
        X = W[W[f"{v}_success"].notna()]
        if not len(X):
            continue
        d = pd.DataFrame({k: X[k].to_numpy() for k in keys})
        d["fail"] = (X[f"{v}_success"] == 0).to_numpy().astype(int)
        d["owl_fail"] = (X.owl_success == 0).to_numpy().astype(int)
        for lab, b in (("0.1%", 0.001), ("b_m", b_m), ("0.64%", 0.0064)):
            d[f"rule_{lab}"] = rule_fail(X, f"{v}_spending", f"{v}_success", b).astype(int)
        d["rfof_0.1%"] = rule_funds_owl_fails(X, f"{v}_success", 0.001).astype(int)
        g = d.groupby(keys).agg(paths=("fail", "size"), fail=("fail", "sum"), owl_fail=("owl_fail", "sum"),
                                **{c: (c, "sum") for c in ("rule_0.1%", "rule_b_m", "rule_0.64%", "rfof_0.1%")},
                                ).reset_index()
        g.insert(0, "variant", v)
        rows.append(g)
    g = pd.concat(rows, ignore_index=True)
    g["fail_pct"] = 100 * g.fail / g.paths
    g["owl_fail_pct"] = 100 * g.owl_fail / g.paths
    g["gap_pp"] = g.fail_pct - g.owl_fail_pct
    for c in ("rule_0.1%", "rule_b_m", "rule_0.64%"):
        g[f"{c}_per100"] = 100 * g[c] / g.paths
    return g


def concentration(counts, label):
    """Per-record concentration of rule failures (counts: Series record -> rule failures)."""
    c = counts.sort_values(ascending=False)
    tot = float(c.sum())
    sh = c / tot if tot else c * 0
    return {"set": label, "records": int(len(c)), "rule_failures": int(tot),
            "records_with_any": int((c > 0).sum()), "records_with_5_or_more": int((c >= 5).sum()),
            "top1_share_pct": float(100 * sh.iloc[:1].sum()) if tot else np.nan,
            "top5_share_pct": float(100 * sh.iloc[:5].sum()) if tot else np.nan,
            "top10_share_pct": float(100 * sh.iloc[:10].sum()) if tot else np.nan,
            "effective_records": float(1 / (sh ** 2).sum()) if tot else np.nan,
            "max_record": str(c.index[0]) if tot else None, "max_count": int(c.iloc[0]) if tot else 0}


def main():
    b_m = bm()
    Wm = pd.read_parquet(os.path.join(DATA, "c_m1_paths.parquet"))
    Wm["spec"] = Wm.case.map(spec_of)
    Ws = pd.read_parquet(os.path.join(DATA, "c_sv_paths.parquet"))
    Ws["spec"] = Ws.case.map(spec_of)
    Wx = pd.read_parquet(os.path.join(DATA, "c_side_paths.parquet"))
    Wx["spec"] = Wx.group

    # 1. every variant by spec and plan (married), V0 and the variants the single versions run, by spec
    R = pd.concat([rates_by(Wm, M1_VARS, ["spec", "plan"], b_m),
                   rates_by(Wm, M1_VARS, ["spec"], b_m).assign(plan="both"),
                   rates_by(Wm.assign(spec="all"), M1_VARS, ["spec"], b_m).assign(plan="both")], ignore_index=True)
    R["records"] = R.spec.map(Wm.groupby("spec").case.nunique()).fillna(Wm.case.nunique()).astype(int)
    R = spec_sort(R)
    save(R, "B2_m1_by_spec")
    S = pd.concat([rates_by(Ws, SV_VARS, ["spec", "plan"], b_m),
                   rates_by(Ws, SV_VARS, ["spec"], b_m).assign(plan="both"),
                   rates_by(Ws.assign(spec="all"), SV_VARS, ["spec"], b_m).assign(plan="both")], ignore_index=True)
    S["records"] = S.spec.map(Ws.groupby("spec").case.nunique()).fillna(Ws.case.nunique()).astype(int)
    S = spec_sort(S)
    save(S, "B2_single_version_by_spec")
    X = pd.concat([rates_by(Wx, ("V0", "VM1", "VM4", "VM5"), ["spec"], b_m).assign(plan="both"),
                   rates_by(Wx.assign(spec="all"), ("V0", "VM1", "VM4", "VM5"), ["spec"], b_m).assign(plan="both")],
                  ignore_index=True)
    X["records"] = X.spec.map(Wx.groupby("spec").case.nunique()).fillna(Wx.case.nunique()).astype(int)
    save(X, "B2_single52_by_group")

    # 2. V0 by spec and scenario (both plans): rule and Owl failure %, gap
    SC = rates_by(Wm, ("V0",), ["spec", "scenario"], b_m)
    SC = scen_sort(SC)
    SCw = SC.pivot_table(index="spec", columns="scenario", values="gap_pp").reset_index()
    SCw = spec_sort(SCw)[["spec"] + [SCEN_SHORT[s] for s in SCEN_SHORT if SCEN_SHORT[s] in SCw.columns]]
    save(SC, "B2_v0_spec_scenario")
    save(SCw, "B2_v0_spec_scenario_gap_wide")

    # 3. the 1,000-path set by spec: V0, V6, V7 on 10 scenarios (no Owl on these paths), against the 100-path rates
    big = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success"])
    big = big[big.case.isin(set(Wm.case)) & big.scenario.isin(set(Wm.scenario))]
    big["spec"] = big.case.map(spec_of)
    full10 = big.groupby("variant").scenario.nunique()
    big = big[big.variant.isin(full10[full10 >= 10].index)]
    K = big.groupby(["spec", "variant"]).agg(paths1000=("success", "size"),
                                             fail1000_pct=("success", lambda s: 100 * (s == 0).mean())).reset_index()
    Ka = big.groupby(["variant"]).agg(paths1000=("success", "size"),
                                      fail1000_pct=("success", lambda s: 100 * (s == 0).mean())).reset_index()
    K = pd.concat([K, Ka.assign(spec="all")], ignore_index=True)
    K = K.merge(R[R.plan == "both"][["spec", "variant", "fail_pct", "owl_fail_pct"]], on=["spec", "variant"],
                how="left")
    K = spec_sort(K)
    save(K, "B2_1000_by_spec")

    # 4. concentration of V0's rule failures on records (both plans, 10 scenarios), married, single versions,
    #    single 52; at 0.1%, b_m and 0.64%
    conc = []
    for lab, W, key in (("married M1", Wm, "case"), ("single versions", Ws, "case"), ("single 52 (broad)", Wx, "case")):
        for bl, b in (("0.1%", 0.001), ("b_m", b_m), ("0.64%", 0.0064)):
            rf = pd.Series(rule_fail(W, "V0_spending", "V0_success", b).astype(int), index=W.index)
            cnt = rf.groupby(W[key]).sum()
            r = concentration(cnt, lab)
            r["band"] = bl
            r["paths_per_record"] = int(len(W) / W[key].nunique())
            conc.append(r)
    CC = pd.DataFrame(conc)
    save(CC, "B2_concentration")
    per_rec = []
    for lab, W in (("married M1", Wm), ("single versions", Ws), ("single 52 (broad)", Wx)):
        d = pd.DataFrame({"set": lab, "case": W.case, "spec": W.spec, "plan": W.plan,
                          "rule_0.1%": rule_fail(W, "V0_spending", "V0_success", 0.001).astype(int),
                          "rule_b_m": rule_fail(W, "V0_spending", "V0_success", b_m).astype(int),
                          "fail": (W.V0_success == 0).astype(int), "owl_fail": (W.owl_success == 0).astype(int)})
        g = d.groupby(["set", "spec", "case"]).agg(paths=("fail", "size"), fail=("fail", "sum"),
                                                   owl_fail=("owl_fail", "sum"), rule_01=("rule_0.1%", "sum"),
                                                   rule_bm=("rule_b_m", "sum")).reset_index()
        per_rec.append(g.sort_values("rule_01", ascending=False))
    PR = pd.concat(per_rec, ignore_index=True)
    save(PR, "B2_rule_failures_per_record")
    # by spec: records with any rule failure, the spec's top record share
    cs = []
    for (lab, spec), g in PR.groupby(["set", "spec"]):
        for col, bl in (("rule_01", "0.1%"), ("rule_bm", "b_m")):
            r = concentration(g.set_index("case")[col], lab)
            r.update(spec=spec, band=bl)
            cs.append(r)
    CS = spec_sort(pd.DataFrame(cs))
    save(CS, "B2_concentration_by_spec")
    save_json({"rows": conc}, "B2_concentration")

    # 5. how short and when: V0 rule failures (0.1%) by spec, married; single versions and single 52 overall
    tm = []
    for lab, W in (("married M1", Wm), ("single versions", Ws), ("single 52 (broad)", Wx)):
        rf = rule_fail(W, "V0_spending", "V0_success", 0.001)
        Y = W[rf].copy()
        Y["short_pct"] = 100 * (1 - Y.V0_spending / Y.target)
        Y["owl_over_pct"] = 100 * (Y.owl_spending / Y.target - 1)
        Y["ybe"] = Y.horizon - 1 - Y.V0_first_fail_year
        Y["worst_year_pct"] = 100 * Y.V0_min_spend_ratio
        for spec, g in list(Y.groupby("spec")) + [("all", Y)]:
            if lab != "married M1" and spec != "all":
                continue
            tm.append({"set": lab, "spec": spec, "rule_failures": int(len(g)),
                       "short_median_pct": g.short_pct.median(), "short_p90_pct": g.short_pct.quantile(0.9),
                       "short_max_pct": g.short_pct.max(), "owl_over_median_pct": g.owl_over_pct.median(),
                       "years_before_end_median": g.ybe.median(), "years_before_end_max": g.ybe.max(),
                       "last_year_pct": 100 * (g.ybe == 0).mean(), "within_3_years_pct": 100 * (g.ybe <= 2).mean(),
                       "worst_year_spend_median_pct": g.worst_year_pct.median(),
                       "worst_year_spend_min_pct": g.worst_year_pct.min(),
                       "first_fail_age_p1_median": g.V0_first_fail_age.median()})
    TM = spec_sort(pd.DataFrame(tm))
    save(TM, "B2_rule_failure_shape")

    # markdown
    show = ["spec", "variant", "plan", "records", "paths", "fail_pct", "owl_fail_pct", "gap_pp", "rule_0.1%",
            "rule_0.1%_per100", "rule_b_m", "rule_b_m_per100", "rule_0.64%", "rfof_0.1%"]
    out = ["## B and C by spec (full married grid, pooled with the IV-1 pilot)", "",
           f"b_m = {100 * b_m:.4f}% (tables_full/B_bm.json). 100 paths, 10 scenarios.", "",
           "V0 by spec, both plans (tables_full/B2_m1_by_spec.csv):", "",
           md(R[(R.variant == "V0") & (R.plan == "both")][show]), "",
           "V0 by spec and plan:", "", md(R[(R.variant == "V0") & (R.plan != "both")][show]), "",
           "Single versions, V0 by spec (tables_full/B2_single_version_by_spec.csv):", "",
           md(S[(S.variant == "V0") & (S.plan == "both")][show]), "",
           "Single 52 by group (tables_full/B2_single52_by_group.csv):", "",
           md(X[X.variant == "V0"][show]), "",
           "Gap to Owl (points) by spec and scenario, V0 (tables_full/B2_v0_spec_scenario_gap_wide.csv):", "",
           md(SCw), "", "1,000 paths by spec (tables_full/B2_1000_by_spec.csv):", "", md(K), "",
           "Concentration of V0 rule failures on records (tables_full/B2_concentration.csv):", "", md(CC), "",
           "By spec (tables_full/B2_concentration_by_spec.csv):", "",
           md(CS[["set", "spec", "band", "records", "rule_failures", "records_with_any", "top1_share_pct",
                  "effective_records", "max_record", "max_count"]]), "",
           "Shape of V0 rule failures at 0.1% (tables_full/B2_rule_failure_shape.csv):", "", md(TM), ""]
    write_md("B2", "\n".join(out))


if __name__ == "__main__":
    main()
