"""F. Survivor arms on IV-1 r0-r7: S2 in full (p1 dies at 85, chi 100%, $1 pre-tax token on p2; V0, V7, VS1 on
100 paths x 10 scenarios x 2 plans, with Owl F03), S2-60 (chi 60%), S1 (p2 dies at 85) and xmax 167 (household
conversion cap $167k; optimized plan) on the base scenario.

- failure rates against Owl F03, by arm, variant, plan (and scenario for S2);
- classes market / tie / rule at the bands and b_m; "rule funds, Owl fails" with retainer breaches;
- first failing year relative to the first survivor year n_d (n_d = the first plan year after the death);
- rmd_over_cap by plan year around n_d (cell counters by_year: paths with the event in year n), S2 against M1 on the
  same record, plan and scenario (M1 has no death);
- trigger T5: S2 V0 rule failures with first failing year in [n_d - 1, n_d + 3] more than twice as frequent per year
  as in the other years, or rmd_over_cap by year jumping after n_d (operational test here: the path share in
  [n_d, n_d + 3] more than twice the share in [n_d - 4, n_d - 1]; the S2-minus-M1 change is shown beside it);
- death_transfer and survivor_rmd_unmodeled counters;
- each arm's base-scenario results against M1's on the same record (paired paths).
Writes tables/F_*.csv, F_t5.json and F.md. The adoption test of VS1 is in g_adoption.py.
"""

import json
import os

import numpy as np
import pandas as pd

from common import DATA, MARRIED, PLANS, RECORDS, SCEN, bands_with_bm, bm, bname, classify, load, md, paths_wide, rule_fail, \
    rule_funds_owl_fails, save, save_json, scen_sort, write_md

ARMS = {"S2": "@S2", "S2-60": "@S2-60", "S1": "@S1", "xmax167": "@xmax167"}
COLS = ["success", "spending", "heirs", "first_fail_year", "first_fail_age", "first_fail_age_p2",
        "pp_roth_retainer_breach_years", "pp_roth_while_pretax_left_years", "pp_rmd_over_cap_years",
        "pp_rmd_over_cap_p1_years", "pp_rmd_over_cap_p2_years", "pp_death_transfer_years",
        "pp_survivor_rmd_unmodeled_years", "pp_survivor_rmd_unmodeled_usd", "pp_income_cap_binding_years"]
VARS = ("V0", "V7", "VS1")
WINDOW = (-1, 3)


def arm_frame(arm):
    cases = [r + ARMS[arm] for r in RECORDS]
    scen = SCEN if arm == "S2" else ["base"]
    plans = ["optimized"] if arm == "xmax167" else PLANS
    vars_ = ("V0", "V7") if arm == "xmax167" else VARS
    W = paths_wide(cases, vars_, COLS, scen=scen, plans=plans)
    assert W.owl_spending.notna().all(), arm
    W["arm"] = arm
    W["record"] = W.case.str.split("@").str[0]
    return W, vars_


def rates(W, vars_, keys):
    rows = []
    if not keys:
        W = W.assign(_all=1)
        keys = ["_all"]
    for v in vars_:
        X = W[W[f"{v}_success"].notna()]
        g = X.groupby(keys).agg(paths=("path", "size"),
                                fail=(f"{v}_success", lambda s: int((s == 0).sum())),
                                owl_fail=("owl_success", lambda s: int((s == 0).sum()))).reset_index()
        g["variant"] = v
        rows.append(g.drop(columns=["_all"], errors="ignore"))
    g = pd.concat(rows, ignore_index=True)
    g["fail_pct"] = 100 * g.fail / g.paths
    g["owl_fail_pct"] = 100 * g.owl_fail / g.paths
    g["gap_pp"] = g.fail_pct - g.owl_fail_pct
    return g


