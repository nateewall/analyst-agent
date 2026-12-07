"""G. Triggers T1-T6 (design D.1) with their numbers, and the adoption rule (design D.3) for VM1, VM4, VM5 and VS1 on
the married data, and for VM1, VM4 and VM5 on the single side grid (52 broad single cases, stored truth), at the 0.1%
band and at b_m; the married-or-general test; V6 and V7 against V0 for couples, with the cost of keeping Roth last.

Adoption items (each at 0.1% and b_m, mc100, 10 scenarios, over the plans the variant runs on):
  1 the variant's trigger fired on V0 (VM5 has none);
  2 paired gain: r = V0 rule failures the variant removes, k = the reverse; r > k with an exact two-sided binomial
    p < 0.05, and at least 25% fewer rule failures than V0; a record-cluster bootstrap 95% CI of the change in rule
    failures per 100 paths beside it;
  3 no cell (record x plan x scenario) with a failure rate more than 2 points above V0's;
  4 on paths both fund, median heirs change (variant median / V0 median - 1) no lower than -0.5%;
  5 direction check on the s1001x1000 base-scenario cells: the variant's failure rate not above V0's;
  6 roth_while_pretax_left = 0.
Married or general: (married change in rule failures per 100 paths) - (single-version change), paired by record,
record-cluster bootstrap 95% CI; a married refinement only if the CI excludes 0.
Writes tables/G_*.csv, G_triggers.json, G_adoption.json and G.md.
"""

import json
import os

import numpy as np
import pandas as pd

from common import DATA, MARRIED, PLANS, RECORDS, SCEN, binom_two_sided, bm, cluster_boot, cluster_boot_fast, load, \
    load_json, md, paths_wide, rule_fail, save, save_json, write_md

N_BOOT = 10000


def verdict_mg(lo, hi):
    """Married or general (design D.3), from the CI of (married change) - (single-version change) in rule failures
    per 100 paths: a married refinement only if the married effect beats the single one (the CI lies below 0). A CI
    above 0 means the married effect is smaller: a general change, labelled so. Otherwise general."""
    if hi < 0:
        return "married-specific"
    if lo > 0:
        return "general (married effect smaller; judge on the 52 singles)"
    return "general (judge on the 52 singles)"


# ----------------------------------------------------------------------------------------- helpers
def boot_ratio_diff(df, cluster, a_num, a_den, b_num, b_den, n_boot=N_BOOT):
    """Cluster bootstrap of 100*(sum a_num/sum a_den - sum b_num/sum b_den)."""
    def stat(s):
        if s[a_den] == 0 or s[b_den] == 0:
            return np.nan
        return 100 * (s[a_num] / s[a_den] - s[b_num] / s[b_den])
    return cluster_boot(df, cluster, [a_num, a_den, b_num, b_den], stat, n_boot=n_boot)


def heirs_change(X, v, base="V0"):
    both = (X[f"{v}_success"] == 1) & (X[f"{base}_success"] == 1)
    Y = X[both]
    if not len(Y):
        return np.nan, np.nan, 0
    med = 100 * (Y[f"{v}_heirs"].median() / Y[f"{base}_heirs"].median() - 1)
    per_path_years = ((Y[f"{v}_heirs"] - Y[f"{base}_heirs"]) / Y.target).median()
    return float(med), float(per_path_years), int(len(Y))


