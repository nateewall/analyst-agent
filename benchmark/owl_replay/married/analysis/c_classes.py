"""C. Classes market / tie / rule against Owl F03 at 0.1%, 0.2%, 0.31%, 0.64% and the married band b_m, for every
variant of the married IV-1 grid (M1), with the single versions and the single side grid beside it; where the
rule failures happen (first failing year, years before the plan's end, ages), how short they are, the accounts at
failure, which variants fund them; and the "rule funds, Owl fails" paths of every variant, with how many carry a
Roth retainer breach (roth_retainer_breach years >= 1).
Writes tables/C_*.csv, data/c_m1_paths.parquet (wide per-path frame for later sections) and C.md.
"""

import numpy as np
import pandas as pd

from common import ACCT, DATA, PLANS, RECORDS, SCEN, SCEN_SHORT, bands_with_bm, bm, bname, classify, md, \
    paths_wide, rule_fail, rule_funds_owl_fails, save, save_json, scen_sort, write_md

M1_VARS = ("V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "VM1", "VM4", "VM5")
SV_VARS = ("V0", "V6", "V7", "VM1", "VM4", "VM5")
SIDE_VARS = ("V0", "VM1", "VM4", "VM5")
COLS = ["success", "spending", "heirs", "first_fail_year", "first_fail_age", "first_fail_age_p2", "min_spend_ratio",
        "lifetime_tax", "lifetime_conversions", *[f"fail_start_{a}" for a in ACCT],
        *[f"fail_left_{a}" for a in ACCT], *[f"end_{a}" for a in ACCT],
        "pp_roth_retainer_breach_years", "pp_roth_retainer_breach_usd", "pp_roth_while_pretax_left_years",
        "pp_roth_while_pretax_left_usd", "pp_income_cap_cut_headroom_years", "pp_irmaa_tier_above_plan_years",
        "pp_irmaa_tier_above_plan_usd", "pp_rmd_over_cap_years", "pp_topup_pretax_over_cap_years",
        "pp_income_cap_binding_years", "pp_topup_roth_years"]


def side_cases():
    from extract import SINGLE_OK
    return SINGLE_OK


def class_counts(W, variants, bands, by=()):
    rows = []
    for v in variants:
        ok = W[f"{v}_success"].notna()
        X = W[ok]
        for b in bands:
            cls = classify(X, f"{v}_spending", f"{v}_success", b)
            rf = rule_funds_owl_fails(X, f"{v}_success", b)
            br = (X.get(f"{v}_pp_roth_retainer_breach_years", pd.Series(0, index=X.index)).fillna(0) > 0).to_numpy()
            d = pd.DataFrame({"cls": cls, "rfof": rf, "rfof_breach": rf & br})
            for k in by:
                d[k] = X[k].to_numpy()
            keys = list(by)
            if keys:
                grp = d.groupby(keys)
            else:
                grp = [((), d)]
            for key, g in grp:
                key = key if isinstance(key, tuple) else (key,)
                r = dict(zip(keys, key, strict=True))
                r.update(variant=v, band=bname(b), band_value=b, paths=len(g), fails=int((g.cls != "").sum()),
                         market=int((g.cls == "market").sum()), tie=int((g.cls == "tie").sum()),
                         rule=int((g.cls == "rule").sum()), rule_funds_owl_fails=int(g.rfof.sum()),
                         rfof_with_retainer_breach=int(g.rfof_breach.sum()))
                rows.append(r)
    out = pd.DataFrame(rows)
    out["rule_pct_paths"] = 100 * out.rule / out.paths
    out["rule_per_100"] = out.rule_pct_paths
    out["rule_pct_fails"] = 100 * out.rule / out.fails.where(out.fails > 0)
    return out


def main():
    b_m = bm()
    bands = bands_with_bm()
    # ---------------------------------------------------------------- married M1
    W = paths_wide(RECORDS, M1_VARS, COLS)
    assert W.owl_spending.notna().all()
    W["owl_margin"] = W.owl_spending / W.target - 1
    for v in M1_VARS:
        W[f"{v}_rule_margin"] = 1 - W[f"{v}_spending"] / W.target
        W[f"{v}_years_before_end"] = np.where(W[f"{v}_success"] == 0, W.horizon - 1 - W[f"{v}_first_fail_year"], -1)
        W[f"{v}_cls"] = classify(W, f"{v}_spending", f"{v}_success", 0.001)
        W[f"{v}_cls_bm"] = classify(W, f"{v}_spending", f"{v}_success", b_m)
    W.to_parquet(f"{DATA}/c_m1_paths.parquet")
    CB = class_counts(W, M1_VARS, bands, by=("plan",))
    CBb = class_counts(W, M1_VARS, bands)
    CBb["plan"] = "both"
    CB = pd.concat([CB, CBb], ignore_index=True)
    CB["set"] = "m1"

    # ---------------------------------------------------------------- single versions and side grid
    SV = paths_wide([f"{r}@single" for r in RECORDS], SV_VARS, COLS)
    assert SV.owl_spending.notna().all()
    SV.to_parquet(f"{DATA}/c_sv_paths.parquet")
    C2 = class_counts(SV, SV_VARS, bands, by=("plan",))
    C2b = class_counts(SV, SV_VARS, bands)
    C2b["plan"] = "both"
    C2 = pd.concat([C2, C2b], ignore_index=True)
    C2["set"] = "single_version"
    SD = paths_wide(side_cases(), SIDE_VARS, COLS)
    assert SD.owl_spending.notna().all()
    SD.to_parquet(f"{DATA}/c_side_paths.parquet")
    C3 = class_counts(SD, SIDE_VARS, bands, by=("plan",))
    C3b = class_counts(SD, SIDE_VARS, bands)
    C3b["plan"] = "both"
    C3 = pd.concat([C3, C3b], ignore_index=True)
    C3["set"] = "side_52"
    ALL = pd.concat([CB, C2, C3], ignore_index=True)
    save(ALL, "C_class_bands")

    # V0 by scenario and by record (M1)
    S = class_counts(W, ["V0"], [0.001, b_m], by=("plan", "scenario"))
    S = scen_sort(S)
    save(S, "C_m1_v0_by_scenario")
    R = class_counts(W, ["V0"], [0.001, b_m], by=("case", "plan"))
    save(R, "C_m1_v0_by_record")
    # single versions V0 by record, for E
    R2 = class_counts(SV, ["V0"], [0.001, b_m], by=("case", "plan"))
    save(R2, "C_sv_v0_by_record")

    # ---------------------------------------------------------------- M1 V0 rule failures at 0.1%, path detail
    rf = W[W.V0_cls == "rule"].copy()
    keep = ["case", "plan", "scenario", "path", "target", "horizon", "age0", "V0_rule_margin", "owl_margin",
            "V0_first_fail_year", "V0_years_before_end", "V0_first_fail_age", "V0_first_fail_age_p2",
            "V0_min_spend_ratio", *[f"V0_fail_start_{a}" for a in ACCT], *[f"V0_fail_left_{a}" for a in ACCT],
            "V0_pp_roth_retainer_breach_years", "V0_pp_topup_pretax_over_cap_years", "V0_pp_irmaa_tier_above_plan_years",
            "V0_lifetime_tax"]
    for v in M1_VARS[1:]:
        rf[f"{v}_funds"] = rf[f"{v}_success"]
        rf[f"{v}_cls_here"] = rf[f"{v}_cls"]
    keep += [f"{v}_funds" for v in M1_VARS[1:]] + [f"{v}_cls_here" for v in M1_VARS[1:]]
    rf = rf[keep]
    save(rf, "C_m1_v0_rule_failures")
    summ = []
    for name, d in (("all", rf), *[(f"plan {p}", rf[rf.plan == p]) for p in PLANS]):
        r = {"set": name, "paths": len(d)}
        if len(d):
            r.update(rule_short_median_pct=100 * d.V0_rule_margin.median(), rule_short_p90_pct=100 * d.V0_rule_margin.quantile(0.9),
                     rule_short_max_pct=100 * d.V0_rule_margin.max(), owl_over_median_pct=100 * d.owl_margin.median(),
                     owl_over_max_pct=100 * d.owl_margin.max(),
                     worst_year_spend_median_pct=100 * d.V0_min_spend_ratio.median(),
                     worst_year_spend_min_pct=100 * d.V0_min_spend_ratio.min(),
                     last_year_share_pct=100 * (d.V0_years_before_end == 0).mean(),
                     within_3_years_pct=100 * (d.V0_years_before_end <= 2).mean(),
                     years_before_end_max=int(d.V0_years_before_end.max()),
                     first_fail_age_p1_median=float(d.V0_first_fail_age.median()),
                     first_fail_age_p2_median=float(d.V0_first_fail_age_p2.median()),
                     taxable_and_pretax_empty_pct=100 * ((d.V0_fail_start_taxable <= 1) & (d.V0_fail_start_pretax <= 1)).mean(),
                     roth_at_failure_start_median=float(d.V0_fail_start_roth.median()),
                     money_left_after_fail_max=float(d[[f"V0_fail_left_{a}" for a in ACCT[:3]]].max().max()),
                     with_retainer_breach=int((d.V0_pp_roth_retainer_breach_years > 0).sum()))
            for v in M1_VARS[1:]:
                f = d[f"{v}_funds"]
                r[f"{v}_funds_pct"] = 100 * (f == 1).sum() / f.notna().sum() if f.notna().any() else np.nan
        summ.append(r)
    summ = pd.DataFrame(summ)
    save(summ, "C_m1_v0_rule_failure_summary")

    # timing by class (V0, M1), at 0.1%
    tm = []
    for cl in ("market", "tie", "rule"):
        d = W[W.V0_cls == cl]
        tm.append({"class": cl, "paths": len(d), "years_before_end_median": d.V0_years_before_end.median(),
                   "last_year_pct": 100 * (d.V0_years_before_end == 0).mean() if len(d) else np.nan,
                   "within_3_years_pct": 100 * (d.V0_years_before_end <= 2).mean() if len(d) else np.nan,
                   "first_fail_age_median": d.V0_first_fail_age.median(),
                   "worst_year_spend_median_pct": 100 * d.V0_min_spend_ratio.median()})
    tm = pd.DataFrame(tm)
    save(tm, "C_m1_v0_timing_by_class")
    # the same on the single side grid (V0, 10 scenarios), for comparison
    SD["V0_cls"] = classify(SD, "V0_spending", "V0_success", 0.001)
    SD["V0_years_before_end"] = np.where(SD.V0_success == 0, SD.horizon - 1 - SD.V0_first_fail_year, -1)
    ts = []
    for cl in ("market", "tie", "rule"):
        d = SD[SD.V0_cls == cl]
        ts.append({"class": cl, "paths": len(d), "years_before_end_median": d.V0_years_before_end.median(),
                   "last_year_pct": 100 * (d.V0_years_before_end == 0).mean(),
                   "within_3_years_pct": 100 * (d.V0_years_before_end <= 2).mean()})
    save(pd.DataFrame(ts), "C_side_v0_timing_by_class")

    # rule funds, Owl fails, every variant (M1, single versions), at 0.1% and b_m, with Roth retainer breaches
    rows = []
    for setname, X, vs in (("m1", W, M1_VARS), ("single_version", SV, SV_VARS), ("side_52", SD, SIDE_VARS)):
        X = X.copy()
        X["owl_margin"] = X.owl_spending / X.target - 1
        for v in vs:
            ok = X[f"{v}_success"].notna()
            for b in (0.001, b_m):
                m = ok & (X[f"{v}_success"] == 1) & (X.owl_margin < -b)
                d = X[m]
                rows.append({"set": setname, "variant": v, "band": bname(b), "paths": int(m.sum()),
                             "owl_miss_max_pct": -100 * d.owl_margin.min() if len(d) else np.nan,
                             "owl_miss_median_pct": -100 * d.owl_margin.median() if len(d) else np.nan,
                             "with_retainer_breach": int((d[f"{v}_pp_roth_retainer_breach_years"] > 0).sum()),
                             "with_roth_while_pretax_left": int((d[f"{v}_pp_roth_while_pretax_left_years"] > 0).sum()),
                             "cases": ", ".join(sorted(d.case.unique()))})
    RF = pd.DataFrame(rows)
    save(RF, "C_rule_funds_owl_fails")
    # all retainer-breach paths on M1 (V0, V6, V7, VM5): how they end against Owl
    rb = []
    for v in ("V0", "V6", "V7", "VM5"):
        d = W[W[f"{v}_pp_roth_retainer_breach_years"] > 0]
        rb.append({"variant": v, "paths_with_breach": len(d),
                   "rule_funds": int((d[f"{v}_success"] == 1).sum()),
                   "owl_funds": int((d.owl_success == 1).sum()),
                   "rule_funds_owl_fails_0.1%": int(((d[f"{v}_success"] == 1) & (d.owl_margin < -0.001)).sum()),
                   "breach_years_median": float(d[f"{v}_pp_roth_retainer_breach_years"].median()) if len(d) else np.nan,
                   "breach_usd_median": float(d[f"{v}_pp_roth_retainer_breach_usd"].median()) if len(d) else np.nan,
                   "breach_usd_max": float(d[f"{v}_pp_roth_retainer_breach_usd"].max()) if len(d) else np.nan,
                   "plans": ", ".join(sorted(d.plan.unique()))})
    save(pd.DataFrame(rb), "C_m1_retainer_breach_paths")

    # power: rule failures available to the adoption test
    pw = CB[(CB.plan == "both") & (CB.variant == "V0")][["band", "paths", "fails", "rule"]]
    save_json({"m1_v0_rule_failures_by_band": pw.to_dict("records"), "b_m": b_m}, "C_power")

    out = ["## C. Classes against Owl F03", ""]
    show = ALL[(ALL.plan == "both")][["set", "variant", "band", "paths", "fails", "market", "tie", "rule",
                                      "rule_pct_paths", "rule_funds_owl_fails", "rfof_with_retainer_breach"]]
    out += ["Classes by set, variant and band, both plans, 10 scenarios (tables/C_class_bands.csv):", "",
            md(show, floatfmt={"rule_pct_paths": "{:.3f}"}), ""]
    out += ["M1 V0 by scenario (tables/C_m1_v0_by_scenario.csv):", "",
            md(S[["plan", "scenario", "band", "paths", "fails", "market", "tie", "rule", "rule_funds_owl_fails"]]), ""]
    out += ["M1 V0 by record (tables/C_m1_v0_by_record.csv):", "",
            md(R[["case", "plan", "band", "paths", "fails", "market", "tie", "rule", "rule_funds_owl_fails"]]), ""]
    out += ["M1 V0 rule failures at 0.1% (tables/C_m1_v0_rule_failure_summary.csv):", "", md(summ), ""]
    out += ["Timing by class, M1 V0 (tables/C_m1_v0_timing_by_class.csv):", "", md(tm), ""]
    out += ["Rule funds, Owl fails (tables/C_rule_funds_owl_fails.csv):", "", md(RF), ""]
    out += ["Retainer breach paths, M1 (tables/C_m1_retainer_breach_paths.csv):", "", md(pd.DataFrame(rb)), ""]
    write_md("C", "\n".join(out))


if __name__ == "__main__":
    main()
