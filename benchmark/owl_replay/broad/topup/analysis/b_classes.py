"""B. Why each variant fails: every failing path on the 100-path set against Owl F03 on the same path, for V0, V6
and V7, at the bands 0.1%, 0.2%, 0.31% and 0.64% of the need (classes as the broad run, common.classify).
Which of V0's rule failures V7 and V6 fund; which paths they fail that V0 funds; by group and scenario.
V7's remaining rule failures: size, timing, accounts at failure, and what sets them apart, from per-path data.
Writes tables/B_*.csv, B.md and data/b_paths.parquet (the wide per-path frame with classes, for C, D and F).
"""

import numpy as np
import pandas as pd

from tu_common import ACCT, BANDS, DATA, GROUPS, PLANS, SCEN, VARS, classify, group_sort, md, paths_wide, save, \
    scen_sort, write_md

EVS = ("topup_pretax", "topup_roth", "topup_hsa", "topup_pretax_in_room", "topup_pretax_over_cap",
       "roth_while_pretax_left", "topup_raised_income_over_cap", "cap_cut_then_topup_pretax", "income_cap_binding",
       "rmd_over_cap", "hsa_cap_topup", "deposit")
COLS = ["success", "tie", "spending", "heirs", "first_fail_year", "first_fail_age", "min_spend_ratio", "lifetime_tax",
        "lifetime_conversions", *[f"fail_start_{a}" for a in ACCT], *[f"fail_left_{a}" for a in ACCT],
        *[f"end_{a}" for a in ACCT], *[f"pp_{e}_years" for e in EVS], *[f"pp_{e}_usd" for e in EVS]]


def bname(b):
    return f"{100 * b:g}%"


def build():
    W = paths_wide(COLS)
    assert W.owl_spending.notna().all(), "Owl truth missing on some path"
    W["owl_margin"] = W.owl_spending / W.target - 1
    for v in VARS:
        W[f"{v}_rule_margin"] = 1 - W[f"{v}_spending"] / W.target
        W[f"{v}_years_before_end"] = np.where(W[f"{v}_success"] == 0, W.horizon - 1 - W[f"{v}_first_fail_year"], -1)
        for b in BANDS:
            W[f"{v}_cls_{bname(b)}"] = classify(W, f"{v}_spending", f"{v}_success", b)
    W["cls0"], W["cls6"], W["cls7"] = W["V0_cls_0.1%"], W["V6_cls_0.1%"], W["V7_cls_0.1%"]
    return W


def pattern(W, v):
    """Accounts empty (<= $1) at the start of the first failing year, among taxable, pre-tax, Roth."""
    e = [np.where(W[f"{v}_fail_start_{a}"] <= 1.0, a, "") for a in ACCT[:3]]
    s = pd.Series(["+".join(x for x in t if x) or "none" for t in zip(*e, strict=True)], index=W.index)
    return s