def adoption(W, v, bands, cluster, big=None, base="V0", trigger=None, label=""):
    """Items 2-6 of the adoption rule for variant v against base on the wide frame W (rows where v ran)."""
    X = W[W[f"{v}_success"].notna() & W[f"{base}_success"].notna()].copy()
    out = {"variant": v, "data": label, "paths": int(len(X)), "trigger_fired": trigger}
    # 3. cells
    cell = X.groupby(["case", "plan", "scenario"]).agg(
        fv=(f"{v}_success", lambda s: 100 * (s == 0).mean()), f0=(f"{base}_success", lambda s: 100 * (s == 0).mean()))
    cell["d"] = cell.fv - cell.f0
    out["cells"] = int(len(cell))
    out["cells_worse_gt2"] = int((cell.d.round(9) > 2).sum())
    out["worst_cell_pp"] = float(cell.d.max())
    out["fail_pct_base"] = float(100 * (X[f"{base}_success"] == 0).mean())
    out["fail_pct_var"] = float(100 * (X[f"{v}_success"] == 0).mean())
    # 4. heirs
    h, hy, nb = heirs_change(X, v, base)
    out["heirs_median_change_pct"], out["heirs_per_path_median_change_years"], out["heirs_both_fund_paths"] = h, hy, nb
    # 5. direction on the 1,000-path base cells
    if big is not None and len(big):
        out["dir_fail_pct_base_1000"] = float(100 * (big[f"{base}_success"] == 0).mean())
        out["dir_fail_pct_var_1000"] = float(100 * (big[f"{v}_success"] == 0).mean())
        out["dir_paths_1000"] = int(len(big))
        out["item5_direction_ok"] = out["dir_fail_pct_var_1000"] <= out["dir_fail_pct_base_1000"] + 1e-12
    else:
        out["item5_direction_ok"] = None
    # 6. Roth last
    rw = X[f"{v}_pp_roth_while_pretax_left_years"].fillna(0)
    out["roth_while_pretax_left_path_years"] = int(rw.sum())
    out["roth_while_pretax_left_paths_pct"] = float(100 * (rw > 0).mean())
    if f"{v}_pp_roth_while_pretax_left_usd" in X:
        out["roth_while_pretax_left_usd"] = float(X[f"{v}_pp_roth_while_pretax_left_usd"].fillna(0).sum())
    if big is not None and len(big) and f"{v}_pp_roth_while_pretax_left_years" in big:
        out["roth_while_pretax_left_path_years_1000"] = int(big[f"{v}_pp_roth_while_pretax_left_years"].fillna(0).sum())
    out["item6_roth_last_ok"] = out["roth_while_pretax_left_path_years"] == 0 and \
        out.get("roth_while_pretax_left_path_years_1000", 0) == 0
    out["item3_cells_ok"] = out["cells_worse_gt2"] == 0
    out["item4_heirs_ok"] = bool(h >= -0.5) if np.isfinite(h) else None
    # 2. paired gain, per band
    per_band = {}
    for bl, b in bands:
        r0 = rule_fail(X, f"{base}_spending", f"{base}_success", b)
        rv = rule_fail(X, f"{v}_spending", f"{v}_success", b)
        r = int((r0 & ~rv).sum())
        k = int((~r0 & rv).sum())
        p = binom_two_sided(r, k)
        n0, nv = int(r0.sum()), int(rv.sum())
        red = (n0 - nv) / n0 if n0 else np.nan
        d = pd.DataFrame({"c": X[cluster].to_numpy(), "d": rv.astype(int) - r0.astype(int), "n": 1})
        g = d.groupby("c").agg(d=("d", "sum"), n=("n", "sum"))
        (e, lo, hi), = cluster_boot_fast(g.d.to_numpy()[:, None], g.n.to_numpy())
        item2 = (r > k) and (p < 0.05) and (np.isfinite(red) and red >= 0.25)
        per_band[bl] = {"V0_rule_failures": n0, "var_rule_failures": nv, "r": r, "k": k, "p": p,
                        "reduction_pct": 100 * red if np.isfinite(red) else None,
                        "change_per100": e, "ci_lo": lo, "ci_hi": hi, "item2_ok": bool(item2)}
    out["bands"] = per_band
    trig_ok = trigger if trigger is not None else True
    out["adopt"] = {bl: bool(trig_ok and per_band[bl]["item2_ok"] and out["item3_cells_ok"]
                             and (out["item4_heirs_ok"] is not False) and (out["item5_direction_ok"] is not False)
                             and out["item6_roth_last_ok"]) for bl in per_band}
    return out


def flat(a):
    rows = []
    for bl, d in a["bands"].items():
        r = {k: v for k, v in a.items() if k not in ("bands", "adopt")}
        r.update(band=bl, **d, adopt=a["adopt"][bl])
        rows.append(r)
    return rows


