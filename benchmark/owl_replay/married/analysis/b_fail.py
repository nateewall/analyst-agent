"""B. Failure rates of V0-V7, VM1, VM4 and VM5 against Owl F03 for the married IV-1 records (mapping M1), by plan
and scenario (faster_healthcare_costs left out), and on the 1,000-path set; Owl "today" against F03 on the married
base cells; and the married band b_m (design D.2):
  b_m = max(largest per-path |Owl F03 - Owl today| spending gap on the married base cells (2 per record),
            largest Owl miss on V0's "rule funds, Owl fails" paths at the 0.1% band), as a share of the need.
The same F03-today gap on the stored single truth (52 cases) is recomputed for reference (the broad run's 0.638%).
Writes tables/B_*.csv, B_bm.json and B.md.
"""

import numpy as np
import pandas as pd

from common import PLANS, RECORDS, SCEN, SCEN_SHORT, TIE, load, md, save, save_json, scen_sort, truth, write_md

M1_VARS = ("V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "VM1", "VM4", "VM5")


def fail_rates(p, t, keys):
    """Rule failure % and Owl failure % on the same paths."""
    x = p.merge(t, on=["case", "plan", "scenario", "path"], how="left", validate="m:1")
    assert x.owl_success.notna().all()
    g = x.groupby(keys).agg(paths=("success", "size"), rule_fail=("success", lambda s: int((s == 0).sum())),
                            owl_fail=("owl_success", lambda s: int((s == 0).sum()))).reset_index()
    g["rule_fail_pct"] = 100 * g.rule_fail / g.paths
    g["owl_fail_pct"] = 100 * g.owl_fail / g.paths
    g["gap_pp"] = g.rule_fail_pct - g.owl_fail_pct
    return g


def main():
    c = load("cells")
    m1 = c[(c.set == "m1") & (c.status == "ok")]
    p = load("paths_mc100", columns=["case", "plan", "scenario", "variant", "path", "success", "spending"])
    p = p[p.case.isin(RECORDS) & p.scenario.isin(SCEN)]
    t = truth("F03")
    tm = t[t.case.isin(RECORDS)]

    # 1. pooled by variant and plan (mc100, 10 scenarios), with Owl on the same paths
    A = fail_rates(p, tm, ["variant", "plan"])
    Ab = fail_rates(p, tm, ["variant"]).assign(plan="both")
    A = pd.concat([A, Ab], ignore_index=True)
    big = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success"])
    big = big[big.case.isin(RECORDS) & big.scenario.isin(SCEN)]
    # 1,000 paths: all 10 scenarios for V0, V6, V7; base scenario only for the others
    k = big.groupby(["variant", "plan"]).agg(paths1000=("success", "size"),
                                             fail1000=("success", lambda s: int((s == 0).sum())),
                                             scen1000=("scenario", "nunique")).reset_index()
    kb = big.groupby(["variant"]).agg(paths1000=("success", "size"), fail1000=("success", lambda s: int((s == 0).sum())),
                                      scen1000=("scenario", "nunique")).reset_index().assign(plan="both")
    k = pd.concat([k, kb], ignore_index=True)
    k["fail1000_pct"] = 100 * k.fail1000 / k.paths1000
    A = A.merge(k, on=["variant", "plan"], how="left")
    # base scenario only, on both path sets, for every variant (the 1,000-path set has every variant there)
    pb = p[p.scenario == "base"]
    Bs = fail_rates(pb, tm, ["variant", "plan"])
    kk = big[big.scenario == "base"].groupby(["variant", "plan"]).agg(
        paths1000=("success", "size"), fail1000=("success", lambda s: int((s == 0).sum()))).reset_index()
    kk["fail1000_pct"] = 100 * kk.fail1000 / kk.paths1000
    Bs = Bs.merge(kk, on=["variant", "plan"], how="left")
    A["variant"] = pd.Categorical(A.variant, M1_VARS, ordered=True)
    A = A.sort_values(["variant", "plan"])
    save(A, "B_m1_pooled")
    save(Bs, "B_m1_base_scenario")

    # 2. by scenario and plan: V0 and Owl, plus every variant's rule failure %
    S = fail_rates(p, tm, ["variant", "plan", "scenario"])
    save(S, "B_m1_scenario")
    k2 = big.groupby(["variant", "plan", "scenario"]).agg(
        fail1000_pct=("success", lambda s: 100 * (s == 0).mean())).reset_index()
    S = S.merge(k2, on=["variant", "plan", "scenario"], how="left")
    W = S.pivot_table(index=["plan", "scenario"], columns="variant", values="rule_fail_pct").reset_index()
    ow = S[S.variant == "V0"][["plan", "scenario", "owl_fail_pct", "fail1000_pct"]].rename(
        columns={"fail1000_pct": "V0_1000"})
    W = W.merge(ow, on=["plan", "scenario"])
    W = scen_sort(W)
    save(W, "B_m1_scenario_wide")

    # 3. per record (V0 and Owl, 10 scenarios), cells with the gap
    R = fail_rates(p[p.variant == "V0"], tm, ["case", "plan", "scenario"])
    save(R, "B_m1_cells_v0")
    Rr = fail_rates(p[p.variant == "V0"], tm, ["case", "plan"])
    save(Rr, "B_m1_record_v0")
    cell_gap = {"cells": len(R), "mean_gap_pp": R.gap_pp.mean(), "worst_gap_pp": R.gap_pp.max(),
                "cells_gap_gt2": int((R.gap_pp.round(6) > 2).sum()), "cells_gap_ge2": int((R.gap_pp.round(6) >= 2).sum()),
                "cells_rule_better": int((R.gap_pp.round(6) < 0).sum())}

    # 4. Owl today against F03 on the married base cells, and on the single side grid's stored base cells
    tt = truth("today")
    tf = t[t.scenario == "base"]
    J = tf.merge(tt, on=["case", "plan", "scenario", "path"], suffixes=("_f03", "_today"), validate="1:1")
    meta = pd.concat([load("truth_cells", columns=["case", "plan", "target", "source"]).drop_duplicates(["case", "plan"])])
    J = J.merge(meta, on=["case", "plan"], how="left")
    J["gap_pct_need"] = 100 * (J.owl_spending_f03 - J.owl_spending_today).abs() / J.target
    J["flip"] = (J.owl_success_f03 != J.owl_success_today).astype(int)
    T = J.groupby(["source", "plan"]).agg(cells=("case", lambda s: s.nunique()), paths=("path", "size"),
                                          f03_fail_pct=("owl_success_f03", lambda s: 100 * (s == 0).mean()),
                                          today_fail_pct=("owl_success_today", lambda s: 100 * (s == 0).mean()),
                                          flips=("flip", "sum"), max_gap_pct_need=("gap_pct_need", "max"),
                                          p99_gap_pct_need=("gap_pct_need", lambda s: s.quantile(0.99)),
                                          median_gap_pct_need=("gap_pct_need", "median")).reset_index()
    save(T, "B_today_vs_f03")
    Jm = J[J.source == "married"]
    worst = Jm.loc[Jm.gap_pct_need.idxmax()]
    flips = Jm[Jm.flip == 1][["case", "plan", "path", "owl_success_f03", "owl_success_today", "owl_spending_f03",
                              "owl_spending_today", "target", "gap_pct_need"]]
    save(flips, "B_today_flips_married")
    Jcase = Jm.groupby(["case", "plan"]).agg(max_gap_pct_need=("gap_pct_need", "max"), flips=("flip", "sum"),
                                              f03_fail=("owl_success_f03", lambda s: int((s == 0).sum())),
                                              today_fail=("owl_success_today", lambda s: int((s == 0).sum()))
                                              ).reset_index()
    save(Jcase, "B_today_vs_f03_cells")

    # 5. b_m: the second term, V0's rule-funds-Owl-fails misses at 0.1% on M1 (10 scenarios, both plans)
    x = p[p.variant == "V0"].merge(tm, on=["case", "plan", "scenario", "path"], validate="1:1")
    tg = m1[["case", "plan", "target"]].drop_duplicates(["case", "plan"])
    x = x.merge(tg, on=["case", "plan"], validate="m:1")
    x["owl_margin"] = x.owl_spending / x.target - 1
    rf = x[(x.success == 1) & (x.owl_margin < -TIE)]
    save(rf, "B_v0_rule_funds_owl_fails")
    miss_v0 = float(-rf.owl_margin.min()) if len(rf) else 0.0
    # the same over every variant on M1, for reference (not used for b_m)
    xa = p.merge(tm, on=["case", "plan", "scenario", "path"], validate="m:1").merge(tg, on=["case", "plan"])
    xa["owl_margin"] = xa.owl_spending / xa.target - 1
    rfa = xa[(xa.success == 1) & (xa.owl_margin < -TIE)]
    rfa_v = rfa.groupby("variant").agg(paths=("path", "size"), max_miss_pct=("owl_margin", lambda s: -100 * s.min()))
    save(rfa_v.reset_index(), "B_rule_funds_owl_fails_by_variant")
    gap_today = float(Jm.gap_pct_need.max() / 100)
    b_m = max(gap_today, miss_v0)
    Js = J[J.source == "broad"]
    # nuance only (not used for b_m): the same gap on paths where Owl F03 is within 2% of the need
    near = Jm[(Jm.owl_spending_f03 / Jm.target - 1).abs() < 0.02]
    near_s = Js[(Js.owl_spending_f03 / Js.target - 1).abs() < 0.02]
    bm = {"b_m": b_m, "b_m_pct": 100 * b_m,
          "term1_f03_vs_today_max_gap": gap_today,
          "term1_where": {"case": worst.case, "plan": worst.plan, "path": int(worst.path),
                          "f03": float(worst.owl_spending_f03), "today": float(worst.owl_spending_today),
                          "need": float(worst.target)},
          "term1_cells": int(Jm.groupby(["case", "plan"]).ngroups),
          "term2_v0_rule_funds_owl_fails_paths": int(len(rf)),
          "term2_v0_max_owl_miss": miss_v0,
          "all_variants_rule_funds_owl_fails_max_miss": float(-rfa.owl_margin.min()) if len(rfa) else 0.0,
          "single_reference_f03_vs_today_max_gap": float(Js.gap_pct_need.max() / 100) if len(Js) else None,
          "single_reference_cells": int(Js.groupby(["case", "plan"]).ngroups) if len(Js) else 0,
          "single_band_used_by_broad": 0.0064,
          "near_need_2pct_paths_married": int(len(near)),
          "near_need_2pct_max_gap_married": float(near.gap_pct_need.max() / 100) if len(near) else None,
          "near_need_2pct_paths_single": int(len(near_s)),
          "near_need_2pct_max_gap_single": float(near_s.gap_pct_need.max() / 100) if len(near_s) else None,
          "rule": "b_m = max(term1, term2) (design D.2); bands 0.1%, 0.2%, 0.31%, 0.64% are also shown"}
    save_json(bm, "B_bm")
    save_json(cell_gap, "B_cell_gap")

    # markdown
    out = ["## B. Failure rates, married IV-1 (mapping M1)", ""]
    show = A[["variant", "plan", "paths", "rule_fail_pct", "owl_fail_pct", "gap_pp", "fail1000_pct", "scen1000"]]
    out += ["Pooled over 8 records and 10 scenarios, 100 paths (tables/B_m1_pooled.csv). VM4 and V4 run on the "
            "optimized plan only. The 1,000-path column covers 10 scenarios for V0, V6, V7 and the base scenario "
            "only for the others (scen1000).", "", md(show), ""]
    out += ["Base scenario only (tables/B_m1_base_scenario.csv):", "",
            md(Bs[["variant", "plan", "paths", "rule_fail_pct", "owl_fail_pct", "gap_pp", "fail1000_pct"]]), ""]
    out += ["By scenario (tables/B_m1_scenario_wide.csv):", "", md(W), ""]
    out += [f"Cells (record x plan x scenario): {cell_gap}", ""]
    out += ["Owl today against F03, base scenario (tables/B_today_vs_f03.csv):", "", md(T), ""]
    out += [f"b_m: {bm}", ""]
    write_md("B", "\n".join(out))


if __name__ == "__main__":
    main()
