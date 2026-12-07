"""B. Why the rule fails: every V0-failing path on mc100, against Owl F03 on the same path.

Classes (need = the case's target; margins as a share of the need):
- market: Owl with hindsight also fails, by more than 0.1% (Owl spending < need x (1 - 0.001));
- tie: Owl's spending is within 0.1% of the need on either side, or Owl funds the path and the rule's
  sustainable spending is within 0.1% below the need (the replay's own tie flag);
- rule: Owl funds the path by more than 0.1% and the rule falls short by more than 0.1%.
For rule failures: which ablation funds the same path (V1 no income cap, V2 Roth before HSA, V3 no HSA cap,
V4 no conversions on the optimized plan, V5 fixed real dollars), first-failure ages, the accounts that are empty
at the start of the first failing year, stranded HSA, and the rule's conversions against Owl's on that path.
The reverse case (the rule funds, Owl fails) is listed too.
Writes tables/B_*.csv and B.md.
"""

import numpy as np
import pandas as pd

from common import ACCT, GROUPS, PLANS, SCEN, SCEN_SHORT, TIE, group_of, load, md, save, write_md


def classify():
    p = load("paths_mc100")
    t = load("truth_paths")
    t = t[t.cfg == "F03"].drop(columns=["cfg"])
    tgt = load("cells", columns=["case", "target"]).dropna().drop_duplicates("case")
    v0 = p[p.variant == "V0"].merge(t, on=["case", "plan", "scenario", "path"], how="left", validate="1:1")
    v0 = v0.merge(tgt, on="case")
    v0["group"] = v0.case.map(group_of())
    v0["owl_margin"] = v0.owl_spending / v0.target - 1  # Owl's spending above the need
    v0["rule_margin"] = 1 - v0.spending / v0.target  # the rule's shortfall below the need (failing paths)
    owl_tie = v0.owl_margin.abs() <= TIE
    fail = v0.success == 0
    cls = np.where(~fail, "", np.where(owl_tie, "tie",
                   np.where(v0.owl_success == 0, "market",
                            np.where(v0.tie == 1, "tie", "rule"))))
    v0["cls"] = cls
    # reverse: the rule funds, Owl fails
    v0["rev"] = np.where((~fail) & (v0.owl_success == 0), np.where(owl_tie, "rev_tie", "rev"), "")
    # ablations on the same path
    for var in ("V1", "V2", "V3", "V4", "V5"):
        a = p[p.variant == var][["case", "plan", "scenario", "path", "success", "spending"]]
        a = a.rename(columns={"success": f"{var}_success", "spending": f"{var}_spending"})
        v0 = v0.merge(a, on=["case", "plan", "scenario", "path"], how="left")
    return v0


def acct_pattern(r):
    empty = [a for a in ACCT[:3] if r[f"fail_start_{a}"] <= 1.0]
    return "+".join(empty) if empty else "none"