def big_wide(cases, variants, plans=PLANS, scen=("base",)):
    p = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success",
                                    "pp_roth_while_pretax_left_years"])
    p = p[p.case.isin(set(cases)) & p.variant.isin(set(variants)) & p.scenario.isin(set(scen)) & p.plan.isin(plans)]
    w = p.pivot(index=["case", "plan", "scenario", "path"], columns="variant",
                values=["success", "pp_roth_while_pretax_left_years"])
    w.columns = [f"{v}_{c}" for c, v in w.columns]
    return w.reset_index()


# ----------------------------------------------------------------------------------------- triggers
def trigger_t1(W, cells_v0, cluster, b_m):
    """T1 on V0: (a) headroom cuts vs plan-years with head >= $5k; (b) cut paths vs other paths."""
    a_num = float(cells_v0.ev_income_cap_cut_headroom_py.sum())
    a_den = float((cells_v0.paths_total * cells_v0.plan_years_head_ge_5k).sum())
    by_plan = {}
    for p, g in cells_v0.groupby("plan"):
        den = float((g.paths_total * g.plan_years_head_ge_5k).sum())
        by_plan[p] = 100 * g.ev_income_cap_cut_headroom_py.sum() / den if den else None
    a = 100 * a_num / a_den
    X = W.copy()
    X["cut"] = (X.V0_pp_income_cap_cut_headroom_years.fillna(0) >= 1).astype(int)
    res = {"a_headroom_cut_path_years": a_num, "a_paths_x_head_years": a_den, "a_pct": a, "a_pct_by_plan": by_plan,
           "a_fires": a > 10, "paths_with_cut": int(X.cut.sum()), "paths": int(len(X))}
    for bl, b in (("0.1%", 0.001), ("b_m", b_m)):
        X["rf"] = rule_fail(X, "V0_spending", "V0_success", b).astype(int)
        X["rf_cut"] = X.rf * X.cut
        X["rf_oth"] = X.rf * (1 - X.cut)
        X["n_oth"] = 1 - X.cut
        g = X.groupby(cluster).agg(rf_cut=("rf_cut", "sum"), n_cut=("cut", "sum"), rf_oth=("rf_oth", "sum"),
                                   n_oth=("n_oth", "sum")).reset_index()
        e, lo, hi = boot_ratio_diff(g, cluster, "rf_cut", "n_cut", "rf_oth", "n_oth")
        res[f"b_rule_fail_pct_cut_{bl}"] = 100 * g.rf_cut.sum() / max(g.n_cut.sum(), 1)
        res[f"b_rule_fail_pct_other_{bl}"] = 100 * g.rf_oth.sum() / max(g.n_oth.sum(), 1)
        res[f"b_diff_pp_{bl}"] = [e, lo, hi]
        res[f"b_ci_excludes_0_above_{bl}"] = bool(lo > 0)
    both = (X.V0_success == 1) & (X.owl_success == 1) & (X.owl_heirs > 0)
    gap = 100 * (X.V0_heirs / X.owl_heirs.where(X.owl_heirs > 0) - 1)
    hc = float(gap[both & (X.cut == 1)].median())
    ho = float(gap[both & (X.cut == 0)].median())
    res["b_heirs_gap_cut_pct"], res["b_heirs_gap_other_pct"] = hc, ho
    res["b_heirs_gap_cut_minus_other_pp"] = hc - ho
    b_fire = res["b_ci_excludes_0_above_0.1%"] or res["b_ci_excludes_0_above_b_m"] or (hc - ho < -1)
    res["b_fires"] = bool(b_fire)
    res["T1_fires"] = bool(res["a_fires"] and b_fire)
    return res


def trigger_t2(W, cells_v0):
    """T2 on V0, optimized plan (where VM4 runs), also shown for both plans."""
    out = {}
    for lab, plans in (("optimized", ["optimized"]), ("both", PLANS)):
        X = W[W.plan.isin(plans)]
        share = 100 * float((X.V0_pp_irmaa_tier_above_plan_years.fillna(0) >= 1).mean())
        usd_years = float((X.V0_pp_irmaa_tier_above_plan_usd.fillna(0) / X.target).sum() / len(X))
        c = cells_v0[cells_v0.plan.isin(plans)]
        out[lab] = {"paths": int(len(X)), "paths_with_tier_above_pct": share,
                    "usd_years_of_need_per_path": usd_years,
                    "path_years": int(c.ev_irmaa_tier_above_plan_py.sum()),
                    "usd_total": float(c.ev_irmaa_tier_above_plan_usd.sum()),
                    "fires": bool(share > 10 or usd_years > 0.02)}
    out["T2_fires"] = out["optimized"]["fires"]
    return out


