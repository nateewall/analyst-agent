"""C. The paths V7 breaks (V7 fails, V0 funds), with V6's breaks for contrast (100 paths, 10 scenarios).
List and profile from data/b_paths.parquet (b_classes.py); the mechanism from the year-by-year detail rerun
data/detail_years.parquet (c_detail.py; no Owl solve). Real dollars; 'years of the need' = dollars / need.
Writes tables/C_*.csv and C.md.
"""

import os

import numpy as np
import pandas as pd

from tu_common import DATA, KEY, md, save, write_md

EVS = ("topup_roth", "roth_while_pretax_left", "topup_pretax_in_room", "topup_pretax_over_cap",
       "topup_raised_income_over_cap", "rmd_over_cap", "income_cap_binding", "cap_cut_then_topup_pretax", "deposit")


def mechanism(D, path_key, v_break):
    """Per break path: V0 against the breaking variant, year by year."""
    rows = []
    for k, x in D.groupby(KEY):
        a = x[x.variant == "V0"].set_index("year").sort_index()
        b = x[x.variant == v_break].set_index("year").sort_index()
        H = int(a.horizon.iloc[0])
        tgt = a.target.iloc[0]
        ff = int(b.index[b.fail].min()) if b.fail.any() else -1

        def first_empty(t, col):
            e = t.index[t[col] < 1.0]
            return int(e.min()) if len(e) else -1

        r = dict(zip(KEY, k, strict=True))
        r.update({"breaker": v_break, "horizon": H, "first_fail_year": ff, "years_before_end": H - 1 - ff,
                  "roth_empty_year_V0": first_empty(a, "bal_roth"), f"roth_empty_year_{v_break}": first_empty(b, "bal_roth"),
                  "pretax_empty_year_V0": first_empty(a, "bal_pretax"),
                  f"pretax_empty_year_{v_break}": first_empty(b, "bal_pretax"),
                  "tax_V0_yrs": a.tax.sum() / tgt, f"tax_{v_break}_yrs": b.tax.sum() / tgt,
                  "tax_diff_before_fail_yrs": (b.tax[b.index < ff].sum() - a.tax[a.index < ff].sum()) / tgt,
                  "tax_diff_from_fail_yrs": (b.tax[b.index >= ff].sum() - a.tax[a.index >= ff].sum()) / tgt,
                  "medicare_diff_yrs": (b.medicare.sum() - a.medicare.sum()) / tgt,
                  "roth_topup_V0_yrs": a.take_roth.sum() / tgt, f"roth_topup_{v_break}_yrs": b.take_roth.sum() / tgt,
                  "pretax_topup_V0_yrs": a.take_pretax.sum() / tgt,
                  f"pretax_topup_{v_break}_yrs": b.take_pretax.sum() / tgt,
                  "pretax_out_V0_yrs": (a.w_pretax + a.x).sum() / tgt,
                  f"pretax_out_{v_break}_yrs": (b.w_pretax + b.x).sum() / tgt,
                  "income_over_cap_V0_yrs": np.maximum(0, a.ordinary_income - a.cap_target).sum() / tgt,
                  f"income_over_cap_{v_break}_yrs": np.maximum(0, b.ordinary_income - b.cap_target).sum() / tgt,
                  "deposit_V0_yrs": a.deposit.sum() / tgt, f"deposit_{v_break}_yrs": b.deposit.sum() / tgt,
                  "rmd_V0_yrs": a.rmd.sum() / tgt, f"rmd_{v_break}_yrs": b.rmd.sum() / tgt,
                  f"spend_short_{v_break}_yrs": (b.need - b.spend).clip(lower=0).sum() / tgt,
                  "years_L0_with_topup_V7": int(((b.get("L", 0) < 1.0) & (b.topup > 1.0)).sum()) if v_break == "V7" else np.nan,
                  "years_with_topup_V7": int((b.topup > 1.0).sum()) if v_break == "V7" else np.nan})
        if ff >= 0:
            r["pretax_at_fail_start_V0"] = a.bal_pretax.loc[ff]
            r[f"pretax_at_fail_start_{v_break}"] = b.bal_pretax.loc[ff]
            r["roth_at_fail_start_V0"] = a.bal_roth.loc[ff]
            r[f"roth_at_fail_start_{v_break}"] = b.bal_roth.loc[ff]
            tot0 = a.loc[ff, ["bal_taxable", "bal_pretax", "bal_roth", "bal_hsa"]].sum()
            tot1 = b.loc[ff, ["bal_taxable", "bal_pretax", "bal_roth", "bal_hsa"]].sum()
            r["assets_at_fail_start_V0_yrs"] = tot0 / tgt
            r[f"assets_at_fail_start_{v_break}_yrs"] = tot1 / tgt
            r[f"tax_in_fail_year_{v_break}"] = b.tax.loc[ff]
            r["tax_in_fail_year_V0"] = a.tax.loc[ff]
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    W = pd.read_parquet(f"{DATA}/b_paths.parquet")
    D = pd.read_parquet(f"{DATA}/detail_years.parquet")
    lists = []
    for v in ("V7", "V6"):
        m = (W.V0_success == 1) & (W[f"{v}_success"] == 0)
        x = W[m].copy()
        L = x[[*KEY, "group"]].copy()
        L["breaker"] = v
        L["class_vs_owl"] = x[f"cls{v[1]}"]
        L["owl_margin_pct"] = 100 * x.owl_margin
        L["V0_min_ratio"] = x.V0_min_spend_ratio
        L["breaker_min_ratio"] = x[f"{v}_min_spend_ratio"]
        L["breaker_shortfall_pct"] = 100 * x[f"{v}_rule_margin"]
        L["first_fail_year"] = x[f"{v}_first_fail_year"]
        L["first_fail_age"] = x[f"{v}_first_fail_age"]
        L["years_before_end"] = x[f"{v}_years_before_end"]
        L["other_variant_funds"] = x[f"{'V6' if v == 'V7' else 'V7'}_success"]
        L["tax_minus_V0_yrs"] = (x[f"{v}_lifetime_tax"] - x.V0_lifetime_tax) / x.target
        L["V0_heirs_yrs"] = x.V0_heirs / x.target
        L["V0_end_pretax_yrs"] = x.V0_end_pretax / x.target
        L["V0_end_roth_yrs"] = x.V0_end_roth / x.target
        for e in EVS:
            L[f"V0_{e}_years"] = x[f"V0_pp_{e}_years"]
            L[f"{v}_{e}_years"] = x[f"{v}_pp_{e}_years"]
        lists.append(L)
    BL = pd.concat(lists, ignore_index=True)
    mech = []
    for v in ("V7", "V6"):
        k = BL[BL.breaker == v][KEY]
        d = D.merge(k, on=KEY)
        if len(d):
            mech.append(mechanism(d, KEY, v))
    M = pd.concat(mech, ignore_index=True)
    BL = BL.merge(M, on=[*KEY, "breaker"], how="left", suffixes=("", "_detail"))
    if not (BL.first_fail_year == BL.first_fail_year_detail).all() and not os.environ.get("TOPUP_DEV"):
        raise AssertionError("detail rerun and grid disagree on first fail year")
    save(BL, "C_breaks")

    # summary per breaker
    rows = []
    for v, x in BL.groupby("breaker"):
        r = {"breaker": v, "paths": len(x), "base plan": int((x.plan == "base").sum()),
             "vcases": int((x.group == "vcases").sum()), "IV-4": int((x.group == "IV-4").sum()),
             "BU": int(x.group.str.startswith("BU").sum()), "cases": x.case.nunique(),
             "class rule / tie / market": f"{(x.class_vs_owl == 'rule').sum()} / {(x.class_vs_owl == 'tie').sum()} / "
                                          f"{(x.class_vs_owl == 'market').sum()}",
             "other variant funds": int(x.other_variant_funds.sum()),
             "shortfall median %": x.breaker_shortfall_pct.median(), "shortfall max %": x.breaker_shortfall_pct.max(),
             "worst-year share median": x.breaker_min_ratio.median(), "worst-year share min": x.breaker_min_ratio.min(),
             "fail in last year": int((x.years_before_end == 0).sum()),
             "years before end max": int(x.years_before_end.max()),
             "first fail age median": x.first_fail_age.median(),
             "tax minus V0, median yrs": x.tax_minus_V0_yrs.median(), "tax minus V0, min yrs": x.tax_minus_V0_yrs.min(),
             "V0 min ratio median": x.V0_min_ratio.median()}
        rows.append(r)
    SU = pd.DataFrame(rows)
    save(SU, "C_breaks_summary")
    # which counters fire on the break paths: share of paths, V0 against the breaker
    ev = []
    for v, x in BL.groupby("breaker"):
        for e in EVS:
            ev.append({"breaker": v, "event": e, "paths_V0": int((x[f"V0_{e}_years"] > 0).sum()),
                       f"paths_breaker": int((x[f"{v}_{e}_years"] > 0).sum()),
                       "years_V0_median": x[f"V0_{e}_years"].median(),
                       "years_breaker_median": x[f"{v}_{e}_years"].median()})
    EV = pd.DataFrame(ev)
    save(EV, "C_breaks_counters")
    # by case / scenario / plan
    CS = BL.groupby(["breaker", "group", "case", "plan"]).size().rename("paths").reset_index()
    save(CS, "C_breaks_by_case")
    SC = BL.groupby(["breaker", "scenario"]).size().rename("paths").reset_index()
    save(SC, "C_breaks_by_scenario")

    out = ["## C. The paths V7 breaks (V7 fails, V0 funds), with V6's for contrast", "",
           "Source: tables/C_breaks.csv (one row per path), tables/C_breaks_summary.csv.", "",
           md(SU, default="{:.3f}"), "", "Counters on the break paths (number of paths where each fired at least once; "
           "median path-years). Source: tables/C_breaks_counters.csv.", "", md(EV, default="{:.1f}"), ""]
    cols = ["case", "plan", "scenario", "path", "class_vs_owl", "owl_margin_pct", "breaker_shortfall_pct",
            "breaker_min_ratio", "first_fail_age", "years_before_end", "other_variant_funds", "tax_minus_V0_yrs",
            "roth_empty_year_V0", "roth_empty_year_V7", "pretax_at_fail_start_V7", "tax_diff_before_fail_yrs",
            "tax_diff_from_fail_yrs", "income_over_cap_V0_yrs", "income_over_cap_V7_yrs", "years_L0_with_topup_V7",
            "years_with_topup_V7"]
    out += ["V7's break paths. Source: tables/C_breaks.csv.", "", md(BL[BL.breaker == "V7"].reindex(columns=cols), default="{:.3f}"), ""]
    print(write_md("C", "\n".join(out)))


if __name__ == "__main__":
    main()
