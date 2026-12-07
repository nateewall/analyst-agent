"""(full married grid) F. Survivor arms.

- S2 (p1 dies at 85, chi 100%, $1 pre-tax token on p2; V0, V7, VS1, both plans, with Owl F03) in full (10 scenarios)
  on IV-1 (the pilot) and BU-4, and on the base scenario for every other record with an ok S2 plan;
- S2-60 (chi 60%) and S1 (p2 dies at 85) on the base scenario for every record with an ok plan; xmax167 (the
  pilot's IV-1 only) kept as the pilot had it.
Tables: failure rates against Owl by arm, spec and plan; classes at 0.1% and b_m; the first failing year against n_d
(the first plan year after the death); rmd_over_cap by year around n_d (each cell's own n_d; M1, which has no death,
at the same record's S2-60 n_d); trigger T5; the counters (death_transfer, survivor_rmd_unmodeled, the edge events);
the cells where the RMD floor or "plan's pre-tax at 0" (and the other edge events) fire, with Owl's convergence on
that plan (iteration-limit plans flagged); each arm against M1 on the same record and paths (base scenario), with the
median heirs on all paths and on the paths both fund.

T5 (design D.1): clause a, the per-year rate of S2 V0 rule failures whose first failing year is in [n_d-1, n_d+3] is
more than twice the rate in the other years; clause b, the rmd_over_cap path share in [n_d, n_d+3] is more than twice
the share in [n_d-4, n_d-1]. The factor 2 in clause b is an analysis choice (the design names the jump, not its size).

Full scope only (MARRIED_ANALYSIS_SCOPE=full). Reads data_full/ (cells, paths, truth), data_full/c_m1_paths.parquet,
tables_full/A_cases.csv (Owl's convergence per plan) and tables_full/B_bm.json. Writes tables_full/F_*.csv,
F_t5.json and F.md.
"""

import json
import os

import numpy as np
import pandas as pd

from common import DATA, FULL, PLANS, RECORDS, SCEN, SPEC_ORDER, TABLES, bands_with_bm, bm, bname, classify, load, \
    md, paths_wide, save, save_json, scen_sort, spec_of, write_md
from f_survivor import COLS, WINDOW, classes, rates

assert FULL, "f_full.py is the full-scope section F (set MARRIED_ANALYSIS_SCOPE=full)"
VARS = ("V0", "V7", "VS1")
FULL_S2_SPECS = ("IV-1", "BU-4")


def frame(arm, scen):
    plans = ["optimized"] if arm == "xmax167" else PLANS
    vars_ = ("V0", "V7") if arm == "xmax167" else VARS
    W = paths_wide([r + "@" + arm for r in RECORDS], vars_, COLS, scen=scen, plans=plans)
    assert W.owl_spending.notna().all(), arm
    W["arm"] = arm
    W["record"] = W.case.str.split("@").str[0]
    W["spec"] = W.record.map(spec_of)
    return W, vars_


def first_fail_rows(lab, W, v, ndcol, b_m):
    rows, timing = [], []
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
            rows.append({"set": lab, "variant": v, "band": band_lab, "class": kind, "paths": len(W),
                         "count": len(rel), "in_window": n_in, "out_window": n_out,
                         "per_year_in": n_in / width_in, "per_year_out": n_out / width_out,
                         "ratio_in_out": (n_in / width_in) / (n_out / width_out) if n_out else np.inf,
                         "before_n_d": int((rel < 0).sum()), "at_or_after_n_d": int((rel >= 0).sum()),
                         "median_rel_year": float(np.median(rel)) if len(rel) else np.nan,
                         "median_years_before_end": float(np.median(yb)) if len(yb) else np.nan,
                         "last_year_only_pct": 100 * float((yb == 0).mean()) if len(yb) else np.nan,
                         "within_last_3_years_pct": 100 * float((yb <= 2).mean()) if len(yb) else np.nan,
                         "years_before_end_max": float(yb.max()) if len(yb) else np.nan,
                         "min_rel_year": float(rel.min()) if len(rel) else np.nan})
            if kind in ("rule", "all") and band_lab == "0.1%":
                for k, n in pd.Series(rel).value_counts().sort_index().items():
                    timing.append({"set": lab, "variant": v, "class": kind, "rel_year": int(k), "count": int(n)})
    return rows, timing