def main():
    b_m = bm()
    bands = (("0.1%", 0.001), ("b_m", b_m))
    cells = load("cells")
    cells = cells[(cells.status == "ok") & (cells.bank == "mc100") & cells.scenario.isin(SCEN)]
    cm1 = cells[(cells.set == "m1") & (cells.variant == "V0")]
    csv_ = cells[(cells.set == "single_version") & (cells.variant == "V0")]
    cside = cells[(cells.set == "side_e1") & (cells.variant == "V0")]

    Wm = pd.read_parquet(os.path.join(DATA, "c_m1_paths.parquet"))
    Wm["record"] = Wm.case
    Ws = pd.read_parquet(os.path.join(DATA, "c_sv_paths.parquet"))
    Ws["record"] = Ws.case.str.replace("@single", "", regex=False)
    Wx = pd.read_parquet(os.path.join(DATA, "c_side_paths.parquet"))

    # ------------------------------------------------------------- triggers
    T = {}
    T["T1_married"] = trigger_t1(Wm, cm1, "record", b_m)
    T["T1_single_versions"] = trigger_t1(Ws, csv_, "record", b_m)
    T["T1_single52"] = trigger_t1(Wx, cside, "case", b_m)
    T["T2_married"] = trigger_t2(Wm, cm1)
    T["T2_single_versions"] = trigger_t2(Ws, csv_)
    T["T2_single52"] = trigger_t2(Wx, cside)
    T["T3"] = "Tier 2 only (VM2 household xmax); not evaluable in the pilot (no Tier 2 runs)"
    T["T4"] = "Tier 2 only (VM3 older spouse first); not evaluable in the pilot. Its inputs are shown for "\
              "reference: under M1 every rmd_over_cap path-year is p1's (tables/F_counters.csv)"
    T["T5"] = load_json("F_t5")
    T["T6"] = load_json("E_t6")
    with open(os.path.join(MARRIED, "checks", "out", "vm4_miss_rate.json")) as f:
        vm4 = json.load(f)
    T["VM4_guard_check"] = {k: vm4[k] for k in ("threshold", "married_m1", "single_52")}
    save_json(T, "G_triggers")

    # ------------------------------------------------------------- adoption on married M1
    bigm = big_wide(RECORDS, ["V0", "V6", "V7", "VM1", "VM4", "VM5"])
    A = {}
    trig = {"VM1": T["T1_married"]["T1_fires"], "VM4": T["T2_married"]["T2_fires"], "VM5": None,
            "V6": None, "V7": None}
    for v in ("VM1", "VM4", "VM5", "V6", "V7"):
        A[f"married:{v}"] = adoption(Wm, v, bands, "record", big=bigm[bigm[f"{v}_success"].notna()]
                                     if f"{v}_success" in bigm else None, trigger=trig[v], label="married M1")
    # single versions (for the married-or-general test, and as a reference)
    for v in ("VM1", "VM4", "VM5", "V6", "V7"):
        A[f"single_version:{v}"] = adoption(Ws, v, bands, "record", trigger=None, label="single versions")
    # single side grid (52 cases): VM1, VM4, VM5 ("general" judgement)
    bigx = big_wide(sorted(Wx.case.unique()), ["V0", "VM1", "VM4", "VM5"])
    trig_x = {"VM1": T["T1_single52"]["T1_fires"], "VM4": T["T2_single52"]["T2_fires"], "VM5": None}
    for v in ("VM1", "VM4", "VM5"):
        A[f"single52:{v}"] = adoption(Wx, v, bands, "case", big=bigx[bigx[f"{v}_success"].notna()],
                                      trigger=trig_x[v], label="single 52 (broad)")
    # VS1 on S2 (10 scenarios, both plans) and on S2-60 / S1 (base scenario)
    S2cases = [r + "@S2" for r in RECORDS]
    cols = ["success", "spending", "heirs", "pp_roth_while_pretax_left_years", "pp_roth_while_pretax_left_usd"]
    W2 = paths_wide(S2cases, ("V0", "VS1", "V7"), cols)
    W2["record"] = W2.case.str.split("@").str[0]
    big2 = big_wide(S2cases, ["V0", "VS1", "V7"])
    T5f = T["T5"]["T5_fires"]
    A["S2:VS1"] = adoption(W2, "VS1", bands, "record", big=big2, trigger=T5f, label="S2")
    A["S2:V7"] = adoption(W2, "V7", bands, "record", big=big2, trigger=None, label="S2")
    for arm in ("S2-60", "S1"):
        Wa = paths_wide([r + "@" + arm for r in RECORDS], ("V0", "VS1"), cols, scen=["base"])
        Wa["record"] = Wa.case.str.split("@").str[0]
        A[f"{arm}:VS1"] = adoption(Wa, "VS1", bands, "record", trigger=T5f, label=arm)
    # VS1 heirs and conversions on S2 (does it do anything?)
    # (final report) also on the paths both fund, the definition item 4 uses
    bf2 = (W2.VS1_success == 1) & (W2.V0_success == 1)
    vs1 = {"paths_heirs_differ_gt_1usd": int(((W2.VS1_heirs - W2.V0_heirs).abs() > 1).sum()),
           "paths_success_differ": int((W2.VS1_success != W2.V0_success).sum()),
           "median_heirs_change_pct_all_paths": float(100 * (W2.VS1_heirs.median() / W2.V0_heirs.median() - 1)),
           "both_fund_paths": int(bf2.sum()),
           "median_heirs_change_pct_both_fund": float(100 * (W2.VS1_heirs[bf2].median() / W2.V0_heirs[bf2].median()
                                                             - 1)),
           "median_per_path_heirs_change_pct_both_fund": float(
               (100 * (W2.VS1_heirs[bf2] / W2.V0_heirs[bf2].where(W2.V0_heirs[bf2] > 0) - 1)).median())}
    save_json(vs1, "G_vs1_effect")

    # (final report) where VM4's guard acts: path-level counters (VM4, optimized, mc100, 10 scenarios) and the
    # year-level overlap of 'undone' with guard-cut years from checks/out/vm4_overlap.json (an instrumented
    # re-run of the same cells, checked equal to the grid's counters)
    pv = load("paths_mc100", columns=["case", "plan", "scenario", "variant", "path", "pp_irmaa_guard_cut_years",
                                      "pp_irmaa_guard_undone_years", "pp_irmaa_guard_short_years",
                                      "pp_irmaa_guard_missed_years", "pp_irmaa_tier_above_plan_years"])
    pv = pv[(pv.plan == "optimized") & pv.scenario.isin(SCEN) & pv.variant.isin(["V0", "VM4"])]
    with open(os.path.join(MARRIED, "checks", "out", "vm4_overlap.json")) as f:
        ov = json.load(f)["sets"]
    vrows = []
    for lab, setk, cases_ in (("married M1", "m1", RECORDS),
                              ("single versions", "single_version", [r + "@single" for r in RECORDS]),
                              ("single 52 (broad)", "side_vm", sorted(Wx.case.unique()))):
        X = pv[pv.case.isin(set(cases_))]
        g4 = X[X.variant == "VM4"]
        g0 = X[X.variant == "V0"]
        nocut = g4.pp_irmaa_guard_cut_years.fillna(0) == 0
        o = ov.get(setk, {})
        vrows.append({
            "set": lab, "paths": int(len(g4)),
            "above_plan_py_V0": int(g0.pp_irmaa_tier_above_plan_years.fillna(0).sum()),
            "above_plan_py_VM4": int(g4.pp_irmaa_tier_above_plan_years.fillna(0).sum()),
            "cut_py": int(g4.pp_irmaa_guard_cut_years.fillna(0).sum()),
            "missed_py": int(g4.pp_irmaa_guard_missed_years.fillna(0).sum()),
            "short_py": int(g4.pp_irmaa_guard_short_years.fillna(0).sum()),
            "undone_py": int(g4.pp_irmaa_guard_undone_years.fillna(0).sum()),
            "paths_with_cut": int((~nocut).sum()),
            "undone_py_on_paths_without_cut": int(g4.loc[nocut, "pp_irmaa_guard_undone_years"].fillna(0).sum()),
            "above_plan_py_VM4_on_paths_without_cut": int(g4.loc[nocut, "pp_irmaa_tier_above_plan_years"]
                                                         .fillna(0).sum()),
            "year_level_undone_and_cut_py": o.get("undone_and_cut"),
            "year_level_short_and_cut_py": o.get("short_and_cut"),
            "year_level_undone_with_conversion_py": o.get("undone_with_conversion"),
            "year_level_check_matches_grid": o.get("matches_grid")})
    VM = pd.DataFrame(vrows)
    VM["miss_rate_pct"] = 100 * VM.missed_py / VM.cut_py.where(VM.cut_py > 0)
    VM["cut_pct_of_above_plan_V0"] = 100 * VM.cut_py / VM.above_plan_py_V0
    save(VM, "G_vm4_mechanism")

    rows = [r for a in A.values() for r in flat(a)]
    R = pd.DataFrame(rows)
    save(R, "G_adoption")
    save_json(A, "G_adoption")

    # ------------------------------------------------------------- married or general
    mg = []
    for v in ("VM1", "VM4", "VM5", "V6", "V7"):
        for bl, b in bands:
            per = []
            for side, W in (("m", Wm), ("s", Ws)):
                X = W[W[f"{v}_success"].notna()]
                d = rule_fail(X, f"{v}_spending", f"{v}_success", b).astype(int) - \
                    rule_fail(X, "V0_spending", "V0_success", b).astype(int)
                g = pd.DataFrame({"record": X.record.to_numpy(), f"d_{side}": d, f"n_{side}": 1}).groupby("record").sum()
                per.append(g)
            g = per[0].join(per[1], how="inner")
            assert (g.n_m == g.n_s).all()
            (e, lo, hi), = cluster_boot_fast((g.d_m - g.d_s).to_numpy()[:, None], g.n_m.to_numpy())
            mg.append({"variant": v, "band": bl, "married_change_per100": 100 * g.d_m.sum() / g.n_m.sum(),
                       "single_version_change_per100": 100 * g.d_s.sum() / g.n_s.sum(),
                       "married_minus_single_per100": e, "lo": lo, "hi": hi,
                       "ci_excludes_0": bool(lo > 0 or hi < 0),
                       "verdict": verdict_mg(lo, hi)})
    MG = pd.DataFrame(mg)
    save(MG, "G_married_or_general")

    # ------------------------------------------------------------- V6/V7 for couples: the cost of Roth last
    big10 = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success"])
    big10 = big10[big10.case.isin(RECORDS) & big10.variant.isin(["V0", "V6", "V7", "VM5"]) & big10.scenario.isin(SCEN)]
    scen_of = big10.groupby("variant").scenario.unique()
    rl = []
    for setlab, W in (("married M1", Wm), ("single versions", Ws)):
        for v in ("V6", "V7", "VM5"):
            X = W[W[f"{v}_success"].notna()]
            r = {"set": setlab, "variant": v, "paths": len(X),
                 "fail_pct_V0": 100 * (X.V0_success == 0).mean(), "fail_pct_var": 100 * (X[f"{v}_success"] == 0).mean()}
            # (final report) relative figures: Owl's failure rate on the same paths and the share of V0's gap to Owl
            # the variant closes
            r["fail_pct_owl"] = 100 * (X.owl_success == 0).mean()
            gap0 = r["fail_pct_V0"] - r["fail_pct_owl"]
            r["share_of_V0_gap_to_owl_closed_pct"] = 100 * (r["fail_pct_V0"] - r["fail_pct_var"]) / gap0 if gap0 \
                else np.nan
            for bl, b in bands:
                r[f"rule_V0_{bl}"] = int(rule_fail(X, "V0_spending", "V0_success", b).sum())
                r[f"rule_var_{bl}"] = int(rule_fail(X, f"{v}_spending", f"{v}_success", b).sum())
                r[f"roth_last_cost_per100_{bl}"] = 100 * (r[f"rule_V0_{bl}"] - r[f"rule_var_{bl}"]) / len(X)
                r[f"rule_reduction_pct_{bl}"] = 100 * (r[f"rule_V0_{bl}"] - r[f"rule_var_{bl}"]) / r[f"rule_V0_{bl}"] \
                    if r[f"rule_V0_{bl}"] else np.nan
            rw = X[f"{v}_pp_roth_while_pretax_left_years"].fillna(0)
            r["roth_while_pretax_left_paths_pct"] = 100 * (rw > 0).mean()
            r["roth_while_pretax_left_path_years"] = int(rw.sum())
            r["roth_while_pretax_left_usd_per_path_years_need"] = float(
                (X[f"{v}_pp_roth_while_pretax_left_usd"].fillna(0) / X.target).mean())
            h, hy, nb = heirs_change(X, v)
            r["heirs_median_change_pct"], r["heirs_per_path_median_change_years"] = h, hy
            if setlab == "married M1":
                sc = set(scen_of[v])
                bb = big10[big10.scenario.isin(sc)]
                r["scenarios_1000"] = len(sc)
                r["fail1000_pct_V0"] = float(100 * (bb[bb.variant == "V0"].success == 0).mean())
                r["fail1000_pct_var"] = float(100 * (bb[bb.variant == v].success == 0).mean())
            rl.append(r)
    RL = pd.DataFrame(rl)
    save(RL, "G_roth_last_cost")

    # ------------------------------------------------------------- markdown
    def brief(key):
        a = A[key]
        s = []
        for bl in ("0.1%", "b_m"):
            d = a["bands"][bl]
            red = f"{d['reduction_pct']:.1f}%" if d["reduction_pct"] is not None else "n/a"
            s.append(f"{bl}: V0 {d['V0_rule_failures']} -> {d['var_rule_failures']}, r={d['r']}, k={d['k']}, "
                     f"p={d['p']:.3g}, reduction {red}, change/100 {d['change_per100']:+.3f} "
                     f"[{d['ci_lo']:+.3f}, {d['ci_hi']:+.3f}], item 2 {'ok' if d['item2_ok'] else 'fails'}")
        s.append(f"trigger fired: {a['trigger_fired']}; cells >2 pts worse: {a['cells_worse_gt2']} "
                 f"(worst {a['worst_cell_pp']:+.2f}); heirs median change {a['heirs_median_change_pct']:+.3f}%; "
                 f"direction (1,000 paths): {a.get('dir_fail_pct_base_1000', float('nan')):.2f}% -> "
                 f"{a.get('dir_fail_pct_var_1000', float('nan')):.2f}% ok={a['item5_direction_ok']}; "
                 f"roth_while_pretax_left path-years {a['roth_while_pretax_left_path_years']}; "
                 f"adopt: {a['adopt']}")
        return f"- **{key}** ({a['paths']} paths): " + "; ".join(s)

    out = ["## G. Triggers and the adoption rule", "",
           "Triggers (tables/G_triggers.json):", "",
           f"- T1 married: {json.dumps(T['T1_married'], default=str)}",
           f"- T1 single versions: {json.dumps(T['T1_single_versions'], default=str)}",
           f"- T1 single 52: {json.dumps(T['T1_single52'], default=str)}",
           f"- T2 married: {json.dumps(T['T2_married'])}",
           f"- T2 single versions: {json.dumps(T['T2_single_versions'])}",
           f"- T2 single 52: {json.dumps(T['T2_single52'])}",
           f"- T5: fires={T['T5']['T5_fires']}; T6: fires={T['T6']['T6_fires']}", "",
           "Adoption (tables/G_adoption.csv, G_adoption.json):", ""]
    out += [brief(k) for k in A]
    out += ["", f"VS1 effect on S2 (tables/G_vs1_effect.json): {vs1}", "",
            "Where VM4's guard acts (tables/G_vm4_mechanism.csv; year-level overlap from checks/out/vm4_overlap.json):",
            "", md(VM), "",
            "Married or general (tables/G_married_or_general.csv):", "", md(MG), "",
            "V6, V7 and VM5 against V0: the cost of Roth last (tables/G_roth_last_cost.csv):", "", md(RL), ""]
    write_md("G", "\n".join(out))


if __name__ == "__main__":
    main()
