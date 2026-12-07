"""(full married grid) E. Married against single.

1. Paired (trigger T6, design D.1): each married record (mapping M1) that has an ok single version (<record>@single:
   same money, need and draws; single filing, one SS stream, one premium) against it, on the same 100 market paths,
   10 scenarios, V0 only; 32 records (IV-1 r0-r7 of the pilot and 24 of the full grid). Per record, per spec, per
   plan and pooled: rule failures per 100 paths at 0.1%, b_m and the wider bands, all failures, Owl failures,
   'rule funds, Owl fails'; married minus single with a record-cluster bootstrap 95% CI. Heirs: the median heirs gap
   to Owl on paths both the rule and Owl fund (married minus single, record-cluster CI), and the all-path median of
   heirs beside the median on the paths both households fund. A sensitivity leaves out the 4 single-version plans the
   preparation checks flagged (E4: BU-4_r0@single optimized, BU-4_r1@single optimized and base, BU-4_r2@single
   optimized), on both sides.
   T6 fires when the CI of the married-minus-single rule-failure difference lies above 0 (0.1% or b_m), or the
   married heirs gap to Owl is more than 2 points worse than the single one.
2. Unpaired: every married spec (all its ok M1 records) against every group of the single broad run (the single side
   grid: the 52 broad single cases rerun through the married copy, V0, with the broad run's stored Owl truth), with
   independent record-cluster bootstrap CIs of the difference in rule failures per 100 paths. The funded ratios
   differ; this is context, not a paired test.

Full scope only (MARRIED_ANALYSIS_SCOPE=full). Reads data_full/c_m1_paths.parquet, c_sv_paths.parquet,
c_side_paths.parquet, tables_full/B_bm.json, tables_full/A_mapping_offsets.csv, married/map/married_draws.json.
Writes tables_full/E_*.csv, E_t6.json and E.md.
"""

import json
import os

import numpy as np
import pandas as pd

from common import DATA, FULL, MARRIED, PLANS, SPEC_ORDER, TABLES, bands_with_bm, bm, bname, cluster_boot_fast, \
    fmt_ci, md, save, save_json, spec_of, write_md
from e_paired import median_boot, per_path, summarise

assert FULL, "e_full.py is the full-scope section E (set MARRIED_ANALYSIS_SCOPE=full)"
FLAGGED_SV = {("BU-4_r0", "optimized"), ("BU-4_r1", "optimized"), ("BU-4_r1", "base"), ("BU-4_r2", "optimized")}
N_BOOT = 10000


def measures():
    return [f"rf_{bname(b)}" for b in bands_with_bm()] + ["rf_bm", "fail", "owl_fail", "rfof"]


def paired_ci(R, scope_lab, plan):
    """Married minus single per 100 paths, record-cluster CI, from per-record sums R (side, record, plan rows)."""
    X = R[R.plan == plan] if plan != "both" else R.groupby(["side", "record"], as_index=False).sum(numeric_only=True)
    m = X[X.side == "married"].set_index("record").sort_index()
    s = X[X.side == "single version"].set_index("record").sort_index()
    m, s = m.loc[m.index.intersection(s.index)], s.loc[s.index.intersection(m.index)]
    assert (m.paths == s.paths).all()
    rows = []
    for c in measures():
        (e, lo, hi), = cluster_boot_fast((m[c] - s[c]).to_numpy()[:, None], m.paths.to_numpy())
        rows.append({"scope": scope_lab, "plan": plan, "measure": c, "records": len(m), "paths": int(m.paths.sum()),
                     "married_per100": 100 * m[c].sum() / m.paths.sum(),
                     "single_per100": 100 * s[c].sum() / s.paths.sum(), "diff_per100": e, "lo": lo, "hi": hi,
                     "married_count": int(m[c].sum()), "single_count": int(s[c].sum()),
                     "records_married_higher": int((m[c] > s[c]).sum()),
                     "records_married_lower": int((m[c] < s[c]).sum())})
    return rows


