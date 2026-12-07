"""(full married grid) G. Triggers T1, T2, T5, T6 with their numbers (T3 and T4 are Tier 2: tables_full/T2), and the
adoption rule (design D.3) for every Tier 1 candidate on all the married data, the single versions and the single
side grid (52 broad single cases), at the 0.1% band and at b_m; the married-or-general test; V6 and V7 against V0
for couples and singles, with the cost of keeping Roth last, relative and per 100 paths; where VM4's IRMAA guard acts
(G_vm4_mechanism, with the year-level overlap of checks/out/vm4_overlap.json, pilot and full sets).

The adoption items, the triggers and their helpers are g_adoption.py's (the pilot's), unchanged:
  1 the variant's trigger fired on V0 (VM5 has none; V6, V7 are reported, never adopted);
  2 paired gain: r > k, exact two-sided binomial p < 0.05, and at least 25% fewer rule failures than V0, with a
    record-cluster bootstrap 95% CI of the change per 100 paths;
  3 no cell (record x plan x scenario) more than 2 points worse than V0;
  4 on paths both fund, median heirs change no lower than -0.5%;
  5 direction on the 1,000-path base-scenario cells;
  6 roth_while_pretax_left = 0.
Married or general: (married change per 100 paths) - (single-version change), paired by record (32 records),
record-cluster 95% CI; a married refinement only if the CI excludes 0.
Per spec: items 2-6 of every candidate on each married spec's records (the pooled trigger stated beside it).

Full scope only (MARRIED_ANALYSIS_SCOPE=full). Reads data_full/ and tables_full/ (B_bm.json, F_t5.json, E_t6.json),
checks/out/vm4_overlap.json and vm4_miss_rate.json. Writes tables_full/G_*.csv, G_*.json and G.md.
"""

import json
import os

import numpy as np
import pandas as pd

from common import DATA, FULL, MARRIED, PLANS, RECORDS, SCEN, SPEC_ORDER, bm, cluster_boot_fast, load, load_json, \
    md, paths_wide, rule_fail, save, save_json, spec_of, write_md
from g_adoption import adoption, big_wide, flat, heirs_change, trigger_t1, trigger_t2, verdict_mg