def classes(W, vars_, keys=()):
    rows = []
    for v in vars_:
        X = W[W[f"{v}_success"].notna()]
        for b in bands_with_bm():
            c = classify(X, f"{v}_spending", f"{v}_success", b)
            rf = rule_funds_owl_fails(X, f"{v}_success", b)
            br = (X[f"{v}_pp_roth_retainer_breach_years"].fillna(0) > 0).to_numpy()
            d = pd.DataFrame({"cls": c, "rfof": rf, "rfofb": rf & br})
            for k in keys:
                d[k] = X[k].to_numpy()
            grp = d.groupby(list(keys)) if keys else [((), d)]
            for key, g in grp:
                key = key if isinstance(key, tuple) else (key,)
                r = dict(zip(keys, key, strict=True))
                r.update(variant=v, band=bname(b), band_value=b, is_bm=abs(b - bm()) < 1e-12, paths=len(g),
                         fails=int((g.cls != "").sum()), market=int((g.cls == "market").sum()),
                         tie=int((g.cls == "tie").sum()), rule=int((g.cls == "rule").sum()),
                         rule_funds_owl_fails=int(g.rfof.sum()), rfof_with_retainer_breach=int(g.rfofb.sum()))
                rows.append(r)
    out = pd.DataFrame(rows)
    out["rule_per100"] = 100 * out.rule / out.paths
    return out