def boot_unpaired(a_num, a_den, b_num, b_den, n_boot=N_BOOT, seed=20261207):
    """100*(sum a_num/sum a_den - sum b_num/sum b_den), clusters resampled independently in each group."""
    a_num, a_den, b_num, b_den = (np.asarray(x, float) for x in (a_num, a_den, b_num, b_den))
    est = 100 * (a_num.sum() / a_den.sum() - b_num.sum() / b_den.sum())
    rng = np.random.default_rng(seed)
    ia = rng.integers(0, len(a_den), size=(n_boot, len(a_den)))
    ib = rng.integers(0, len(b_den), size=(n_boot, len(b_den)))
    d = 100 * (a_num[ia].sum(1) / a_den[ia].sum(1) - b_num[ib].sum(1) / b_den[ib].sum(1))
    return float(est), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def main():
    b_m = bm()
    Wm = pd.read_parquet(os.path.join(DATA, "c_m1_paths.parquet"))
    Ws = pd.read_parquet(os.path.join(DATA, "c_sv_paths.parquet"))
    Pm_all = per_path(Wm)
    Pm_all["record"] = Pm_all.case
    Ps = per_path(Ws)
    Ps["record"] = Ps.case.str.replace("@single", "", regex=False)
    paired = sorted(set(Ps.record), key=lambda r: (SPEC_ORDER.index(spec_of(r)), int(r.rsplit("_r", 1)[1])))
    Pm = Pm_all[Pm_all.record.isin(paired)].copy()
    for P in (Pm, Ps, Pm_all):
        P["spec"] = P.record.map(spec_of)
    Pm["side"], Ps["side"] = "married", "single version"
    P = pd.concat([Pm, Ps], ignore_index=True)

    # per record x plan sums (the unit of every CI below)
    R = summarise(P, ["side", "spec", "record", "plan"])
    save(R, "E_t6_by_record_plan")
    Rspec = pd.concat([summarise(P, ["side", "spec", "plan"]), summarise(P, ["side", "spec"]).assign(plan="both"),
                       summarise(P, ["side", "plan"]).assign(spec="all"),
                       summarise(P, ["side"]).assign(spec="all", plan="both")], ignore_index=True)
    save(Rspec, "E_t6_by_spec")

    # 1. married minus single, record-cluster CI: pooled, by spec, by plan; and without the flagged plans
    rows = []
    for plan in ("both", *PLANS):
        rows += paired_ci(R, "all 32 records", plan)
        for spec in [s for s in SPEC_ORDER if s in set(R.spec)]:
            rows += paired_ci(R[R.spec == spec], spec, plan)
    Rf = R[[(r, p) not in FLAGGED_SV for r, p in zip(R.record, R.plan)]]
    for plan in ("both", *PLANS):
        rows += paired_ci(Rf, "all, without the 4 flagged single-version plans", plan)
        rows += paired_ci(Rf[Rf.spec == "BU-4"], "BU-4, without the flagged plans", plan)
    D = pd.DataFrame(rows)
    save(D, "E_t6_diff_ci")

    # heirs: gap to Owl on paths both the rule and Owl fund, married minus single (record-cluster CI)
    hrows = []
    for scope, sel in [("all 32 records", None)] + [(s, s) for s in SPEC_ORDER if s in set(P.spec)]:
        A_ = Pm if sel is None else Pm[Pm.spec == sel]
        B_ = Ps if sel is None else Ps[Ps.spec == sel]
        for plan in ("both", *PLANS):
            a = A_ if plan == "both" else A_[A_.plan == plan]
            b = B_ if plan == "both" else B_[B_.plan == plan]
            e, lo, hi = median_boot(a, b, n_boot=2000 if sel else 4000)
            hrows.append({"scope": scope, "plan": plan, "married_median_gap_pct": a.heirs_gap_pct.median(),
                          "single_median_gap_pct": b.heirs_gap_pct.median(), "diff_pp": e, "lo": lo, "hi": hi})
    H = pd.DataFrame(hrows)
    save(H, "E_t6_heirs_gap")

    # heirs medians: all paths, and on the paths both households (married and single version, V0) fund
    J = Pm.merge(Ps, on=["record", "plan", "scenario", "path"], suffixes=("_m", "_s"))
    J["spec"] = J.record.map(spec_of)
    hm = []
    for scope, X in [("all 32 records", J)] + [(s, J[J.spec == s]) for s in SPEC_ORDER if s in set(J.spec)]:
        bf = (X.fail_m == 0) & (X.fail_s == 0)
        hm.append({"scope": scope, "paths": len(X), "both_fund_paths": int(bf.sum()),
                   "median_heirs_married_all": X.heirs_m.median(), "median_heirs_single_all": X.heirs_s.median(),
                   "median_heirs_married_both_fund": X.heirs_m[bf].median(),
                   "median_heirs_single_both_fund": X.heirs_s[bf].median(),
                   "married_vs_single_all_pct": 100 * (X.heirs_m.median() / X.heirs_s.median() - 1)
                   if X.heirs_s.median() > 0 else np.nan,
                   "married_vs_single_both_fund_pct": 100 * (X.heirs_m[bf].median() / X.heirs_s[bf].median() - 1)
                   if X.heirs_s[bf].median() > 0 else np.nan,
                   "owl_median_heirs_married_all": X.owl_heirs_m.median(),
                   "owl_median_heirs_single_all": X.owl_heirs_s.median()})
    HM = pd.DataFrame(hm)
    save(HM, "E_heirs_medians")

    # same path
    pair = []
    for c in ("rf_0.1%", "rf_bm", "fail", "owl_fail"):
        pair.append({"measure": c, "both": int(((J[f"{c}_m"] == 1) & (J[f"{c}_s"] == 1)).sum()),
                     "married_only": int(((J[f"{c}_m"] == 1) & (J[f"{c}_s"] == 0)).sum()),
                     "single_only": int(((J[f"{c}_m"] == 0) & (J[f"{c}_s"] == 1)).sum())})
    PA = pd.DataFrame(pair)
    save(PA, "E_t6_same_path")

    # per record, with the mapping offsets (tables_full/A_mapping_offsets.csv) and the funded ratio
    Rb = R.groupby(["side", "record"], as_index=False).sum(numeric_only=True)
    A = Rb.pivot(index="record", columns="side", values=["rf_0.1%", "rf_bm", "fail", "owl_fail", "paths"])
    A.columns = [f"{c}|{s}" for c, s in A.columns]
    A = A.reset_index()
    for c in ("rf_0.1%", "rf_bm", "fail", "owl_fail"):
        A[f"{c}_per100_diff"] = 100 * (A[f"{c}|married"] - A[f"{c}|single version"]) / A["paths|married"]
    med = P.groupby(["side", "record"]).heirs_gap_pct.median().unstack("side")
    A["heirs_gap_diff_pp"] = A.record.map(med["married"] - med["single version"])
    off = pd.read_csv(os.path.join(TABLES, "A_mapping_offsets.csv"))
    A = A.merge(off, on="record", how="left")
    draws = json.load(open(os.path.join(MARRIED, "map", "married_draws.json")))
    fr = {x["id"]: x["derived"].get("funded_ratio") for x in draws["records"]}
    A["funded_ratio"] = A.record.map(fr)
    A["spec"] = A.record.map(spec_of)
    save(A, "E_t6_married_minus_single")

    d = D.set_index(["scope", "plan", "measure"])
    d01 = d.loc[("all 32 records", "both", "rf_0.1%")]
    dbm = d.loc[("all 32 records", "both", "rf_bm")]
    hd = H[(H.scope == "all 32 records") & (H.plan == "both")].iloc[0]
    fires_rf = bool(d01.lo > 0 or dbm.lo > 0)
    fires_heirs = bool(hd.diff_pp < -2)
    by_spec = {}
    for spec in [s for s in SPEC_ORDER if s in set(R.spec)]:
        x01, xbm = d.loc[(spec, "both", "rf_0.1%")], d.loc[(spec, "both", "rf_bm")]
        hs = H[(H.scope == spec) & (H.plan == "both")].iloc[0]
        by_spec[spec] = {"records": int(x01.records), "diff_per100_0.1%": [x01.diff_per100, x01.lo, x01.hi],
                         "diff_per100_b_m": [xbm.diff_per100, xbm.lo, xbm.hi],
                         "heirs_gap_diff_pp": [hs.diff_pp, hs.lo, hs.hi],
                         "fires": bool(x01.lo > 0 or xbm.lo > 0 or hs.diff_pp < -2)}
    by_plan = {p: {"diff_per100_0.1%": [d.loc[("all 32 records", p, "rf_0.1%")][k] for k in ("diff_per100", "lo", "hi")],
                   "diff_per100_b_m": [d.loc[("all 32 records", p, "rf_bm")][k] for k in ("diff_per100", "lo", "hi")]}
               for p in PLANS}
    fl = d.loc[("all, without the 4 flagged single-version plans", "both", "rf_0.1%")]
    t6 = {"band_b_m": b_m, "records": len(paired),
          "rule_fail_diff_per100_0.1%": [float(d01.diff_per100), float(d01.lo), float(d01.hi)],
          "rule_fail_diff_per100_b_m": [float(dbm.diff_per100), float(dbm.lo), float(dbm.hi)],
          "married_rule_fail_0.1%": int(d01.married_count), "single_rule_fail_0.1%": int(d01.single_count),
          "married_rule_fail_b_m": int(dbm.married_count), "single_rule_fail_b_m": int(dbm.single_count),
          "heirs_gap_diff_pp_both_plans": [float(hd.diff_pp), float(hd.lo), float(hd.hi)],
          "by_plan": by_plan, "by_spec": by_spec,
          "without_flagged_diff_per100_0.1%": [float(fl.diff_per100), float(fl.lo), float(fl.hi)],
          "fires_rule_failure_ci_above_0": fires_rf, "fires_heirs_gap_worse_than_2pp": fires_heirs,
          "T6_fires": fires_rf or fires_heirs,
          "T6_fires_in_any_spec": any(v["fires"] for v in by_spec.values()),
          "rule": "T6 fires if the record-cluster CI of (married - single) rule failures per 100 paths lies above 0, "
                  "or the married heirs gap to Owl is more than 2 points worse than the single one"}
    save_json(t6, "E_t6")

    # 2. unpaired: every married spec against every single group of the broad run (V0, 10 scenarios, both plans)
    Wx = pd.read_parquet(os.path.join(DATA, "c_side_paths.parquet"))
    Px = per_path(Wx)
    Px["record"] = Px.case
    Px["spec"] = Wx.group.to_numpy()
    Pm_all["spec"] = Pm_all.record.map(spec_of)
    sc = {x["id"]: x["funded_ratio"] for x in draws.get("single_calibration", [])}

    def rec_sums(Q):
        return Q.groupby("record").agg(paths=("path", "size"), rf01=("rf_0.1%", "sum"), rfbm=("rf_bm", "sum"),
                                       rf064=("rf_0.64%", "sum"), fail=("fail", "sum"), owl_fail=("owl_fail", "sum"))

    groups_m = [(s, Pm_all[Pm_all.spec == s]) for s in SPEC_ORDER if s in set(Pm_all.spec)] + [("married all", Pm_all)]
    groups_s = [(g, Px[Px.spec == g]) for g in ("BU-1", "BU-2", "BU-3", "BU-5", "IV-4", "vcases")] + \
               [("single 52 all", Px)]
    urows = []
    for ml, Mq in groups_m:
        a = rec_sums(Mq)
        for sl, Sq in groups_s:
            b = rec_sums(Sq)
            r = {"married": ml, "single": sl, "married_records": len(a), "single_cases": len(b),
                 "married_fail_pct": 100 * a.fail.sum() / a.paths.sum(),
                 "married_owl_fail_pct": 100 * a.owl_fail.sum() / a.paths.sum(),
                 "single_fail_pct": 100 * b.fail.sum() / b.paths.sum(),
                 "single_owl_fail_pct": 100 * b.owl_fail.sum() / b.paths.sum()}
            r["married_gap_pp"] = r["married_fail_pct"] - r["married_owl_fail_pct"]
            r["single_gap_pp"] = r["single_fail_pct"] - r["single_owl_fail_pct"]
            for col, lab in (("rf01", "0.1%"), ("rfbm", "b_m"), ("rf064", "0.64%")):
                e, lo, hi = boot_unpaired(a[col], a.paths, b[col], b.paths)
                r[f"married_rule_per100_{lab}"] = 100 * a[col].sum() / a.paths.sum()
                r[f"single_rule_per100_{lab}"] = 100 * b[col].sum() / b.paths.sum()
                r[f"diff_per100_{lab}"], r[f"lo_{lab}"], r[f"hi_{lab}"] = e, lo, hi
            e, lo, hi = boot_unpaired(a.fail - a.owl_fail, a.paths, b.fail - b.owl_fail, b.paths)
            r["gap_diff_pp"], r["gap_lo"], r["gap_hi"] = e, lo, hi
            frm = [fr.get(x) for x in a.index if fr.get(x) is not None]
            frs = [sc.get(x) for x in b.index if sc.get(x) is not None]
            r["married_funded_ratio"] = f"{min(frm):.2f}-{max(frm):.2f}" if frm else ""
            r["single_funded_ratio"] = f"{min(frs):.2f}-{max(frs):.2f}" if frs else ""
            urows.append(r)
    U = pd.DataFrame(urows)
    save(U, "E_unpaired_spec_vs_single_groups")

    # markdown
    show = ["scope", "plan", "measure", "records", "married_per100", "single_per100", "diff_per100", "lo", "hi",
            "married_count", "single_count", "records_married_higher", "records_married_lower"]
    out = ["## E. Married against single (full married grid)", "",
           f"b_m = {100 * b_m:.4f}% (tables_full/B_bm.json). Paired: {len(paired)} records with an ok single version, "
           "V0, 100 paths, 10 scenarios.", "",
           "Married minus single per 100 paths, record-cluster 95% CI (tables_full/E_t6_diff_ci.csv):", "",
           md(D[D.measure.isin(["rf_0.1%", "rf_bm", "rf_0.64%", "fail", "owl_fail"]) & (D.plan == "both")][show]), "",
           "By plan, all records:", "",
           md(D[D.measure.isin(["rf_0.1%", "rf_bm"]) & (D.plan != "both") & (D.scope == "all 32 records")][show]), "",
           "Heirs gap to Owl on paths both fund, married minus single (tables_full/E_t6_heirs_gap.csv):", "", md(H), "",
           "Heirs medians, all paths and paths both households fund (tables_full/E_heirs_medians.csv):", "", md(HM), "",
           f"T6 (tables_full/E_t6.json): fires={t6['T6_fires']}; 0.1% {fmt_ci(*t6['rule_fail_diff_per100_0.1%'], d=3)}; "
           f"b_m {fmt_ci(*t6['rule_fail_diff_per100_b_m'], d=3)}; heirs {fmt_ci(*t6['heirs_gap_diff_pp_both_plans'])}", "",
           "Same path (tables_full/E_t6_same_path.csv):", "", md(PA), "",
           "Per record (tables_full/E_t6_married_minus_single.csv):", "",
           md(A[["record", "funded_ratio", "rf_0.1%|married", "rf_0.1%|single version", "rf_bm|married",
                 "rf_bm|single version", "fail_per100_diff", "owl_fail_per100_diff", "heirs_gap_diff_pp",
                 "n_gap_years", "pre65_years", "ss_married_minus_record_lifetime_pct"]]), "",
           "Unpaired, each married spec against each single group (tables_full/E_unpaired_spec_vs_single_groups.csv):",
           "", md(U[["married", "single", "married_records", "single_cases", "married_fail_pct", "single_fail_pct",
                     "married_gap_pp", "single_gap_pp", "married_rule_per100_0.1%", "single_rule_per100_0.1%",
                     "diff_per100_0.1%", "lo_0.1%", "hi_0.1%", "diff_per100_b_m", "lo_b_m", "hi_b_m"]]), ""]
    write_md("E", "\n".join(out))


if __name__ == "__main__":
    main()