def main():
    W = build()
    W.to_parquet(f"{DATA}/b_paths.parquet")
    n_all = len(W)

    # 1. classes per variant, band and plan
    rows = []
    for v in VARS:
        for b in BANDS:
            c = W[f"{v}_cls_{bname(b)}"]
            for plan in (*PLANS, "both"):
                m = (W.plan == plan) if plan != "both" else np.ones(n_all, bool)
                cc = c[m]
                fails = int((cc != "").sum())
                rev = int(((W[f"{v}_success"] == 1) & (W.owl_margin < -b) & m).sum())
                rows.append({"variant": v, "band": bname(b), "plan": plan, "paths": int(m.sum()), "fails": fails,
                             "market": int((cc == "market").sum()), "tie": int((cc == "tie").sum()),
                             "rule": int((cc == "rule").sum()),
                             "rule_pct_of_paths": 100 * (cc == "rule").sum() / m.sum(),
                             "rule_pct_of_fails": 100 * (cc == "rule").sum() / max(fails, 1),
                             "funds_owl_fails_by_more_than_band": rev})
    CB = pd.DataFrame(rows)
    save(CB, "B_class_bands")

    # 2. fate of V0's rule failures, and the paths each variant breaks, at each band
    rows = []
    for b in BANDS:
        c0, c6, c7 = (W[f"{v}_cls_{bname(b)}"] for v in VARS)
        r0 = c0 == "rule"
        f6, f7 = W.V6_success == 1, W.V7_success == 1
        rows.append({"band": bname(b), "V0_rule_failures": int(r0.sum()),
                     "V7_funds": int((r0 & f7).sum()), "V6_funds": int((r0 & f6).sum()),
                     "both_fund": int((r0 & f6 & f7).sum()), "only_V7_funds": int((r0 & f7 & ~f6).sum()),
                     "only_V6_funds": int((r0 & f6 & ~f7).sum()), "neither_funds": int((r0 & ~f6 & ~f7).sum()),
                     "V7_rule_failures": int((c7 == "rule").sum()), "V6_rule_failures": int((c6 == "rule").sum()),
                     "V7_rule_failures_new_vs_V0": int(((c7 == "rule") & (W.V0_success == 1)).sum()),
                     "V6_rule_failures_new_vs_V0": int(((c6 == "rule") & (W.V0_success == 1)).sum())})
    FT = pd.DataFrame(rows)
    FT["V7_funds_pct"] = 100 * FT.V7_funds / FT.V0_rule_failures
    FT["V6_funds_pct"] = 100 * FT.V6_funds / FT.V0_rule_failures
    save(FT, "B_v0_rule_failures_fate")

    # 3. transitions: class under V0 -> class under V7 (and V6), band 0.1%
    lab = {"": "funded", "market": "market", "tie": "tie", "rule": "rule"}
    tr = []
    for v, cv in (("V7", "cls7"), ("V6", "cls6")):
        t = pd.crosstab(W.cls0.map(lab), W[cv].map(lab)).reindex(index=list(lab.values()), columns=list(lab.values()),
                                                                     fill_value=0)
        t.index.name = "class under V0"
        t = t.reset_index()
        t.insert(0, "variant", v)
        tr.append(t)
    TR = pd.concat(tr, ignore_index=True)
    save(TR, "B_transitions")

    # 4. flips by group x plan and by scenario x plan (band 0.1%)
    def flips(x):
        r0 = x.cls0 == "rule"
        return pd.Series({
            "paths": len(x), "V0_fails": int((x.V0_success == 0).sum()), "V6_fails": int((x.V6_success == 0).sum()),
            "V7_fails": int((x.V7_success == 0).sum()), "V0_rule": int(r0.sum()),
            "V7_funds_V0_rule": int((r0 & (x.V7_success == 1)).sum()),
            "V6_funds_V0_rule": int((r0 & (x.V6_success == 1)).sum()),
            "V7_funds_V0_fails": int(((x.V0_success == 0) & (x.V7_success == 1)).sum()),
            "V6_funds_V0_fails": int(((x.V0_success == 0) & (x.V6_success == 1)).sum()),
            "V7_fails_V0_funds": int(((x.V0_success == 1) & (x.V7_success == 0)).sum()),
            "V6_fails_V0_funds": int(((x.V0_success == 1) & (x.V6_success == 0)).sum()),
            "V7_rule": int((x.cls7 == "rule").sum()), "V6_rule": int((x.cls6 == "rule").sum()),
            "V7_tie": int((x.cls7 == "tie").sum()), "V0_tie": int((x.cls0 == "tie").sum()),
            "V6_tie": int((x.cls6 == "tie").sum())})

    FG = W.groupby(["group", "plan"]).apply(flips).reset_index()
    FG = group_sort(pd.concat([FG, W.assign(group="all").groupby(["group", "plan"]).apply(flips).reset_index()]))
    save(FG, "B_flips_by_group")
    FS = scen_sort(W.groupby(["plan", "scenario"]).apply(flips).reset_index(), short=False)
    save(FS, "B_flips_by_scenario")
    FC = W.groupby(["group", "case", "plan"]).apply(flips).reset_index()
    save(FC, "B_flips_by_case")

    # 5. the rule failures of each variant: size, timing, accounts at failure
    rows, pats = [], []
    sets = {"V0 rule failures": ("V0", W.cls0 == "rule"), "V6 rule failures": ("V6", W.cls6 == "rule"),
            "V7 rule failures": ("V7", W.cls7 == "rule"),
            "V7 rule failures, also V0 rule failures": ("V7", (W.cls7 == "rule") & (W.cls0 == "rule")),
            "V7 rule failures, V0 funds": ("V7", (W.cls7 == "rule") & (W.V0_success == 1)),
            "V7 rule failures, V6 funds": ("V7", (W.cls7 == "rule") & (W.V6_success == 1)),
            "V7 rule failures, V6 fails too": ("V7", (W.cls7 == "rule") & (W.V6_success == 0)),
            "V7 market failures": ("V7", W.cls7 == "market"), "V0 market failures": ("V0", W.cls0 == "market")}
    for name, (v, m) in sets.items():
        x = W[m]
        y = x[f"{v}_years_before_end"]
        r = {"set": name, "paths": len(x), "optimized": int((x.plan == "optimized").sum()),
             "shortfall_median_pct": 100 * x[f"{v}_rule_margin"].median(),
             "shortfall_p90_pct": 100 * x[f"{v}_rule_margin"].quantile(0.9),
             "shortfall_max_pct": 100 * x[f"{v}_rule_margin"].max(),
             "owl_over_median_pct": 100 * x.owl_margin.median(), "owl_over_max_pct": 100 * x.owl_margin.max(),
             "first_fail_last_year_pct": 100 * (y == 0).mean(), "first_fail_last_3_years_pct": 100 * (y <= 2).mean(),
             "years_before_end_median": y.median(), "years_before_end_max": y.max(),
             "first_fail_age_median": x[f"{v}_first_fail_age"].median(),
             "first_fail_age_p10": x[f"{v}_first_fail_age"].quantile(0.1),
             "worst_year_share_median": x[f"{v}_min_spend_ratio"].median(),
             "worst_year_share_min": x[f"{v}_min_spend_ratio"].min(),
             "roth_at_fail_start_median": x[f"{v}_fail_start_roth"].median(),
             "pretax_at_fail_start_median": x[f"{v}_fail_start_pretax"].median(),
             "hsa_at_fail_start_median": x[f"{v}_fail_start_hsa"].median(),
             "left_after_taxable_max": x[f"{v}_fail_left_taxable"].max(),
             "left_after_pretax_max": x[f"{v}_fail_left_pretax"].max(),
             "left_after_roth_max": x[f"{v}_fail_left_roth"].max(),
             "stranded_hsa_paths": int((x[f"{v}_fail_left_hsa"] > 1).sum())}
        for g in GROUPS:
            r[f"n_{g}"] = int((x.group == g).sum())
        rows.append(r)
        if len(x):
            pt = pattern(x, v).value_counts()
            for k, cnt in pt.items():
                pats.append({"set": name, "empty_at_fail_start": k, "paths": int(cnt), "share": cnt / len(x)})
    RF = pd.DataFrame(rows)
    save(RF, "B_rule_failure_profiles")
    PT = pd.DataFrame(pats)
    save(PT, "B_empty_accounts_at_failure")

    # 6. what sets them apart: V0's rule failures, split by what V7 and V6 do; per-path dollars in years of the need
    def feat(x, name):
        r = {"set": name, "paths": len(x), "optimized_pct": 100 * (x.plan == "optimized").mean(),
             "vcases_pct": 100 * (x.group == "vcases").mean(), "IV-4_pct": 100 * (x.group == "IV-4").mean(),
             "V0_shortfall_median_pct": 100 * x.V0_rule_margin.median(),
             "owl_over_median_pct": 100 * x.owl_margin.median()}
        for v in VARS:
            for e in ("topup_pretax_over_cap", "topup_pretax_in_room", "roth_while_pretax_left", "topup_roth",
                      "topup_raised_income_over_cap"):
                r[f"{v}_{e}_yrs_need"] = (x[f"{v}_pp_{e}_usd"] / x.target).median()
        r["tax_V0_minus_V7_yrs"] = ((x.V0_lifetime_tax - x.V7_lifetime_tax) / x.target).median()
        r["tax_V0_minus_V6_yrs"] = ((x.V0_lifetime_tax - x.V6_lifetime_tax) / x.target).median()
        r["tax_V7_minus_V6_yrs"] = ((x.V7_lifetime_tax - x.V6_lifetime_tax) / x.target).median()
        r["V0_over_cap_share_of_pretax_topup"] = (x.V0_pp_topup_pretax_over_cap_usd.sum() /
                                                  max(x.V0_pp_topup_pretax_usd.sum(), 1.0))
        r["V7_years_roth_while_pretax_left_median"] = x.V7_pp_roth_while_pretax_left_years.median()
        return r

    r0 = W.cls0 == "rule"
    f6, f7 = W.V6_success == 1, W.V7_success == 1
    DS = pd.DataFrame([feat(W[r0], "V0 rule failures, all"), feat(W[r0 & f7], "V7 funds"),
                       feat(W[r0 & ~f7], "V7 fails"), feat(W[r0 & ~f7 & f6], "V7 fails, V6 funds"),
                       feat(W[r0 & ~f7 & ~f6], "V7 fails, V6 fails"), feat(W[r0 & f7 & ~f6], "V7 funds, V6 fails")])
    save(DS, "B_what_sets_apart")

    # 7. markdown
    out = ["## B. Classes against Owl (100 paths, 52 cases x 2 plans x 10 scenarios)", "",
           "market: Owl also fails by more than the band; rule: Owl funds by more than the band and the rule falls "
           "short by more than the band; tie: any other failing path. Source: tables/B_class_bands.csv.", ""]
    cb = CB[CB.plan == "both"][["variant", "band", "fails", "market", "tie", "rule", "rule_pct_of_paths",
                                "rule_pct_of_fails", "funds_owl_fails_by_more_than_band"]]
    out += [md(cb, floatfmt={"rule_pct_of_paths": "{:.2f}", "rule_pct_of_fails": "{:.2f}"}), ""]
    out += ["Fate of V0's rule failures (each band's own set). Source: tables/B_v0_rule_failures_fate.csv.", "",
            md(FT, floatfmt={"V7_funds_pct": "{:.1f}", "V6_funds_pct": "{:.1f}"}), ""]
    out += ["Class under V0 against class under V7 and V6 (band 0.1%). Source: tables/B_transitions.csv.", "", md(TR), ""]
    cols = ["group", "plan", "paths", "V0_rule", "V7_funds_V0_rule", "V6_funds_V0_rule", "V7_fails_V0_funds",
            "V6_fails_V0_funds", "V7_rule", "V6_rule", "V0_fails", "V6_fails", "V7_fails"]
    out += ["By group (band 0.1%). Source: tables/B_flips_by_group.csv.", "", md(FG[cols]), ""]
    cols[0] = "scenario"
    out += ["By scenario (band 0.1%). Source: tables/B_flips_by_scenario.csv.", "", md(scen_sort(FS)[cols]), ""]
    out += ["Rule-failure profiles. Shortfall and Owl margin in % of the need; balances in real dollars. "
            "Source: tables/B_rule_failure_profiles.csv.", "",
            md(RF[[c for c in RF.columns if not c.startswith("n_")]], default="{:.2f}"), "",
            "By group: " + md(RF[["set"] + [f"n_{g}" for g in GROUPS]]), "",
            "Accounts empty at the start of the first failing year. Source: tables/B_empty_accounts_at_failure.csv.", "",
            md(PT, floatfmt={"share": "{:.3f}"}), "",
            "V0's rule failures split by what V7 and V6 do. Dollar columns are per-path medians in years of the need. "
            "Source: tables/B_what_sets_apart.csv.", "", md(DS.set_index("set").T.reset_index().rename(columns={"index": "measure"}), default="{:.3f}"), ""]
    print(write_md("B", "\n".join(out)))


if __name__ == "__main__":
    main()