def main():
    b_m = bm()
    S2f, _ = frame("S2", SCEN)
    S2f_full = S2f[S2f.spec.isin(FULL_S2_SPECS)].copy()
    S2base = S2f[S2f.scenario == "base"].copy()
    frames = {"S2 (IV-1, BU-4; 10 scenarios)": (S2f_full, VARS), "S2 (all records; base scenario)": (S2base, VARS)}
    for arm in ("S2-60", "S1"):
        W, v = frame(arm, ["base"])
        frames[f"{arm} (all records; base scenario)"] = (W, v)
    Wx, vx = frame("xmax167", ["base"])
    frames["xmax167 (IV-1; base scenario)"] = (Wx, vx)
    M1 = pd.read_parquet(os.path.join(DATA, "c_m1_paths.parquet"))
    M1["spec"] = M1.case.map(spec_of)
    Mb = M1[M1.scenario == "base"]

    # 1. failure rates by arm (and spec), plan
    rows = []
    for lab, (W, vs) in frames.items():
        for keys in (["plan"], [], ["spec"], ["spec", "plan"]):
            g = rates(W, vs, keys)
            if "plan" not in keys:
                g["plan"] = "both"
            if "spec" not in keys:
                g["spec"] = "all"
            rows.append(g.assign(set=lab))
    for keys in (["plan"], [], ["spec"]):
        g = rates(Mb, ("V0", "V7"), keys)
        if "plan" not in keys:
            g["plan"] = "both"
        if "spec" not in keys:
            g["spec"] = "all"
        rows.append(g.assign(set="M1 (all records; base scenario)"))
        Mf = M1[M1.spec.isin(FULL_S2_SPECS)]
        g = rates(Mf, ("V0", "V7"), keys)
        if "plan" not in keys:
            g["plan"] = "both"
        if "spec" not in keys:
            g["spec"] = "all"
        rows.append(g.assign(set="M1 (IV-1, BU-4; 10 scenarios)"))
    F = pd.concat(rows, ignore_index=True)[["set", "spec", "variant", "plan", "paths", "fail", "fail_pct", "owl_fail",
                                            "owl_fail_pct", "gap_pp"]]
    save(F, "F_fail_rates")
    S2s = scen_sort(rates(S2f_full, VARS, ["plan", "scenario"]))
    save(S2s, "F_s2_by_scenario")

    # 1,000 paths, base scenario: S2 V0 and the direction cells s2_dir (V7, VS1)
    big = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success"])
    big = big[big.case.str.endswith("@S2")]
    big["spec"] = big.case.map(spec_of)
    B1 = pd.concat([big.groupby(["spec", "variant", "plan"]).agg(
        paths=("success", "size"), fail_pct=("success", lambda s: 100 * (s == 0).mean())).reset_index(),
        big.groupby(["spec", "variant"]).agg(paths=("success", "size"),
                                             fail_pct=("success", lambda s: 100 * (s == 0).mean())).reset_index()
        .assign(plan="both")], ignore_index=True)
    save(B1, "F_s2_1000")

    # 2. classes
    C = []
    for lab, (W, vs) in frames.items():
        C.append(classes(W, vs, ("plan",)).assign(set=lab))
        C.append(classes(W, vs).assign(set=lab, plan="both"))
        if lab.startswith("S2 (all") or lab.startswith("S2-60") or lab.startswith("S1"):
            C.append(classes(W, vs, ("spec",)).assign(set=lab, plan="both"))
    C.append(classes(Mb, ("V0", "V7")).assign(set="M1 (all records; base scenario)", plan="both"))
    C.append(classes(Mb, ("V0", "V7"), ("spec",)).assign(set="M1 (all records; base scenario)", plan="both"))
    Mf = M1[M1.spec.isin(FULL_S2_SPECS)]
    C.append(classes(Mf, ("V0", "V7")).assign(set="M1 (IV-1, BU-4; 10 scenarios)", plan="both"))
    C = pd.concat(C, ignore_index=True)
    C["spec"] = C["spec"].fillna("all") if "spec" in C else "all"
    save(C, "F_classes")

    # 3. first failing year against n_d: S2 (full and base-only), S2-60, S1, and M1 at the same record's S2-60 n_d
    nd_ref = pd.concat([frames["S2-60 (all records; base scenario)"][0], S2f]).groupby("record").n_d.first()
    M1x = M1.copy()
    M1x["n_d_ref"] = M1x.record.map(nd_ref)
    Mfx = M1x[M1x.spec.isin(FULL_S2_SPECS)]
    T_rows, T_hist = [], []
    for lab, W, ndcol, vs in (("S2 (IV-1, BU-4; 10 scenarios)", S2f_full, "n_d", VARS),
                              ("S2 (all records; base scenario)", S2base, "n_d", VARS),
                              ("S2-60 (all records; base scenario)", frames["S2-60 (all records; base scenario)"][0],
                               "n_d", VARS),
                              ("S1 (all records; base scenario)", frames["S1 (all records; base scenario)"][0], "n_d",
                               VARS),
                              ("M1 (IV-1, BU-4; 10 scenarios), at S2's n_d", Mfx, "n_d_ref", ("V0", "V7")),
                              ("M1 (all records), at S2's n_d", M1x, "n_d_ref", ("V0", "V7"))):
        for v in vs:
            r, t = first_fail_rows(lab, W, v, ndcol, b_m)
            T_rows += r
            T_hist += t
    Tm = pd.DataFrame(T_rows)
    save(Tm, "F_first_fail_vs_nd")
    Th = pd.DataFrame(T_hist).pivot_table(index=["set", "variant", "class"], columns="rel_year", values="count",
                                          fill_value=0)
    save(Th.reset_index(), "F_first_fail_rel_year_hist")

    # 4. events by plan year around n_d (cells' by_year counters: paths with the event in year n), V0, mc100
    cells = load("cells")
    cells = cells[(cells.status == "ok") & (cells.bank == "mc100") & cells.scenario.isin(SCEN) & (cells.variant == "V0")]
    yr = []
    for arm, setname in (("S2", "s2"), ("M1", "m1"), ("S1", "s1"), ("S2-60", "s2_60")):
        X = cells[cells.set == setname]
        for r in X.itertuples(index=False):
            rec = r.case.split("@")[0]
            n_d = int(nd_ref[rec]) if arm == "M1" else int(r.n_d)
            spec = spec_of(rec)
            scope = "IV-1, BU-4; 10 scenarios" if spec in FULL_S2_SPECS else "other specs; base scenario"
            for ev in ("rmd_over_cap", "rmd_over_cap_p1", "rmd_over_cap_p2", "income_cap_binding", "death_transfer",
                       "survivor_rmd_unmodeled", "topup_exhausted"):
                by = getattr(r, f"ev_{ev}_by_year")
                by = json.loads(by) if isinstance(by, str) else list(by)
                for n, val in enumerate(by):
                    yr.append((arm, scope, spec, rec, r.plan, r.scenario, ev, n, n - n_d, val, r.paths_total))
    Y = pd.DataFrame(yr, columns=["arm", "scope", "spec", "record", "plan", "scenario", "event", "n", "rel",
                                  "paths_with_event", "paths"])
    # the comparison is like for like: every arm on the same records and scenarios (base scenario for all records;
    # 10 scenarios for IV-1 and BU-4)
    Yb = Y[Y.scenario == "base"].assign(scope="all records; base scenario")
    Yf = Y[Y.spec.isin(FULL_S2_SPECS)].assign(scope="IV-1, BU-4; 10 scenarios")
    YY = pd.concat([Yb, Yf], ignore_index=True)
    s2rec = set(Y[Y.arm == "S2"].record)
    YY = YY[YY.record.isin(s2rec) | (YY.arm != "S2")]
    Yg = YY.groupby(["scope", "arm", "plan", "event", "rel"]).agg(paths_with_event=("paths_with_event", "sum"),
                                                                  paths=("paths", "sum")).reset_index()
    Ygb = YY.groupby(["scope", "arm", "event", "rel"]).agg(paths_with_event=("paths_with_event", "sum"),
                                                           paths=("paths", "sum")).reset_index().assign(plan="both")
    Yg = pd.concat([Yg, Ygb], ignore_index=True)
    Yg["share_pct"] = 100 * Yg.paths_with_event / Yg.paths
    save(Yg, "F_by_year_around_nd")
    W_rmd = Yg[(Yg.event == "rmd_over_cap") & Yg.rel.between(-6, 9) & (Yg.plan == "both")].pivot_table(
        index=["scope", "arm"], columns="rel", values="share_pct").reset_index()
    save(W_rmd, "F_rmd_over_cap_rel_year")

    def window_share(scope, arm, plan, ev, lo, hi, recs=None):
        x = YY[(YY.scope == scope) & (YY.arm == arm) & (YY.event == ev) & YY.rel.between(lo, hi)]
        if plan != "both":
            x = x[x.plan == plan]
        if recs is not None:
            x = x[x.record.isin(recs)]
        return 100 * x.paths_with_event.sum() / x.paths.sum() if x.paths.sum() else np.nan

    jump = []
    for scope in ("IV-1, BU-4; 10 scenarios", "all records; base scenario"):
        recs = s2rec if scope.startswith("all") else None
        for plan in ("both", *PLANS):
            for ev in ("rmd_over_cap", "rmd_over_cap_p1", "rmd_over_cap_p2"):
                r = {"scope": scope, "plan": plan, "event": ev}
                for arm in ("S2", "S2-60", "S1", "M1"):
                    rr = recs if arm == "M1" else None
                    b_, a_ = window_share(scope, arm, plan, ev, -4, -1, rr), window_share(scope, arm, plan, ev, 0, 3, rr)
                    r[f"{arm}_before_pct"], r[f"{arm}_after_pct"] = b_, a_
                    r[f"{arm}_ratio"] = a_ / b_ if b_ else np.inf
                r["S2_minus_M1_after_pp"] = r["S2_after_pct"] - r["M1_after_pct"]
                jump.append(r)
    J = pd.DataFrame(jump)
    save(J, "F_rmd_over_cap_jump")

    # counters per arm (V0, V7, VS1; mc100, 10 scenarios where run)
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
                                             rmd_floor_py=("ev_rmd_floor_py", "sum"),
                                             rmd_unmet_py=("ev_rmd_unmet_py", "sum"),
                                             plan_edge_pretax_py=("ev_plan_edge_pretax_py", "sum"),
                                             plan_edge_roth_py=("ev_plan_edge_roth_py", "sum"),
                                             plan_edge_drain_py=("ev_plan_edge_drain_py", "sum"),
                                             share_short_pretax_py=("ev_share_short_pretax_py", "sum"),
                                             py_total=("py_total", "sum")).reset_index()
    save(K, "F_counters")

    # edge events in the survivor-arm cells (every bank and variant), with Owl's convergence on the plan
    AC = pd.read_csv(os.path.join(TABLES, "A_cases.csv"))
    conv = {}
    for r in AC.itertuples(index=False):
        for p in PLANS:
            conv[(r.case, p)] = (getattr(r, f"{p}_convergence"), getattr(r, f"{p}_gap_pct"))
    edge = load("cells")
    edge = edge[(edge.status == "ok") & edge.set.isin(["s2", "s2_60", "s1", "s2_dir", "xmax167"])
                & edge.scenario.isin(SCEN)]
    erows = []
    for r in edge.itertuples(index=False):
        for ev in ("rmd_floor", "rmd_unmet", "plan_edge_pretax", "plan_edge_roth", "plan_edge_drain",
                   "share_short_pretax"):
            py = getattr(r, f"ev_{ev}_py")
            if py and py > 0:
                by = getattr(r, f"ev_{ev}_by_year")
                by = np.asarray(json.loads(by) if isinstance(by, str) else by, dtype=float)
                yrs = [int(n) for n in np.flatnonzero(by > 0)]
                c_, g_ = conv.get((r.case, r.plan), (None, None))
                erows.append({"set": r.set, "case": r.case, "spec": spec_of(r.case), "plan": r.plan,
                              "scenario": r.scenario, "bank": r.bank, "variant": r.variant, "event": ev,
                              "path_years": int(py), "paths_total": int(r.paths_total),
                              "plan_years_with_event": " ".join(map(str, yrs)), "n_d": int(r.n_d),
                              "horizon": int(r.horizon), "convergence": c_, "gap_pct": g_,
                              "iteration_limit": c_ == "max iteration"})
    E = pd.DataFrame(erows, columns=["set", "case", "spec", "plan", "scenario", "bank", "variant", "event",
                                     "path_years", "paths_total", "plan_years_with_event", "n_d", "horizon",
                                     "convergence", "gap_pct", "iteration_limit"])
    save(E, "F_edge_events")
    # every survivor plan, with whether an edge event fires on it, against the convergence
    plans_ = edge[["set", "case", "plan"]].drop_duplicates()
    plans_["convergence"] = [conv.get((c, p), (None, None))[0] for c, p in zip(plans_.case, plans_.plan)]
    fired = set(zip(E.case, E.plan))
    plans_["edge_event"] = [(c, p) in fired for c, p in zip(plans_.case, plans_.plan)]
    EC = plans_.groupby(["convergence", "edge_event"]).size().unstack(fill_value=0).reset_index()
    save(EC, "F_edge_vs_convergence")
    Es = E.groupby(["event", "set", "variant"]).agg(cells=("case", "size"), plans=("case", "nunique"),
                                                    path_years=("path_years", "sum"),
                                                    on_iteration_limit_plans=("iteration_limit", "sum")).reset_index()
    save(Es, "F_edge_summary")

    # T5: on S2 in full (IV-1, BU-4; the main test, as in the pilot), and on the base-only S2 cells of every record
    t5 = {"window": [WINDOW[0], WINDOW[1]], "clause_b_threshold": 2.0,
          "clause_b_threshold_note": "the factor 2 is an analysis choice (the design names a jump, not its size)"}
    for key, lab, scope in (("full", "S2 (IV-1, BU-4; 10 scenarios)", "IV-1, BU-4; 10 scenarios"),
                            ("all_base", "S2 (all records; base scenario)", "all records; base scenario")):
        t_rule = Tm[(Tm.set == lab) & (Tm.variant == "V0") & (Tm["class"] == "rule")]
        r01 = t_rule[t_rule.band == "0.1%"].iloc[0]
        rbm = t_rule[t_rule.band == "b_m"].iloc[0]
        jb = J[(J.scope == scope) & (J.plan == "both") & (J.event == "rmd_over_cap")].iloc[0]
        a01 = bool(r01.ratio_in_out > 2) if r01["count"] else False
        abm = bool(rbm.ratio_in_out > 2) if rbm["count"] else False
        cb = bool(jb.S2_ratio > 2)
        t5[key] = {"rule_failures_0.1%": int(r01["count"]), "in_window_0.1%": int(r01.in_window),
                   "ratio_in_out_0.1%": float(r01.ratio_in_out), "rule_failures_b_m": int(rbm["count"]),
                   "in_window_b_m": int(rbm.in_window), "ratio_in_out_b_m": float(rbm.ratio_in_out),
                   "rmd_over_cap_before_pct": float(jb.S2_before_pct), "rmd_over_cap_after_pct": float(jb.S2_after_pct),
                   "rmd_over_cap_ratio": float(jb.S2_ratio), "M1_ratio_same_years": float(jb.M1_ratio),
                   "S2_minus_M1_after_pp": float(jb.S2_minus_M1_after_pp),
                   "clause_a_0.1%": a01, "clause_a_b_m": abm, "clause_b": cb, "fires": a01 or abm or cb}
    t5["T5_fires"] = bool(t5["full"]["fires"] or t5["all_base"]["fires"])
    t5["rule"] = ("clause a: per-year rate of S2 V0 rule failures with first failing year in [n_d-1, n_d+3] more than "
                  "twice the rate in the other years; clause b: rmd_over_cap path share in [n_d, n_d+3] more than "
                  "twice the share in [n_d-4, n_d-1] (the factor 2 is an analysis choice)")
    save_json(t5, "F_t5")

    # 5. each arm against M1 on the same record and paths, base scenario
    pair = []
    for lab, (W, vs) in frames.items():
        if lab.startswith("S2 (IV-1"):
            continue
        Wb = W[W.scenario == "base"]
        for v in ("V0", "V7"):
            if v not in vs:
                continue
            J2 = Wb[["record", "spec", "plan", "path", f"{v}_success", f"{v}_heirs", "owl_success", "owl_heirs"]].merge(
                Mb[["record", "plan", "path", f"{v}_success", f"{v}_heirs", "owl_success", "owl_heirs"]],
                on=["record", "plan", "path"], suffixes=("_arm", "_m1"))
            groups = [("all", "both", J2)] + [("all", p, g) for p, g in J2.groupby("plan")] + \
                     [(s, "both", g) for s, g in J2.groupby("spec")]
            for spec, plan, g in groups:
                bf = (g[f"{v}_success_arm"] == 1) & (g[f"{v}_success_m1"] == 1)
                pair.append({"set": lab, "spec": spec, "variant": v, "plan": plan, "records": g.record.nunique(),
                             "paths": len(g),
                             "fail_pct_arm": 100 * (g[f"{v}_success_arm"] == 0).mean(),
                             "fail_pct_m1": 100 * (g[f"{v}_success_m1"] == 0).mean(),
                             "owl_fail_pct_arm": 100 * (g.owl_success_arm == 0).mean(),
                             "owl_fail_pct_m1": 100 * (g.owl_success_m1 == 0).mean(),
                             "arm_fails_m1_funds": int(((g[f"{v}_success_arm"] == 0)
                                                        & (g[f"{v}_success_m1"] == 1)).sum()),
                             "arm_funds_m1_fails": int(((g[f"{v}_success_arm"] == 1)
                                                        & (g[f"{v}_success_m1"] == 0)).sum()),
                             "median_heirs_arm": g[f"{v}_heirs_arm"].median(),
                             "median_heirs_m1": g[f"{v}_heirs_m1"].median(), "both_fund_paths": int(bf.sum()),
                             "median_heirs_arm_both_fund": g.loc[bf, f"{v}_heirs_arm"].median(),
                             "median_heirs_m1_both_fund": g.loc[bf, f"{v}_heirs_m1"].median(),
                             "owl_median_heirs_arm": g.owl_heirs_arm.median()})
    PA = pd.DataFrame(pair)
    order = {s: i for i, s in enumerate(("all",) + SPEC_ORDER)}
    PA = PA.sort_values(["set", "variant", "spec"], key=lambda s: s.map(order) if s.name == "spec" else s)
    save(PA, "F_arm_vs_m1_base")

    # ages at first failure, S2 (10 scenarios)
    ages = []
    for v in VARS:
        cls = classify(S2f_full, f"{v}_spending", f"{v}_success", 0.001)
        for kind in ("rule", "market", "tie"):
            X = S2f_full[cls == kind]
            ages.append({"variant": v, "class": kind, "count": len(X),
                         "median_age_p1": X[f"{v}_first_fail_age"].median(),
                         "median_age_p2": X[f"{v}_first_fail_age_p2"].median(),
                         "median_rel_year": (X[f"{v}_first_fail_year"] - X.n_d).median(),
                         "median_years_before_end": (X.horizon - 1 - X[f"{v}_first_fail_year"]).median()})
    save(pd.DataFrame(ages), "F_s2_fail_ages")

    show = C[(C.band.isin(["0.1%", bname(b_m)])) & (C.plan == "both") & (C.spec == "all")][
        ["set", "variant", "band", "paths", "fails", "market", "tie", "rule", "rule_per100", "rule_funds_owl_fails",
         "rfof_with_retainer_breach"]]
    out = ["## F. Survivor arms (full married grid)", "",
           "Failure rates against Owl F03, all specs (tables_full/F_fail_rates.csv):", "",
           md(F[F.spec == "all"]), "",
           "By spec, both plans (V0):", "", md(F[(F.spec != "all") & (F.variant == "V0") & (F.plan == "both")]), "",
           "S2 on 1,000 paths, base scenario (tables_full/F_s2_1000.csv):", "", md(B1), "",
           f"Classes at 0.1% and b_m = {100 * b_m:.4f}%, both plans (tables_full/F_classes.csv):", "", md(show), "",
           "First failing year against n_d (tables_full/F_first_fail_vs_nd.csv):", "",
           md(Tm[Tm["class"].isin(["rule", "all"])]), "",
           "rmd_over_cap path share by year relative to n_d, V0, mc100 (tables_full/F_rmd_over_cap_rel_year.csv):",
           "", md(W_rmd), "", "Jump test (tables_full/F_rmd_over_cap_jump.csv):", "", md(J), "",
           f"T5 (tables_full/F_t5.json): {json.dumps(t5)}", "",
           "Counters (tables_full/F_counters.csv):", "", md(K), "",
           "Edge events in the survivor cells (tables_full/F_edge_summary.csv; cells in F_edge_events.csv):", "",
           md(Es), "", "Survivor plans with an edge event against Owl's convergence (tables_full/F_edge_vs_convergence.csv):",
           "", md(EC), "",
           "Arms against M1, base scenario, same paths (tables_full/F_arm_vs_m1_base.csv):", "",
           md(PA[PA.spec == "all"]), ""]
    write_md("F", "\n".join(out))


if __name__ == "__main__":
    main()