assert FULL, "g_full.py is the full-scope section G (set MARRIED_ANALYSIS_SCOPE=full)"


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
    Wm["spec"] = Wm.case.map(spec_of)
    Ws = pd.read_parquet(os.path.join(DATA, "c_sv_paths.parquet"))
    Ws["record"] = Ws.case.str.replace("@single", "", regex=False)
    Ws["spec"] = Ws.record.map(spec_of)
    Wx = pd.read_parquet(os.path.join(DATA, "c_side_paths.parquet"))
    specs = [s for s in SPEC_ORDER if s in set(Wm.spec)]

    # ------------------------------------------------------------- triggers
    T = {"T1_married": trigger_t1(Wm, cm1, "record", b_m),
         "T1_single_versions": trigger_t1(Ws, csv_, "record", b_m),
         "T1_single52": trigger_t1(Wx, cside, "case", b_m),
         "T2_married": trigger_t2(Wm, cm1), "T2_single_versions": trigger_t2(Ws, csv_),
         "T2_single52": trigger_t2(Wx, cside)}
    t_spec = []
    cm1s = cm1.assign(spec=cm1.case.map(spec_of))
    for s in specs:
        t1 = trigger_t1(Wm[Wm.spec == s], cm1s[cm1s.spec == s], "record", b_m)
        t2 = trigger_t2(Wm[Wm.spec == s], cm1s[cm1s.spec == s])
        t_spec.append({"spec": s, "T1_a_pct": t1["a_pct"], "T1_a_fires": t1["a_fires"],
                       "T1_b_diff_pp_0.1%": t1["b_diff_pp_0.1%"][0], "T1_b_lo_0.1%": t1["b_diff_pp_0.1%"][1],
                       "T1_b_hi_0.1%": t1["b_diff_pp_0.1%"][2], "T1_b_heirs_cut_minus_other_pp":
                       t1["b_heirs_gap_cut_minus_other_pp"], "T1_b_fires": t1["b_fires"], "T1_fires": t1["T1_fires"],
                       "T2_paths_with_tier_above_pct_opt": t2["optimized"]["paths_with_tier_above_pct"],
                       "T2_usd_years_per_path_opt": t2["optimized"]["usd_years_of_need_per_path"],
                       "T2_fires": t2["T2_fires"]})
    TS = pd.DataFrame(t_spec)
    save(TS, "G_triggers_by_spec")
    T["T3"] = "Tier 2 (VM2 household xmax): tables_full/T2/T2_summary.json"
    T["T4"] = "Tier 2 (VM3 older spouse first): tables_full/T2/T2_summary.json"
    T["T5"] = load_json("F_t5")
    T["T6"] = load_json("E_t6")
    with open(os.path.join(MARRIED, "checks", "out", "vm4_miss_rate.json")) as f:
        vm4 = json.load(f)
    T["VM4_guard_check_pilot"] = {k: vm4[k] for k in ("threshold", "married_m1", "single_52")}
    save_json(T, "G_triggers")

    # ------------------------------------------------------------- adoption
    A = {}
    bigm = big_wide(RECORDS, ["V0", "V6", "V7", "VM1", "VM4", "VM5"])
    trig = {"VM1": T["T1_married"]["T1_fires"], "VM4": T["T2_married"]["T2_fires"], "VM5": None, "V6": None,
            "V7": None}
    for v in ("VM1", "VM4", "VM5", "V6", "V7"):
        bb = bigm[bigm[f"{v}_success"].notna()] if f"{v}_success" in bigm else None
        A[f"married:{v}"] = adoption(Wm, v, bands, "record", big=bb, trigger=trig[v], label="married M1 (70)")
    for v in ("VM1", "VM4", "VM5", "V6", "V7"):
        A[f"single_version:{v}"] = adoption(Ws, v, bands, "record", trigger=None, label="single versions (32)")
    bigx = big_wide(sorted(Wx.case.unique()), ["V0", "VM1", "VM4", "VM5"])
    trig_x = {"VM1": T["T1_single52"]["T1_fires"], "VM4": T["T2_single52"]["T2_fires"], "VM5": None}
    for v in ("VM1", "VM4", "VM5"):
        A[f"single52:{v}"] = adoption(Wx, v, bands, "case", big=bigx[bigx[f"{v}_success"].notna()],
                                      trigger=trig_x[v], label="single 52 (broad)")
    # VS1 (and V7) on the survivor arms
    cols = ["success", "spending", "heirs", "pp_roth_while_pretax_left_years", "pp_roth_while_pretax_left_usd"]
    S2cases = [r + "@S2" for r in RECORDS]
    W2 = paths_wide(S2cases, ("V0", "VS1", "V7"), cols)
    W2["record"] = W2.case.str.split("@").str[0]
    W2["spec"] = W2.record.map(spec_of)
    W2f = W2[W2.spec.isin(["IV-1", "BU-4"])]
    W2b = W2[W2.scenario == "base"]
    big2 = big_wide(S2cases, ["V0", "VS1", "V7"])
    T5f = T["T5"]["T5_fires"]
    A["S2 (IV-1, BU-4; 10 scen):VS1"] = adoption(W2f, "VS1", bands, "record", big=big2, trigger=T5f,
                                                 label="S2 IV-1, BU-4, 10 scenarios")
    A["S2 (all; base):VS1"] = adoption(W2b, "VS1", bands, "record", big=big2, trigger=T5f, label="S2 all, base")
    A["S2 (IV-1, BU-4; 10 scen):V7"] = adoption(W2f, "V7", bands, "record", big=big2, trigger=None,
                                                label="S2 IV-1, BU-4, 10 scenarios")
    arm_frames = {"S2 (IV-1, BU-4: 10 scenarios; other records: base scenario)": W2}
    for arm in ("S2-60", "S1"):
        Wa = paths_wide([r + "@" + arm for r in RECORDS], ("V0", "VS1", "V7"), cols, scen=["base"])
        Wa["record"] = Wa.case.str.split("@").str[0]
        A[f"{arm} (all; base):VS1"] = adoption(Wa, "VS1", bands, "record", trigger=T5f, label=f"{arm} all, base")
        arm_frames[f"{arm} (all records; base scenario)"] = Wa

    def vs1_effect(W):
        """VS1 against V0 per path: success and heirs differences; on the paths both fund, the change in the median
        heirs (median of VS1 over median of V0) and the per-path median change (each path's VS1 heirs over its V0
        heirs), the latter also on the paths whose heirs differ by more than $1."""
        bf = (W.VS1_success == 1) & (W.V0_success == 1)
        dh = (W.VS1_heirs - W.V0_heirs).abs() > 1
        pp = 100 * (W.VS1_heirs[bf] / W.V0_heirs[bf] - 1)
        return {"paths": int(len(W)), "paths_success_differ": int((W.VS1_success != W.V0_success).sum()),
                "paths_heirs_differ_gt_1usd": int(dh.sum()), "both_fund_paths": int(bf.sum()),
                "both_fund_paths_heirs_equal": int((W.VS1_heirs[bf] == W.V0_heirs[bf]).sum()),
                "change_of_median_heirs_pct_both_fund": float(100 * (W.VS1_heirs[bf].median()
                                                                     / W.V0_heirs[bf].median() - 1)),
                "per_path_median_change_pct_both_fund": float(pp.median()),
                "per_path_median_change_pct_both_fund_heirs_differ": float(pp[dh[bf]].median()) if dh[bf].any()
                else 0.0,
                "change_of_median_heirs_pct_all_paths": float(100 * (W.VS1_heirs.median() / W.V0_heirs.median() - 1))}

    vs1 = {k: vs1_effect(W) for k, W in arm_frames.items()}
    vs1["note"] = ("change_of_median_heirs is the median of VS1's heirs over the median of V0's; per_path_median_change "
                   "is the median of each path's VS1 heirs over its V0 heirs")
    save_json(vs1, "G_vs1_effect")
    rows = [r for a in A.values() for r in flat(a)]
    R = pd.DataFrame(rows)
    save(R, "G_adoption")
    save_json(A, "G_adoption")

    # per spec: items 2-6 of each candidate on the spec's married records
    ps = []
    for s in specs:
        Wsp = Wm[Wm.spec == s]
        bsp = bigm[bigm.case.map(spec_of) == s]
        for v in ("VM1", "VM4", "VM5", "V6", "V7"):
            a = adoption(Wsp, v, bands, "record", big=bsp[bsp[f"{v}_success"].notna()], trigger=trig[v],
                         label=f"married {s}")
            for r in flat(a):
                r["spec"] = s
                ps.append(r)
    PS = pd.DataFrame(ps)
    save(PS, "G_adoption_by_spec")

    # ------------------------------------------------------------- VM4: where the guard acts
    pv = load("paths_mc100", columns=["case", "plan", "scenario", "variant", "path", "pp_irmaa_guard_cut_years",
                                      "pp_irmaa_guard_undone_years", "pp_irmaa_guard_short_years",
                                      "pp_irmaa_guard_missed_years", "pp_irmaa_tier_above_plan_years"])
    pv = pv[(pv.plan == "optimized") & pv.scenario.isin(SCEN) & pv.variant.isin(["V0", "VM4"])]
    with open(os.path.join(MARRIED, "checks", "out", "vm4_overlap.json")) as f:
        ov = json.load(f)["sets"]

    def ov_sum(keys):
        have = [ov[k] for k in keys if k in ov]
        if len(have) != len(keys):
            return {}
        out = {k: sum(h[k] for h in have) for k in ("undone_and_cut", "short_and_cut", "undone_with_conversion")}
        out["matches_grid"] = all(h["matches_grid"] for h in have)
        return out

    vrows = []
    sets_ = [("married M1 (70)", RECORDS, ov_sum(["m1", "full_m1"])),
             ("married BU-4", [r for r in RECORDS if spec_of(r) == "BU-4"], {}),
             ("married, other specs", [r for r in RECORDS if spec_of(r) != "BU-4"], {}),
             ("single versions (32)", sorted(Ws.case.unique()), ov_sum(["single_version", "full_single_version"])),
             ("single versions BU-4", [c for c in Ws.case.unique() if spec_of(c) == "BU-4"], {}),
             ("single 52 (broad)", sorted(Wx.case.unique()), ov_sum(["side_vm"]))]
    for lab, cases_, o in sets_:
        X = pv[pv.case.isin(set(cases_))]
        g4, g0 = X[X.variant == "VM4"], X[X.variant == "V0"]
        nocut = g4.pp_irmaa_guard_cut_years.fillna(0) == 0
        vrows.append({"set": lab, "cases": len(set(cases_)), "paths": int(len(g4)),
                      "above_plan_py_V0": int(g0.pp_irmaa_tier_above_plan_years.fillna(0).sum()),
                      "above_plan_py_VM4": int(g4.pp_irmaa_tier_above_plan_years.fillna(0).sum()),
                      "cut_py": int(g4.pp_irmaa_guard_cut_years.fillna(0).sum()),
                      "missed_py": int(g4.pp_irmaa_guard_missed_years.fillna(0).sum()),
                      "short_py": int(g4.pp_irmaa_guard_short_years.fillna(0).sum()),
                      "undone_py": int(g4.pp_irmaa_guard_undone_years.fillna(0).sum()),
                      "paths_with_cut": int((~nocut).sum()),
                      "undone_py_on_paths_without_cut": int(g4.loc[nocut, "pp_irmaa_guard_undone_years"].fillna(0)
                                                            .sum()),
                      "year_level_undone_and_cut_py": o.get("undone_and_cut"),
                      "year_level_short_and_cut_py": o.get("short_and_cut"),
                      "year_level_undone_with_conversion_py": o.get("undone_with_conversion"),
                      "year_level_check_matches_grid": o.get("matches_grid")})
    VM = pd.DataFrame(vrows)
    VM["miss_rate_pct"] = 100 * VM.missed_py / VM.cut_py.where(VM.cut_py > 0)
    VM["cut_pct_of_above_plan_V0"] = 100 * VM.cut_py / VM.above_plan_py_V0.where(VM.above_plan_py_V0 > 0)
    VM["undone_in_cut_years_pct_of_undone"] = 100 * VM.year_level_undone_and_cut_py / VM.undone_py.where(VM.undone_py > 0)
    save(VM, "G_vm4_mechanism")

    # ------------------------------------------------------------- married or general (32 paired records)
    # design D.3: a married refinement only if its married effect beats its effect on the single versions, i.e. the
    # married-minus-single change in rule failures is below 0 with a CI excluding 0 (hi < 0). A CI above 0 means the
    # married effect is smaller: a general change (judged on the singles), labelled as such.
    mg = []
    for v in ("VM1", "VM4", "VM5", "V6", "V7"):
        for bl, b in bands:
            per = []
            for side, W in (("m", Wm[Wm.record.isin(set(Ws.record))]), ("s", Ws)):
                X = W[W[f"{v}_success"].notna()]
                d = rule_fail(X, f"{v}_spending", f"{v}_success", b).astype(int) - \
                    rule_fail(X, "V0_spending", "V0_success", b).astype(int)
                g = pd.DataFrame({"record": X.record.to_numpy(), f"d_{side}": d, f"n_{side}": 1}).groupby("record").sum()
                per.append(g)
            g = per[0].join(per[1], how="inner")
            assert (g.n_m == g.n_s).all()
            (e, lo, hi), = cluster_boot_fast((g.d_m - g.d_s).to_numpy()[:, None], g.n_m.to_numpy())
            mg.append({"variant": v, "band": bl, "records": len(g),
                       "married_change_per100": 100 * g.d_m.sum() / g.n_m.sum(),
                       "single_version_change_per100": 100 * g.d_s.sum() / g.n_s.sum(),
                       "married_minus_single_per100": e, "lo": lo, "hi": hi, "ci_excludes_0": bool(lo > 0 or hi < 0),
                       "verdict": verdict_mg(lo, hi)})
    MG = pd.DataFrame(mg)
    save(MG, "G_married_or_general")

    # ------------------------------------------------------------- V6 / V7: the cost of Roth last
    big10 = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success"])
    big10 = big10[big10.case.isin(RECORDS) & big10.variant.isin(["V0", "V6", "V7", "VM5"]) & big10.scenario.isin(SCEN)]
    scen_of = big10.groupby("variant").scenario.unique()
    rl = []
    groups = [("married M1 (70)", "all", Wm), ("single versions (32)", "all", Ws)] + \
             [("married M1", s, Wm[Wm.spec == s]) for s in specs]
    for setlab, spec, W in groups:
        for v in ("V6", "V7", "VM5"):
            X = W[W[f"{v}_success"].notna()]
            r = {"set": setlab, "spec": spec, "variant": v, "paths": len(X),
                 "fail_pct_V0": 100 * (X.V0_success == 0).mean(), "fail_pct_var": 100 * (X[f"{v}_success"] == 0).mean(),
                 "fail_pct_owl": 100 * (X.owl_success == 0).mean()}
            gap0 = r["fail_pct_V0"] - r["fail_pct_owl"]
            r["share_of_V0_gap_to_owl_closed_pct"] = 100 * (r["fail_pct_V0"] - r["fail_pct_var"]) / gap0 if gap0 \
                else np.nan
            r["fail_per100_saved"] = r["fail_pct_V0"] - r["fail_pct_var"]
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
            if setlab.startswith("married"):
                sc = set(scen_of[v])
                bb = big10[big10.scenario.isin(sc) & big10.case.isin(set(X.case))]
                r["scenarios_1000"] = len(sc)
                r["fail1000_pct_V0"] = float(100 * (bb[bb.variant == "V0"].success == 0).mean())
                r["fail1000_pct_var"] = float(100 * (bb[bb.variant == v].success == 0).mean())
                r["fail1000_per100_saved"] = r["fail1000_pct_V0"] - r["fail1000_pct_var"]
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
                 f"roth_while_pretax_left path-years {a['roth_while_pretax_left_path_years']}; adopt: {a['adopt']}")
        return f"- **{key}** ({a['paths']} paths): " + "; ".join(s)

    psw = PS[["spec", "variant", "band", "paths", "V0_rule_failures", "var_rule_failures", "r", "k", "p",
              "reduction_pct", "change_per100", "ci_lo", "ci_hi", "item2_ok", "cells_worse_gt2",
              "heirs_median_change_pct", "item5_direction_ok", "item6_roth_last_ok", "adopt"]]
    out = ["## G. Triggers and the adoption rule (full married grid)", "",
           "Triggers (tables_full/G_triggers.json):", "",
           f"- T1 married: {json.dumps(T['T1_married'], default=str)}",
           f"- T1 single versions: {json.dumps(T['T1_single_versions'], default=str)}",
           f"- T1 single 52: {json.dumps(T['T1_single52'], default=str)}",
           f"- T2 married: {json.dumps(T['T2_married'])}",
           f"- T2 single versions: {json.dumps(T['T2_single_versions'])}",
           f"- T2 single 52: {json.dumps(T['T2_single52'])}",
           f"- T5: fires={T['T5']['T5_fires']}; T6: fires={T['T6']['T6_fires']}", "",
           "By spec (tables_full/G_triggers_by_spec.csv):", "", md(TS), "",
           "Adoption (tables_full/G_adoption.csv, G_adoption.json):", ""]
    out += [brief(k) for k in A]
    out += ["", "By spec, married (tables_full/G_adoption_by_spec.csv):", "", md(psw), "",
            f"VS1 effect on S2 (tables_full/G_vs1_effect.json): {vs1}", "",
            "Where VM4's guard acts (tables_full/G_vm4_mechanism.csv; year-level overlap from "
            "checks/out/vm4_overlap.json):", "", md(VM), "",
            "Married or general (tables_full/G_married_or_general.csv):", "", md(MG), "",
            "V6, V7 and VM5 against V0: the cost of Roth last (tables_full/G_roth_last_cost.csv):", "", md(RL), ""]
    write_md("G", "\n".join(out))


if __name__ == "__main__":
    main()
