"""E. Approach-level failures: cases Owl could not solve, cases the replay refused or left out, mean-path
reproduction, numerical problems in the replay cells, Owl yardstick health, F03 against today, and the two
healthcare scenarios being the same test.
Writes tables/E_*.csv and E.md.
"""

import json
import os

import numpy as np
import pandas as pd

from common import ACCT, SCEN, TIE, load, md, save, write_md

BROAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    out = ["## E. Approach-level failures and numerical checks", ""]
    with open(os.path.join(BROAD, "cases", "manifest.json")) as f:
        m = json.load(f)
    # 1. case statuses
    rows = []
    for c in m["cases"]:
        r = {"case": c["id"], "source": c["source"], "status": c["status"]}
        if c["status"] != "ok":
            ow = c.get("owl", {}) or {}
            probe = ow.get("max_spending_probe") or {}
            r["owl_max_share_of_need"] = probe.get("share_of_need")
            r["reason"] = (c.get("error") or c.get("reason") or "")[:160]
        rows.append(r)
    st = pd.DataFrame(rows)
    save(st, "E_case_status")
    bad = st[st.status != "ok"]
    out += [f"Case statuses (cases/manifest.json): {int((st.status == 'ok').sum())} ok of {len(st)}. "
            f"Married specs left out: {len(m['married_specs_excluded'])} specs x {m['draws_per_spec']} draws = "
            f"{len(m['married_specs_excluded']) * m['draws_per_spec']} records. Source: tables/E_case_status.csv.", "",
            md(bad[["case", "source", "status", "owl_max_share_of_need"]],
               floatfmt={"owl_max_share_of_need": "{:.4f}"}), ""]

    # 2. mean-path reproduction: the rule under test (V0) on Owl's own mean-rate path, both plans
    # (rerun/meanpath_v0.py; the manifest's mean_path_r7 is the earlier R7 prototype's check, kept beside it)
    with open(os.path.join(BROAD, "rerun", "meanpath_v0.json")) as f:
        mpj = json.load(f)
    r7 = {(c["id"], p): (c["owl"][p].get("mean_path_r7") or {}) for c in m["cases"] if c["status"] == "ok"
          for p in ("optimized", "base")}
    mp = []
    for r in mpj["rows"]:
        ev = r["events"]
        old = r7.get((r["case"], r["plan"]), {})
        mp.append({"case": r["case"], "plan": r["plan"], "funds_need": r["funds_need"],
                   "min_spend_ratio": r["min_spend_ratio"], "bequest_err_pct": r["bequest_err_pct"],
                   "conv_rule": r["conv_rule_nominal"], "conv_owl": r["conv_owl_nominal"],
                   "r7_bequest_err_pct": old.get("bequest_err_pct"),
                   **{f"{k}_py": ev.get(k, {}).get("path_years", 0) for k in
                      ("income_cap_binding", "rmd_over_cap", "topup_any", "cap_cut_then_topup_pretax",
                       "hsa_cap_shares", "hsa_cap_topup", "deposit")},
                   "income_cap_usd": ev.get("income_cap_binding", {}).get("usd_real", 0.0),
                   "topup_usd": ev.get("topup_any", {}).get("usd_real", 0.0)})
    mp = pd.DataFrame(mp)
    mp["conv_diff"] = mp.conv_rule - mp.conv_owl
    save(mp, "E_mean_path")
    be = mp.bequest_err_pct.dropna()
    out += [f"Mean path (rerun/meanpath_v0.json: the rule V0, rules_rev {mpj['rules_rev']}, replayed on Owl's own "
            f"mean-rate path): {int(mp.funds_need.sum())} of {len(mp)} plan runs fund the need (lowest year's "
            f"spending {mp.min_spend_ratio.min():.7f} of the need). Heirs against Owl's plan, on the {len(be)} runs "
            f"where Owl leaves a bequest: {be.min():+.2f}% to {be.max():+.2f}%. Largest total-conversion "
            f"difference: ${mp.conv_diff.abs().max():,.0f}. Runs where the income cap fires: "
            f"{int((mp.income_cap_binding_py > 0).sum())} (median ${mp[mp.income_cap_binding_py > 0].income_cap_usd.median():,.0f} "
            f"cut over the plan, largest ${mp.income_cap_usd.max():,.0f}); runs where the top-up fires: "
            f"{int((mp.topup_any_py > 0).sum())} (median ${mp[mp.topup_any_py > 0].topup_usd.median():,.0f} over the plan, "
            f"largest ${mp.topup_usd.max():,.0f}). Source: tables/E_mean_path.csv.", ""]

    # 3. numerical scans of every ok replay cell
    c = load("cells")
    ok = c[c.status == "ok"].copy()
    figs = [k for k in ok.columns if k.startswith("fig_")]
    n_nan_fig = int(ok[figs].isna().sum().sum())
    nfail = np.round((1 - ok.fig_probability_of_success) * ok.n_paths).astype(int)
    exh_mismatch = int((ok.ev_topup_exhausted_paths != nfail).sum())
    p10_at_cap = int((ok.fig_sustainable_spending >= 2 * ok.target * (1 - 1e-6)).sum())
    checks = {
        "ok replay cells": len(ok),
        "NaN in any of the seven figures": n_nan_fig,
        "cells where failing paths != paths with a failing year (topup_exhausted)": exh_mismatch,
        "path-years with the RMD floor raising the share (rmd_floor)": int(ok.ev_rmd_floor_py.sum()),
        "path-years with pre-tax withdrawal below the RMD (rmd_unmet)": int(ok.ev_rmd_unmet_py.sum()),
        "path-years with pre-tax share + conversion above balance": int(ok.ev_share_short_pretax_py.sum()),
        "path-years where an undefined share drained an account (plan_edge_drain)": int(ok.ev_plan_edge_drain_py.sum()),
        "plan years where the plan withdraws from an empty account": int(ok.plan_withdraws_from_empty_years.sum()),
        "plan years with a share above 1": int(ok.plan_share_over_1_years.sum()),
        "cells whose p10 spending sits at the bisection's upper end (2 x need)": p10_at_cap,
        "ties (failing paths within 0.1% of the need), all ok cells": int(ok.ties.sum()),
    }
    for bank in ("mc100", "s1001x1000"):
        p = load("paths_mc100" if bank == "mc100" else "paths_1000")
        num = [k for k in p.columns if p[k].dtype.kind == "f"]
        neg = {k: int((p[k] < -1e-6).sum()) for k in num}
        checks[f"{bank}: paths rows"] = len(p)
        checks[f"{bank}: NaN in spending"] = int(p.spending.isna().sum())
        checks[f"{bank}: negative values in any per-path money field"] = int(sum(neg.values()))
        f = p[p.first_fail_year >= 0]
        left = sum(int((f[f"fail_left_{a}"] > 1).sum()) for a in ACCT[:3])
        checks[f"{bank}: failing paths with taxable, pre-tax or Roth money left after the first failing year"] = left
        checks[f"{bank}: failing paths with HSA money left after the first failing year"] = int(
            (f.fail_left_hsa > 1).sum())
        checks[f"{bank}: failing paths with HSA money at the start of the first failing year"] = int(
            (f.fail_start_hsa > 1).sum())
        mis = int(((p.success == 1) != (p.first_fail_year < 0)).sum())
        checks[f"{bank}: paths where success and first failing year disagree"] = mis
    ch = pd.DataFrame([{"check": k, "value": v} for k, v in checks.items()])
    save(ch, "E_numeric_checks")
    out += ["Numerical checks on the replay outputs (all variants and both banks together). "
            "Source: tables/E_numeric_checks.csv.", "", md(ch), ""]
    # the same, split by variant (mc100 per-path; cells from both banks)
    pv = load("paths_mc100", columns=["variant", "first_fail_year", "fail_start_hsa", "fail_left_hsa"])
    fv = pv[pv.first_fail_year >= 0]
    bv = fv.groupby("variant").agg(
        failing_paths=("variant", "size"),
        hsa_money_at_start_of_failing_year=("fail_start_hsa", lambda x: int((x > 1).sum())),
        hsa_money_left_after_it=("fail_left_hsa", lambda x: int((x > 1).sum())),
        median_left_if_any=("fail_left_hsa", lambda x: x[x > 1].median())).reset_index()
    cv = ok.groupby("variant")[["ev_rmd_floor_py", "ev_rmd_unmet_py", "ties"]].sum().reset_index()
    bv = bv.merge(cv, on="variant")
    save(bv, "E_numeric_by_variant")
    out += ["Split by variant: failing paths and HSA money at failure (mc100), RMD floor and RMD-unmet "
            "path-years and ties (all ok cells, both banks). Source: tables/E_numeric_by_variant.csv.", "",
            md(bv, floatfmt={"median_left_if_any": "{:,.0f}"}), ""]

    # 4. Owl yardstick health
    t = load("truth_cells")
    tk = t[t.status == "ok"]
    dec = load("owl_dec")
    tp = load("truth_paths")
    oh = {
        "Owl truth cells ok (F03 / today)": f"{int((tk.cfg == 'F03').sum())} / {int((tk.cfg == 'today').sum())}",
        "funded paths where Owl's bequest solve failed": int(tk.bequest_infeasible_on_funded.fillna(0).sum()),
        "paths with Owl fallback / walk-back (F03 spending batch)": f"{int(tk.diag_fallback.fillna(0).sum())} / "
                                                                    f"{int(tk.diag_walkback.fillna(0).sum())}",
        "loop end states seen (F03 spending batch)": ", ".join(sorted({k for v in tk.diag_cv_kinds.dropna()
                                                                       for k in json.loads(v)})),
        "paths with NaN in Owl's recorded decisions": int(dec.owl_spend_nan.sum()),
        "NaN in Owl per-path spending": int(tp.owl_spending.isna().sum()),
    }
    oh = pd.DataFrame([{"check": k, "value": v} for k, v in oh.items()])
    save(oh, "E_owl_checks")
    out += ["Owl yardstick health. Source: tables/E_owl_checks.csv.", "", md(oh), ""]

    # 5. F03 against today: flips and their effect on the classification of rule failures (base scenario)
    with open(os.path.join(BROAD, "raw", "checks", "f03_flips.json")) as f:
        fl = json.load(f)
    b = pd.read_parquet("data/b_paths_v0.parquet")
    b = b[b.scenario == "base"]
    td = tp[(tp.cfg == "today") & (tp.scenario == "base")][["case", "plan", "path", "owl_success", "owl_spending"]]
    x = b.merge(td.rename(columns={"owl_success": "s_today", "owl_spending": "g_today"}),
                on=["case", "plan", "path"])
    m_today = x.g_today / x.target - 1
    fail = x.success == 0
    cls_today = np.where(~fail, "", np.where(m_today.abs() <= TIE, "tie",
                         np.where(x.s_today == 0, "market", np.where(x.tie == 1, "tie", "rule"))))
    x["cls_today"] = cls_today
    xf = x[fail]
    ct = pd.crosstab(xf.cls, xf.cls_today)
    save(ct, "E_class_F03_vs_today", index=True)
    out += [f"F03 against today, base scenario (raw/checks/f03_flips.json): {fl['totals']['flips']} of "
            f"{fl['totals']['paths']} path-plans flip, and {fl['totals']['stress_flips']} of "
            f"{fl['totals']['stress_paths']} stress paths; the largest per-path spending gap is "
            f"{fl['totals']['max_abs_spending_diff_pct_of_need']}% of the need. Classification of the rule's "
            f"failing paths on the {x[['case', 'plan']].drop_duplicates().shape[0]} cells that have both "
            "(rows F03, columns today). Source: tables/E_class_F03_vs_today.csv.", "", md(ct, index=True), ""]

    # 6. faster_healthcare_costs against stress_healthcare (recomputed from the extracted data)
    p = load("paths_mc100", columns=["case", "plan", "scenario", "variant", "path", "success", "spending"])
    a = p[(p.scenario == "faster_healthcare_costs") & (p.variant == "V0")]
    bb = p[(p.scenario == "stress_healthcare") & (p.variant == "V0")]
    j = a.merge(bb, on=["case", "plan", "path"], suffixes=("_f", "_s"))
    ta = tp[(tp.scenario == "faster_healthcare_costs") & (tp.cfg == "F03")]
    tb = tp[(tp.scenario == "stress_healthcare") & (tp.cfg == "F03")]
    jt = ta.merge(tb, on=["case", "plan", "path"], suffixes=("_f", "_s"))
    out += [f"faster_healthcare_costs against stress_healthcare (mc100): rule success identical on "
            f"{int((j.success_f == j.success_s).sum())} of {len(j)} paths, largest spending difference "
            f"${(j.spending_f - j.spending_s).abs().max():.2f}; Owl success identical on "
            f"{int((jt.owl_success_f == jt.owl_success_s).sum())} of {len(jt)} paths. So the two count once.", ""]
    print(write_md("E", "\n".join(out)))


if __name__ == "__main__":
    main()