def main():
    b_m = bm()
    frames, allv = {}, {}
    for arm in ARMS:
        frames[arm], allv[arm] = arm_frame(arm)
    M1 = pd.read_parquet(os.path.join(DATA, "c_m1_paths.parquet"))

    # 1. failure rates
    rows = []
    for arm, W in frames.items():
        g = rates(W, allv[arm], ["plan"])
        gb = rates(W, allv[arm], []).assign(plan="both") if len(W.plan.unique()) > 1 else None
        for x in (g, gb):
            if x is not None:
                rows.append(x.assign(arm=arm))
    # M1 base scenario for the same records, for the S2-60 / S1 / xmax167 comparison
    Mb = M1[M1.scenario == "base"]
    rows.append(rates(Mb, ("V0", "V7"), ["plan"]).assign(arm="M1 (base scenario)"))
    rows.append(rates(Mb, ("V0", "V7"), []).assign(plan="both", arm="M1 (base scenario)"))
    S2b = frames["S2"][frames["S2"].scenario == "base"]
    rows.append(rates(S2b, VARS, ["plan"]).assign(arm="S2 (base scenario)"))
    rows.append(rates(S2b, VARS, []).assign(plan="both", arm="S2 (base scenario)"))
    F = pd.concat(rows, ignore_index=True)[["arm", "variant", "plan", "paths", "fail", "fail_pct", "owl_fail",
                                            "owl_fail_pct", "gap_pp"]]
    save(F, "F_fail_rates")
    S2s = scen_sort(rates(frames["S2"], VARS, ["plan", "scenario"]))
    save(S2s, "F_s2_by_scenario")

    # 1,000 paths (base scenario): S2 V0, and the direction cells s2_dir V7, VS1
    big = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success"])
    big = big[big.case.str.endswith("@S2")]
    B1 = big.groupby(["variant", "plan"]).agg(paths=("success", "size"),
                                              fail_pct=("success", lambda s: 100 * (s == 0).mean())).reset_index()
    B1b = big.groupby(["variant"]).agg(paths=("success", "size"),
                                       fail_pct=("success", lambda s: 100 * (s == 0).mean())).reset_index()
    B1 = pd.concat([B1, B1b.assign(plan="both")], ignore_index=True)
    save(B1, "F_s2_1000")

    # 2. classes
    C = pd.concat([classes(W, allv[arm], ("plan",)).assign(arm=arm) for arm, W in frames.items()]
                  + [classes(W, allv[arm]).assign(arm=arm, plan="both") for arm, W in frames.items()],
                  ignore_index=True)
    save(C, "F_classes")
    Cm = pd.concat([classes(Mb, ("V0", "V7"), ("plan",)).assign(arm="M1 (base scenario)"),
                    classes(Mb, ("V0", "V7")).assign(arm="M1 (base scenario)", plan="both")], ignore_index=True)
    save(Cm, "F_classes_m1_base")

    # 3. first failing year relative to n_d (S2; and M1 at the same record's S2 n_d, as the no-death reference)
    S2 = frames["S2"]
    nd = S2.groupby("record").n_d.first()
    hz = S2.groupby("record").horizon.first()
    M1x = M1.copy()
    M1x["n_d_s2"] = M1x.record.map(nd)
    rows = []
    timing = []
    for lab, W, ndcol in (("S2", S2, "n_d"), ("M1", M1x, "n_d_s2")):
        for v in ("V0", "V7", "VS1") if lab == "S2" else ("V0", "V7"):
            for band_lab, b in (("0.1%", 0.001), ("b_m", b_m)):
                cls = classify(W, f"{v}_spending", f"{v}_success", b)
                for kind in ("rule", "market", "tie", "all"):
                    sel = (cls != "") if kind == "all" else (cls == kind)
                    X = W[sel]
                    rel = (X[f"{v}_first_fail_year"] - X[ndcol]).to_numpy()
                    yb = (X.horizon - 1 - X[f"{v}_first_fail_year"]).to_numpy()
                    n_in = int(((rel >= WINDOW[0]) & (rel <= WINDOW[1])).sum())
                    n_out = int(len(rel) - n_in)
                    width_in = WINDOW[1] - WINDOW[0] + 1
                    width_out = float((W.groupby("record").horizon.first() - width_in).mean())
                    rows.append({"arm": lab, "variant": v, "band": band_lab, "class": kind, "paths": len(W),
                                 "count": len(rel), "in_window": n_in, "out_window": n_out,
                                 "per_year_in": n_in / width_in, "per_year_out": n_out / width_out,
                                 "ratio_in_out": (n_in / width_in) / (n_out / width_out) if n_out else np.inf,
                                 "before_n_d": int((rel < 0).sum()), "at_or_after_n_d": int((rel >= 0).sum()),
                                 "median_rel_year": float(np.median(rel)) if len(rel) else np.nan,
                                 "median_years_before_end": float(np.median(yb)) if len(yb) else np.nan,
                                 "last_year_only_pct": 100 * float((yb == 0).mean()) if len(yb) else np.nan})
                    if kind in ("rule", "all") and band_lab == "0.1%":
                        h = pd.Series(rel).value_counts().sort_index()
                        for k, n in h.items():
                            timing.append({"arm": lab, "variant": v, "class": kind, "rel_year": int(k), "count": int(n)})
    Tm = pd.DataFrame(rows)
    save(Tm, "F_first_fail_vs_nd")
    Th = pd.DataFrame(timing)
    Th = Th.pivot_table(index=["arm", "variant", "class"], columns="rel_year", values="count", fill_value=0)
    save(Th.reset_index(), "F_first_fail_rel_year_hist")

    # 4. rmd_over_cap by year around n_d (cells), S2 against M1, V0, mc100, 10 scenarios
    cells = load("cells")
    cells = cells[(cells.status == "ok") & (cells.bank == "mc100") & cells.scenario.isin(SCEN)
                  & (cells.variant == "V0")]
    yr = []
    for arm, setname in (("S2", "s2"), ("M1", "m1"), ("S1", "s1"), ("S2-60", "s2_60")):
        X = cells[cells.set == setname]
        for _, r in X.iterrows():
            rec = r.case.split("@")[0]
            n_d = int(nd[rec])
            for ev in ("rmd_over_cap", "rmd_over_cap_p1", "rmd_over_cap_p2", "income_cap_binding",
                       "death_transfer", "survivor_rmd_unmodeled", "topup_exhausted"):
                by = r[f"ev_{ev}_by_year"]
                by = json.loads(by) if isinstance(by, str) else list(by)
                for n, val in enumerate(by):
                    yr.append({"arm": arm, "record": rec, "plan": r.plan, "scenario": r.scenario, "event": ev,
                               "n": n, "rel": n - n_d, "paths_with_event": val, "paths": r.paths_total})
    Y = pd.DataFrame(yr)
    Yg = Y.groupby(["arm", "plan", "event", "rel"]).agg(paths_with_event=("paths_with_event", "sum"),
                                                         paths=("paths", "sum")).reset_index()
    Yg["share_pct"] = 100 * Yg.paths_with_event / Yg.paths
    Yb = Y.groupby(["arm", "event", "rel"]).agg(paths_with_event=("paths_with_event", "sum"),
                                                paths=("paths", "sum")).reset_index().assign(plan="both")
    Yb["share_pct"] = 100 * Yb.paths_with_event / Yb.paths
    Yg = pd.concat([Yg, Yb], ignore_index=True)
    save(Yg, "F_by_year_around_nd")
    W_rmd = Yg[(Yg.event == "rmd_over_cap") & Yg.rel.between(-6, 9)].pivot_table(
        index=["arm", "plan"], columns="rel", values="share_pct").reset_index()
    save(W_rmd, "F_rmd_over_cap_rel_year")

    def window_share(arm, plan, ev, lo, hi):
        x = Yg[(Yg.arm == arm) & (Yg.plan == plan) & (Yg.event == ev) & Yg.rel.between(lo, hi)]
        return 100 * x.paths_with_event.sum() / x.paths.sum()

    jump = []
    for plan in ("both", *PLANS):
        for ev in ("rmd_over_cap", "rmd_over_cap_p1", "rmd_over_cap_p2"):
            s2b, s2a = window_share("S2", plan, ev, -4, -1), window_share("S2", plan, ev, 0, 3)
            m1b, m1a = window_share("M1", plan, ev, -4, -1), window_share("M1", plan, ev, 0, 3)
            s2l, m1l = window_share("S2", plan, ev, 0, 9), window_share("M1", plan, ev, 0, 9)
            jump.append({"plan": plan, "event": ev, "S2_before_pct": s2b, "S2_after_pct": s2a,
                         "S2_ratio": s2a / s2b if s2b else np.inf, "M1_before_pct": m1b, "M1_after_pct": m1a,
                         "M1_ratio": m1a / m1b if m1b else np.inf, "S2_minus_M1_after_pp": s2a - m1a,
                         "S2_survivor_years_pct": s2l, "M1_same_years_pct": m1l})
    J = pd.DataFrame(jump)
    save(J, "F_rmd_over_cap_jump")

    # counters: death_transfer, survivor_rmd_unmodeled, per arm (cells, V0, all scenarios run)
    allc = load("cells")
    allc = allc[(allc.status == "ok") & allc.set.isin(["s2", "s2_60", "s1", "m1", "xmax167"]) & allc.scenario.isin(SCEN)
                & (allc.bank == "mc100")]
    K = allc.groupby(["set", "variant"]).agg(cells=("case", "size"), paths=("paths_total", "sum"),
                                             death_transfer_paths=("ev_death_transfer_paths", "sum"),
                                             death_transfer_py=("ev_death_transfer_py", "sum"),
                                             survivor_rmd_unmodeled_paths=("ev_survivor_rmd_unmodeled_paths", "sum"),
                                             survivor_rmd_unmodeled_usd=("ev_survivor_rmd_unmodeled_usd", "sum"),
                                             roth_retainer_breach_py=("ev_roth_retainer_breach_py", "sum"),
                                             roth_while_pretax_left_py=("ev_roth_while_pretax_left_py", "sum"),
                                             rmd_over_cap_p2_py=("ev_rmd_over_cap_p2_py", "sum"),
                                             rmd_over_cap_p1_py=("ev_rmd_over_cap_p1_py", "sum"),
                                             # (final report) the edge events section D lists as never firing
                                             # under V0 on M1 and the singles
                                             rmd_floor_py=("ev_rmd_floor_py", "sum"),
                                             rmd_unmet_py=("ev_rmd_unmet_py", "sum"),
                                             plan_edge_pretax_py=("ev_plan_edge_pretax_py", "sum"),
                                             plan_edge_roth_py=("ev_plan_edge_roth_py", "sum"),
                                             plan_edge_drain_py=("ev_plan_edge_drain_py", "sum"),
                                             share_short_pretax_py=("ev_share_short_pretax_py", "sum"),
                                             py_total=("py_total", "sum")).reset_index()
    save(K, "F_counters")

    # (final report) the survivor-arm cells where those edge events fire (every bank, V0 / V7 / VS1), with the plan
    # years they fire in (cell by_year: paths with the event in year n)
    edge = load("cells")
    edge = edge[(edge.status == "ok") & edge.set.isin(["s2", "s2_60", "s1", "s2_dir", "xmax167"])
                & edge.scenario.isin(SCEN)]
    erows = []
    for _, r in edge.iterrows():
        for ev in ("rmd_floor", "rmd_unmet", "plan_edge_pretax", "plan_edge_roth", "plan_edge_drain",
                   "share_short_pretax"):
            py = r[f"ev_{ev}_py"]
            if py and py > 0:
                by = r[f"ev_{ev}_by_year"]
                by = np.asarray(json.loads(by) if isinstance(by, str) else by, dtype=float)
                yrs = [int(n) for n in np.flatnonzero(by > 0)]
                erows.append({"set": r.set, "case": r.case, "plan": r.plan, "scenario": r.scenario, "bank": r.bank,
                              "variant": r.variant, "event": ev, "path_years": int(py),
                              "plan_years_with_event": " ".join(map(str, yrs)), "horizon": int(r.horizon),
                              "convergence": None})
    E = pd.DataFrame(erows, columns=["set", "case", "plan", "scenario", "bank", "variant", "event", "path_years",
                                     "plan_years_with_event", "horizon", "convergence"])
    with open(os.path.join(MARRIED, "checks", "out", "setup_facts.json")) as f:
        sf = pd.DataFrame(json.load(f)["rows"])
    conv = {(a, b): c for a, b, c in zip(sf.case, sf.plan, sf.convergence)}
    E["convergence"] = [conv.get((a, b)) for a, b in zip(E.case, E.plan)]
    save(E, "F_edge_events")

    # T5
    t_rule = Tm[(Tm.arm == "S2") & (Tm.variant == "V0") & (Tm["class"] == "rule")]
    r01 = t_rule[t_rule.band == "0.1%"].iloc[0]
    rbm = t_rule[t_rule.band == "b_m"].iloc[0]
    jb = J[(J.plan == "both") & (J.event == "rmd_over_cap")].iloc[0]
    t5a = bool(r01.ratio_in_out > 2) if r01["count"] else False
    t5a_bm = bool(rbm.ratio_in_out > 2) if rbm["count"] else False
    t5b = bool(jb.S2_ratio > 2)
    t5 = {"rule_failures_S2_V0_0.1%": int(r01["count"]), "in_window_0.1%": int(r01.in_window),
          "ratio_per_year_in_vs_out_0.1%": float(r01.ratio_in_out),
          "rule_failures_S2_V0_b_m": int(rbm["count"]), "in_window_b_m": int(rbm.in_window),
          "ratio_per_year_in_vs_out_b_m": float(rbm.ratio_in_out),
          "window": [WINDOW[0], WINDOW[1]],
          "rmd_over_cap_share_before_pct": float(jb.S2_before_pct), "rmd_over_cap_share_after_pct": float(jb.S2_after_pct),
          "rmd_over_cap_ratio": float(jb.S2_ratio), "rmd_over_cap_M1_ratio_same_years": float(jb.M1_ratio),
          "rmd_over_cap_S2_minus_M1_after_pp": float(jb.S2_minus_M1_after_pp),
          "clause_a_fires_0.1%": t5a, "clause_a_fires_b_m": t5a_bm, "clause_b_fires": t5b,
          "T5_fires": t5a or t5a_bm or t5b,
          "rule": "clause a: per-year rate of S2 V0 rule failures with first failing year in [n_d-1, n_d+3] more than "
                  "twice the rate in the other years; clause b: rmd_over_cap path share in [n_d, n_d+3] more than "
                  "twice the share in [n_d-4, n_d-1]"}
    save_json(t5, "F_t5")

    # 5. each arm against M1 on the same record, base scenario, paired on path
    pair = []
    for arm in ("S2", "S2-60", "S1", "xmax167"):
        W = frames[arm]
        W = W[W.scenario == "base"]
        for v in allv[arm]:
            if v not in ("V0", "V7"):
                continue
            J2 = W[["record", "plan", "path", f"{v}_success", f"{v}_heirs", "owl_success", "owl_heirs"]].merge(
                Mb[["record", "plan", "path", f"{v}_success", f"{v}_heirs", "owl_success", "owl_heirs"]],
                on=["record", "plan", "path"], suffixes=("_arm", "_m1"))
            for plan, g in list(J2.groupby("plan")) + [("both", J2)]:
                # (final report) medians over all paths (failed paths included, with their heirs) and on the
                # paths both the arm and M1 fund
                bf = (g[f"{v}_success_arm"] == 1) & (g[f"{v}_success_m1"] == 1)
                pair.append({"arm": arm, "variant": v, "plan": plan, "paths": len(g),
                             "fail_pct_arm": 100 * (g[f"{v}_success_arm"] == 0).mean(),
                             "fail_pct_m1": 100 * (g[f"{v}_success_m1"] == 0).mean(),
                             "owl_fail_pct_arm": 100 * (g.owl_success_arm == 0).mean(),
                             "owl_fail_pct_m1": 100 * (g.owl_success_m1 == 0).mean(),
                             "arm_fails_m1_funds": int(((g[f"{v}_success_arm"] == 0) & (g[f"{v}_success_m1"] == 1)).sum()),
                             "arm_funds_m1_fails": int(((g[f"{v}_success_arm"] == 1) & (g[f"{v}_success_m1"] == 0)).sum()),
                             "median_heirs_arm": g[f"{v}_heirs_arm"].median(),
                             "median_heirs_m1": g[f"{v}_heirs_m1"].median(),
                             "both_fund_paths": int(bf.sum()),
                             "median_heirs_arm_both_fund": g.loc[bf, f"{v}_heirs_arm"].median(),
                             "median_heirs_m1_both_fund": g.loc[bf, f"{v}_heirs_m1"].median()})
    PA = pd.DataFrame(pair)
    save(PA, "F_arm_vs_m1_base")

    # ages at first failure, S2 V0 rule failures and all failures
    ages = []
    for lab, W in (("S2", S2),):
        for v in VARS:
            cls = classify(W, f"{v}_spending", f"{v}_success", 0.001)
            for kind in ("rule", "market", "tie"):
                X = W[cls == kind]
                ages.append({"arm": lab, "variant": v, "class": kind, "count": len(X),
                             "median_age_p1": X[f"{v}_first_fail_age"].median(),
                             "median_age_p2": X[f"{v}_first_fail_age_p2"].median(),
                             "median_rel_year": (X[f"{v}_first_fail_year"] - X.n_d).median(),
                             "median_years_before_end": (X.horizon - 1 - X[f"{v}_first_fail_year"]).median()})
    save(pd.DataFrame(ages), "F_s2_fail_ages")

    show = C[(C.band.isin(["0.1%", bname(b_m)])) & (C.plan == "both")][
        ["arm", "variant", "band", "paths", "fails", "market", "tie", "rule", "rule_per100", "rule_funds_owl_fails",
         "rfof_with_retainer_breach"]]
    out = ["## F. Survivor arms", "",
           "Failure rates against Owl F03 (tables/F_fail_rates.csv):", "", md(F), "",
           "S2 on 1,000 paths, base scenario (tables/F_s2_1000.csv):", "", md(B1), "",
           f"Classes at 0.1% and b_m = {100 * b_m:.4f}%, both plans (tables/F_classes.csv):", "", md(show), "",
           "M1 on the base scenario, for reference (tables/F_classes_m1_base.csv):", "",
           md(Cm[(Cm.band.isin(["0.1%", bname(b_m)])) & (Cm.plan == "both")][
               ["arm", "variant", "band", "paths", "fails", "market", "tie", "rule", "rule_funds_owl_fails"]]), "",
           "First failing year against n_d (tables/F_first_fail_vs_nd.csv):", "",
           md(Tm[Tm["class"].isin(["rule", "all"])]), "",
           "rmd_over_cap path share by year relative to n_d, V0, mc100, 10 scenarios (tables/F_rmd_over_cap_rel_year.csv):",
           "", md(W_rmd), "", "Jump test (tables/F_rmd_over_cap_jump.csv):", "", md(J), "",
           f"T5 (tables/F_t5.json): {json.dumps(t5)}", "",
           "Counters (tables/F_counters.csv):", "", md(K), "",
           "Arms against M1, base scenario, same paths (tables/F_arm_vs_m1_base.csv):", "", md(PA), ""]
    write_md("F", "\n".join(out))


if __name__ == "__main__":
    main()