def main():
    v0 = classify()
    v0.to_parquet("data/b_paths_v0.parquet")
    d = v0[v0.scenario.isin(SCEN)]
    f = d[d.success == 0]
    # 1. class counts by scenario and plan, and by group
    cnt = f.groupby(["plan", "scenario", "cls"]).size().unstack(fill_value=0).reset_index()
    cnt["v0_fail"] = cnt[["market", "rule", "tie"]].sum(axis=1)
    rev = d[d.rev != ""].groupby(["plan", "scenario", "rev"]).size().unstack(fill_value=0).reset_index()
    cnt = cnt.merge(rev, on=["plan", "scenario"], how="left").fillna(0)
    paths = d.groupby(["plan", "scenario"]).size().rename("paths").reset_index()
    cnt = cnt.merge(paths, on=["plan", "scenario"])
    save(cnt, "B_class_by_scenario")
    cg = f.groupby(["group", "plan", "cls"]).size().unstack(fill_value=0).reset_index()
    pg = d.groupby(["group", "plan"]).size().rename("paths").reset_index()
    cg = cg.merge(pg, on=["group", "plan"])
    rg = d[d.rev != ""].groupby(["group", "plan"]).size().rename("rule_funds_owl_fails").reset_index()
    cg = cg.merge(rg, on=["group", "plan"], how="left").fillna(0)
    cg["v0_fail"] = cg[["market", "rule", "tie"]].sum(axis=1)
    cg["rule_pct_of_paths"] = 100 * cg.rule / cg.paths
    cg["rule_pct_of_failures"] = 100 * cg.rule / cg.v0_fail
    save(cg, "B_class_by_group")
    cc = f.groupby(["group", "case", "plan"]).cls.value_counts().unstack(fill_value=0).reset_index()
    save(cc, "B_class_by_case")

    # 2. rule failures: margins, ablations, ages, empty accounts, stranded HSA, conversions against Owl
    R = f[f.cls == "rule"].copy()
    R["pattern"] = R.apply(acct_pattern, axis=1)
    for var in ("V1", "V2", "V3", "V4", "V5"):
        R[f"fix_{var}"] = R[f"{var}_success"] == 1
    R["fix_none_of_V1_V4"] = ~(R.fix_V1 | R.fix_V2 | R.fix_V3 | (R.fix_V4.fillna(False)))
    R["fix_only_V1"] = R.fix_V1 & ~R.fix_V2 & ~R.fix_V3 & ~R.fix_V4.fillna(False)
    dec = load("owl_dec")
    R = R.merge(dec, on=["case", "plan", "scenario", "path"], how="left")
    R["conv_minus_owl_real"] = R.lifetime_conversions - R.owl_beq_conv_real
    save(R[["group", "case", "plan", "scenario", "path", "target", "rule_margin", "owl_margin", "first_fail_year",
            "first_fail_age", "pattern", "stranded_hsa", *[f"fail_start_{a}" for a in ACCT],
            *[f"fix_{v}" for v in ("V1", "V2", "V3", "V4", "V5")], "fix_none_of_V1_V4", "lifetime_conversions",
            "owl_beq_conv_real", "owl_beq_nan", "conv_minus_owl_real", "lifetime_tax",
            "pp_income_cap_binding_years", "pp_rmd_over_cap_years", "pp_cap_cut_then_topup_pretax_years",
            "pp_hsa_cap_topup_years", "pp_xmax_years"]], "B_rule_failures")

    def summ(x, label):
        o = {"set": label, "paths": len(x),
             "rule_margin_median_pct": 100 * x.rule_margin.median(),
             "rule_margin_p90_pct": 100 * x.rule_margin.quantile(0.9),
             "rule_margin_max_pct": 100 * x.rule_margin.max(),
             "owl_margin_median_pct": 100 * x.owl_margin.median(),
             "owl_margin_p90_pct": 100 * x.owl_margin.quantile(0.9),
             "owl_margin_max_pct": 100 * x.owl_margin.max()}
        for var in ("V1", "V2", "V3", "V4", "V5"):
            k = x[f"fix_{var}"]
            if var == "V4":
                k = k[x.plan == "optimized"]
            o[f"fixed_by_{var}_pct"] = 100 * k.mean() if len(k) else np.nan
        o["fixed_by_none_V1_V4_pct"] = 100 * x.fix_none_of_V1_V4.mean()
        o["fixed_only_by_V1_pct"] = 100 * x.fix_only_V1.mean()
        return o

    rows = [summ(R, "all rule failures")]
    for p in PLANS:
        rows.append(summ(R[R.plan == p], f"plan {p}"))
    for gr in GROUPS:
        x = R[R.group == gr]
        if len(x):
            rows.append(summ(x, gr))
    for sc in SCEN:
        x = R[R.scenario == sc]
        if len(x):
            rows.append(summ(x, SCEN_SHORT[sc]))
    S = pd.DataFrame(rows)
    save(S, "B_rule_failure_summary")

    # first-failure ages and empty accounts, by class
    ages = f.groupby("cls").first_fail_age.describe(percentiles=[0.1, 0.5, 0.9]).reset_index()
    save(ages, "B_first_fail_age_by_class")
    ffy = f.groupby("cls").first_fail_year.describe(percentiles=[0.1, 0.5, 0.9]).reset_index()
    save(ffy, "B_first_fail_year_by_class")
    f2 = f.copy()
    f2["pattern"] = f2.apply(acct_pattern, axis=1)
    pat = f2.groupby(["cls", "pattern"]).size().rename("paths").reset_index()
    pat["share"] = pat.paths / pat.groupby("cls").paths.transform("sum")
    save(pat, "B_empty_accounts_at_failure")
    left = f2.groupby("cls").agg(
        paths=("path", "size"),
        hsa_held_at_fail_start_pct=("fail_start_hsa", lambda x: 100 * (x > 1).mean()),
        stranded_hsa_pct=("stranded_hsa", lambda x: 100 * (x > 1).mean()),
        stranded_hsa_median_if_any=("stranded_hsa", lambda x: x[x > 1].median()),
        stranded_hsa_max=("stranded_hsa", "max"),
        roth_left_start_median=("fail_start_roth", "median"),
        pretax_left_start_median=("fail_start_pretax", "median"),
        taxable_left_start_median=("fail_start_taxable", "median"),
        left_after_taxable_max=("fail_left_taxable", "max"),
        left_after_pretax_max=("fail_left_pretax", "max"),
        left_after_roth_max=("fail_left_roth", "max")).reset_index()
    save(left, "B_failure_balances_by_class")
    # rule failure by group: stranded HSA share against the shortfall
    R["stranded_covers_gap"] = R.stranded_hsa >= R.rule_margin * R.target
    # by group and plan (the base plan converts nothing by construction, so conversions are read per plan);
    # Owl's conversions are its maxBequest decisions at the need, over the paths where that solve succeeded
    # (a failed solve leaves NaN decisions: counted as missing, not as $0)
    R["owl_valid"] = R.owl_beq_conv_real.notna()
    sg = R.groupby(["group", "plan"]).agg(
        paths=("path", "size"), stranded_pct=("stranded_hsa", lambda x: 100 * (x > 1).mean()),
        stranded_median=("stranded_hsa", lambda x: x[x > 1].median()),
        stranded_ge_gap_pct=("stranded_covers_gap", lambda x: 100 * x.mean()),
        age_median=("first_fail_age", "median"),
        v0_converts_pct=("lifetime_conversions", lambda x: 100 * (x > 1).mean()),
        v0_conv_median=("lifetime_conversions", "median"),
        owl_valid_paths=("owl_valid", "sum"),
        owl_missing_paths=("owl_valid", lambda x: int((~x).sum())),
        owl_conv_median=("owl_beq_conv_real", "median"),
        conv_minus_owl_median=("conv_minus_owl_real", "median")).reset_index()
    v = R[R.owl_valid].groupby(["group", "plan"]).lifetime_conversions.median().rename("v0_conv_median_owl_valid")
    sg = sg.merge(v.reset_index(), on=["group", "plan"], how="left")
    save(sg, "B_rule_failure_by_group_detail")

    # tie band sensitivity: rule failures, market failures and ties when the band is wider than 0.1%
    # (applied on both sides, as the 0.1% band is: Owl's margin and the rule's shortfall)
    tb = []
    for band in (0.001, 0.002, 0.0031, 0.0064):
        mk = f.owl_margin < -band
        rl = (f.owl_margin > band) & (f.rule_margin > band)
        tb.append({"band_pct": 100 * band, "rule_fails": len(f), "market": int(mk.sum()), "rule": int(rl.sum()),
                   "tie": int(len(f) - mk.sum() - rl.sum()), "rule_pct_of_paths": 100 * rl.sum() / len(d),
                   "rule_pct_of_failures": 100 * rl.sum() / len(f)})
    tb = pd.DataFrame(tb)
    save(tb, "B_tie_band_sensitivity")
    # Owl's margin on rule failures: how many sit within a given distance above the need
    om = R.owl_margin
    save(pd.DataFrame([{"owl_over_at_most_pct": 100 * q, "rule_failures": int((om <= q).sum()),
                        "share_pct": 100 * (om <= q).mean()} for q in (0.002, 0.0031, 0.0064)]),
         "B_rule_failure_owl_margin_bins")

    # guardrail presence on rule failures vs market failures vs funded paths (lifetime per-path counters)
    evs = ["income_cap_binding", "income_cap_conv_cut", "cap_cut_then_topup_pretax", "rmd_floor", "rmd_over_cap",
           "xmax", "topup_pretax", "topup_hsa", "topup_roth", "hsa_cap_shares", "hsa_cap_topup",
           "plan_edge_pretax", "plan_edge_hsa", "share_on_empty_pretax"]
    d2 = d.copy()
    d2["set"] = np.where(d2.success == 1, "funded", d2.cls)
    co = d2.groupby("set")[[f"pp_{e}_years" for e in evs]].agg(lambda x: 100 * (x > 0).mean()).T
    co.index = [i[3:-6] for i in co.index]
    save(co, "B_events_by_class", index=True)
    # the same for the groups that hold an HSA (the vcases hold none, and they weigh on the market class)
    d3 = d2[d2.group != "vcases"]
    co2 = d3.groupby("set")[[f"pp_{e}_years" for e in evs]].agg(lambda x: 100 * (x > 0).mean()).T
    co2.index = [i[3:-6] for i in co2.index]
    co2.loc["paths"] = d3.groupby("set").size()
    save(co2, "B_events_by_class_hsa_groups", index=True)

    # the reverse: rule funds, Owl fails
    rv = d[d.rev == "rev"][["group", "case", "plan", "scenario", "path", "target", "owl_margin"]]
    save(rv, "B_rule_funds_owl_fails")

    # ---------- markdown
    tot = f.cls.value_counts()
    out = ["## B. Why the rule fails (mc100, 52 cases x 2 plans x 10 distinct scenarios)", ""]
    out.append(f"Rule-failing paths: {len(f)} of {len(d)} path-plan-scenarios. Market: {tot.get('market', 0)}, "
               f"rule: {tot.get('rule', 0)}, tie: {tot.get('tie', 0)}. Rule funds a path Owl fails: "
               f"{(d.rev == 'rev').sum()} (plus {(d.rev == 'rev_tie').sum()} within 0.1%). "
               "Source: tables/B_class_by_scenario.csv.")
    out.append("")
    cs = cnt.copy()
    cs["scenario"] = pd.Categorical(cs.scenario, SCEN, ordered=True)
    cs = cs.sort_values(["plan", "scenario"])
    cs["scenario"] = cs.scenario.map(SCEN_SHORT)
    cols = ["plan", "scenario", "paths", "v0_fail", "market", "tie", "rule"] + [c for c in ("rev", "rev_tie") if c in cs]
    out += [md(cs[cols].astype({c: int for c in cols[2:]})), ""]
    cgd = cg.copy()
    cgd["group"] = pd.Categorical(cgd.group, GROUPS, ordered=True)
    cgd = cgd.sort_values(["plan", "group"])
    out += ["By spec group (all 10 scenarios pooled). Source: tables/B_class_by_group.csv.", "",
            md(cgd[["plan", "group", "paths", "v0_fail", "market", "tie", "rule", "rule_funds_owl_fails",
                    "rule_pct_of_paths", "rule_pct_of_failures"]],
               floatfmt={"rule_pct_of_paths": "{:.2f}", "rule_pct_of_failures": "{:.1f}"}), ""]
    Sd = S.copy()
    out += ["Rule failures: margins (% of the need) and the share each ablation funds. "
            "Source: tables/B_rule_failure_summary.csv.", "",
            md(Sd[["set", "paths", "rule_margin_median_pct", "rule_margin_p90_pct", "rule_margin_max_pct",
                   "owl_margin_median_pct", "owl_margin_p90_pct", "owl_margin_max_pct"]]), "",
            md(Sd[["set", "paths", "fixed_by_V1_pct", "fixed_by_V2_pct", "fixed_by_V3_pct", "fixed_by_V4_pct",
                   "fixed_by_V5_pct", "fixed_by_none_V1_V4_pct", "fixed_only_by_V1_pct"]],
               floatfmt={c: "{:.1f}" for c in Sd.columns if c.endswith("pct")}), ""]
    out += ["First failure age by class. Source: tables/B_first_fail_age_by_class.csv.", "",
            md(ages[["cls", "count", "10%", "50%", "90%", "min", "max"]]), ""]
    out += ["Accounts empty at the start of the first failing year (taxable, pre-tax, Roth; HSA shown below). "
            "Source: tables/B_empty_accounts_at_failure.csv.", "",
            md(pat.sort_values(["cls", "paths"], ascending=[True, False]), floatfmt={"share": "{:.3f}"}), ""]
    out += ["Balances at failure (real dollars). Source: tables/B_failure_balances_by_class.csv.", "",
            md(left, floatfmt={c: "{:.1f}" for c in left.columns if c not in ("cls",)}), ""]
    out += ["Rule failures by group: stranded HSA and conversions against Owl's on the same path "
            "(Owl's maxBequest decisions at the need; real dollars). Source: tables/B_rule_failure_by_group_detail.csv.",
            "", md(sg, floatfmt={c: "{:.1f}" for c in sg.columns if c != "group"}), ""]
    out += ["Share of paths (%) where each guardrail fired at least once over the plan, by class. "
            "Source: tables/B_events_by_class.csv.", "", md(co.round(1), index=True), ""]
    print(write_md("B", "\n".join(out)))


if __name__ == "__main__":
    main()
