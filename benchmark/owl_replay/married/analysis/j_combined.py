"""(full scope) J. The combined picture for single and married retirees: one table, by household type and persona,
of the failure rate against Owl, the gap, rule-caused failures per 100 paths at 0.1%, at the married band b_m and at
0.64%, guardrail activity (income cap binding, Roth top-up; V0, share of path-years), the top-up order (V0, V6, V7)
and heirs against Owl (the median per-path gap on the paths both fund, and the all-path median against Owl's).

Rows: the single broad run (52 records; V6/V7 from the top-up run on the same paths, read only) and its groups; the
single versions of the married records (32) by persona; the married M1 records (70) by persona; the hand-built Tier 2
couples (6); the survivor arms (S2 in full on IV-1 and BU-4; S2, S2-60, S1 on the base scenario) with M1 on the base
scenario beside them. 100 paths per cell (mc100), 10 scenarios unless the row says base; plans both, optimized, base.

Full scope only (MARRIED_ANALYSIS_SCOPE=full). Reads data_full/c_m1_paths.parquet, c_sv_paths.parquet,
c_side_paths.parquet, data_full/paths_mc100 (survivor arms), the Tier 2 raw cells (through analysis_t2/t2_summary.py's
loaders), tables_full/T2/T2_events_v0.csv, tables_full/B_bm.json and, read only,
broad/topup/analysis/data/b_paths.parquet. Writes tables_full/J_combined.csv and J.md.

Also the power table behind the refinement decision (section I), tables_full/I_power.csv: per set (and married spec)
and band, V0's rule failures N, their rate per 100 paths with a record-cluster 95% interval, the per-record
concentration (effective records, top-5 share, overdispersion phi = variance / mean of the per-record counts), and the
smallest true reduction a candidate needs for an 80% chance to pass adoption item 2 (r > k, exact binomial p < 0.05,
at least 25% fewer), for a candidate that breaks k = 0 or k = 10% of N paths: the normal approximation with the
discordant count's variance inflated by phi (an analysis choice; it ignores the uncertainty in N itself).
"""

import os
import sys

import numpy as np
import pandas as pd

from common import BROAD, DATA, FULL, MARRIED, RECORDS, SCEN, TABLES, binom_two_sided, bm, cluster_boot_fast, md, \
    paths_wide, rule_fail, rule_funds_owl_fails, save, spec_of, write_md

assert FULL, "j_combined.py is the full-scope section J (set MARRIED_ANALYSIS_SCOPE=full)"
TOPUP_PATHS = os.path.join(BROAD, "topup", "analysis", "data", "b_paths.parquet")  # read only
TOP = ("V0", "V6", "V7")

MARRIED_PERSONA = {
    "income valley": ("newly retired couple", ("IV-1", "IV-2", "IV-3", "IV-5", "IV-7")),
    "Social Security bridge": ("newly retired couple", ("BR-7",)),
    "shortfall risk": ("newly retired couple", ("SR-2", "SR-3")),
    "bracket usage": ("widowed retiree recast as a couple", ("BU-4",)),
}
SINGLE_PERSONA = {
    "bracket usage": ("widowed retiree", ("BU-1", "BU-2", "BU-3", "BU-5")),
    "income valley": ("newly retired couple recast as single", ("IV-4",)),
    "hand-built cases": ("hand-built single cases", ("vcases",)),
}
SV_PERSONA = {
    "bracket usage": ("widowed retiree (BU-4's single original)", ("BU-4",)),
    "income valley": ("newly retired couple recast as single", ("IV-1", "IV-2", "IV-3", "IV-5", "IV-7")),
    "Social Security bridge": ("newly retired couple recast as single", ("BR-7",)),
}
BANDS3 = (("0.1%", 0.001), ("b_m", None), ("0.64%", 0.0064))


def metrics(W, variants, b_m, guard=None):
    """One row of the combined table on the per-path frame W (one row per path, <v>_success/_spending/_heirs,
    owl_success/_spending/_heirs, target; for the guardrail shares V0_pp_*_years and horizon, or `guard`)."""
    r = {"records": int(W.case.str.split("@").str[0].nunique()), "paths": int(len(W))}
    r["owl_fail_pct"] = float(100 * (W.owl_success == 0).mean())
    for v in TOP + ("VS1",):
        if v not in variants or f"{v}_success" not in W:
            continue
        X = W[W[f"{v}_success"].notna()]
        if not len(X):
            continue
        fail = float(100 * (X[f"{v}_success"] == 0).mean())
        r[f"{v}_fail_pct"] = fail
        r[f"{v}_gap_pp"] = fail - float(100 * (X.owl_success == 0).mean())
        for lab, b in BANDS3:
            rf = rule_fail(X, f"{v}_spending", f"{v}_success", b_m if b is None else b)
            r[f"{v}_rule_{lab}"] = int(rf.sum())
            r[f"{v}_rule_per100_{lab}"] = float(100 * rf.sum() / len(X))
        r[f"{v}_rfof_per100_0.1%"] = float(100 * rule_funds_owl_fails(X, f"{v}_success", 0.001).sum() / len(X))
    # guardrail activity of V0: share of path-years
    if guard is not None:
        r.update(guard)
    elif "V0_pp_income_cap_binding_years" in W and "horizon" in W:
        hy = float(W.horizon.sum())
        r["V0_income_cap_binding_pct_py"] = float(100 * W.V0_pp_income_cap_binding_years.sum() / hy)
        if "V0_pp_topup_roth_years" in W:
            r["V0_topup_roth_pct_py"] = float(100 * W.V0_pp_topup_roth_years.sum() / hy)
    # heirs against Owl
    both = (W.V0_success == 1) & (W.owl_success == 1) & (W.owl_heirs > 0)
    r["both_fund_paths"] = int(both.sum())
    r["V0_heirs_gap_both_fund_median_pct"] = float(np.median(100 * (W.V0_heirs[both] / W.owl_heirs[both] - 1))) \
        if both.any() else np.nan
    mo = float(W.owl_heirs.median())
    r["V0_median_heirs_all"] = float(W.V0_heirs.median())
    r["owl_median_heirs_all"] = mo
    r["V0_median_heirs_all_vs_owl_pct"] = float(100 * (W.V0_heirs.median() / mo - 1)) if mo > 0 else np.nan
    return r


def power_rows(label, W, b_m):
    """Power of adoption item 2 on V0's rule failures of the frame W (see the module note)."""
    out = []
    rec = W.case.str.split("@").str[0].to_numpy()
    for blab, b in (("0.1%", 0.001), ("b_m", b_m)):
        rf = rule_fail(W, "V0_spending", "V0_success", b).astype(int)
        per = pd.DataFrame({"rec": rec, "rf": rf}).groupby("rec").rf.agg(["sum", "size"])
        n0 = int(per["sum"].sum())
        est, lo, hi = cluster_boot_fast(per[["sum"]].to_numpy(), per["size"].to_numpy())[0]
        r = {"set": label, "band": blab, "records": int(len(per)), "paths": int(per["size"].sum()), "rule_V0": n0,
             "per100": est, "per100_lo": lo, "per100_hi": hi}
        if n0:
            sh = per["sum"] / n0
            m = float(per["sum"].mean())
            phi = max(1.0, float(per["sum"].var(ddof=1)) / m) if len(per) > 1 and m > 0 else 1.0
            r.update({"records_with_any": int((per["sum"] > 0).sum()), "effective_records": float(1 / (sh ** 2).sum()),
                      "top5_share_pct": float(100 * sh.sort_values(ascending=False).head(5).sum()), "phi": phi})
            for kap in (0.0, 0.1):
                f = 0.25
                for _ in range(200):  # fixed point: f = 0.25 + z80 sqrt(phi (r + k)) / N, r + k = (f + 2 kappa) N
                    f_new = 0.25 + 0.8416 * np.sqrt(phi * (f + 2 * kap) * n0) / n0
                    if abs(f_new - f) < 1e-9:
                        break
                    f = f_new
                kq = int(round(kap * n0))
                rq = int(np.ceil(0.25 * n0)) + kq
                r[f"reduction_for_80pct_power_k{int(100 * kap)}"] = float(f)
                r[f"p_at_exact_25pct_k{int(100 * kap)}"] = binom_two_sided(rq, kq)
        out.append(r)
    return out


def tier2_frame():
    """The Tier 2 couples' per-path V0/V6/V7 against Owl F03 (mc100, 10 scenarios), through t2_summary's loaders."""
    sys.path.insert(0, os.path.join(MARRIED, "analysis_t2"))
    argv = sys.argv
    sys.argv = [argv[0]]  # t2_summary reads its own flags at import; none here
    try:
        import t2_summary as t2
    finally:
        sys.argv = argv
    C, P = t2.load_cells()
    T = t2.load_truth()
    W = t2.wide(P, t2.COUPLES, TOP, t2.grid.BANK_SMALL, t2.SCEN, cols=["success", "spending", "heirs"])
    W = W.merge(T, on=["case", "plan", "scenario", "path"], how="inner", validate="1:1")
    return W


def main():
    b_m = bm()
    rows = []

    def add(household, persona, claim, scope, W, variants, guard=None, note=""):
        for plan in ("both", "optimized", "base"):
            X = W if plan == "both" else W[W.plan == plan]
            if not len(X):
                continue
            g = None
            if guard is not None:
                g = guard(plan)
            r = {"household": household, "persona": persona, "claim": claim, "scope": scope, "plan": plan}
            r.update(metrics(X, variants, b_m, g))
            r["note"] = note
            rows.append(r)

    # ---- single broad run (52), V6/V7 from the top-up run on the same paths (read only)
    S = pd.read_parquet(os.path.join(DATA, "c_side_paths.parquet"))
    tu = pd.read_parquet(TOPUP_PATHS, columns=["case", "plan", "scenario", "path", "V0_success", "V0_spending"]
                         + [f"{v}_{c}" for v in ("V6", "V7") for c in ("success", "spending", "heirs")])
    S = S.merge(tu, on=["case", "plan", "scenario", "path"], how="left", validate="1:1", suffixes=("", "_tu"))
    assert S.V6_success.notna().all() and (S.V0_success == S.V0_success_tu).all() \
        and np.allclose(S.V0_spending, S.V0_spending_tu), "top-up V0 differs from the single side V0"
    add("single", "all", "all", "single broad run (52 records)", S, TOP)
    for claim, (persona, groups) in SINGLE_PERSONA.items():
        add("single", persona, claim, "single broad run: " + ", ".join(groups), S[S.group.isin(groups)], TOP)

    # ---- single versions of the married records (32)
    SV = pd.read_parquet(os.path.join(DATA, "c_sv_paths.parquet"))
    SV["spec"] = SV.case.map(spec_of)
    add("single", "all", "all", "single versions of the married records (32)", SV, TOP)
    for claim, (persona, specs) in SV_PERSONA.items():
        add("single", persona, claim, "single versions: " + ", ".join(specs), SV[SV.spec.isin(specs)], TOP)

    # ---- married M1 (70)
    M = pd.read_parquet(os.path.join(DATA, "c_m1_paths.parquet"))
    M["spec"] = M.case.map(spec_of)
    add("married", "all", "all", "married M1 (70 records)", M, TOP)
    for claim, (persona, specs) in MARRIED_PERSONA.items():
        add("married", persona, claim, "married M1: " + ", ".join(specs), M[M.spec.isin(specs)], TOP)

    # ---- Tier 2 hand-built couples (6)
    T2W = tier2_frame()
    ev = pd.read_csv(os.path.join(TABLES, "T2", "T2_events_v0.csv"))

    def t2_guard(plan):
        e = ev if plan == "both" else ev[ev.plan == plan]
        return {"V0_income_cap_binding_pct_py": float(100 * e.income_cap_binding_py.sum() / e.path_years.sum()),
                "V0_topup_roth_pct_py": float(100 * e.topup_roth_py.sum() / e.path_years.sum())}
    add("married", "hand-built couples", "Tier 2 (two holders)", "Tier 2 couples (6)", T2W, TOP, guard=t2_guard)

    # ---- survivor arms (V0, V7; V6 not run there) and M1 on the base scenario beside them
    cols = ["success", "spending", "heirs", "pp_income_cap_binding_years", "pp_topup_roth_years"]
    arms = {"S2": "p1 dies at 85, everything to p2, need unchanged",
            "S2-60": "as S2, survivor need 60% of the couple's (chi 60)", "S1": "p2 dies at 85, need unchanged"}
    A = paths_wide([r + "@" + a for r in RECORDS for a in arms], ("V0", "V7"), cols, scen=SCEN)
    assert A.owl_spending.notna().all()
    A["arm"] = A.case.str.split("@").str[1]
    A["spec"] = A.case.str.split("@").str[0].map(spec_of)
    s2 = A[A.arm == "S2"]
    note = "V6 not run on the survivor arms"
    add("married, one death", "survivor arm S2", arms["S2"], "S2: IV-1, BU-4 (10 scenarios)",
        s2[s2.spec.isin(["IV-1", "BU-4"])], ("V0", "V7"), note=note)
    add("married, one death", "survivor arm S2", arms["S2"], "S2: all records (base scenario)",
        s2[s2.scenario == "base"], ("V0", "V7"), note=note)
    for a in ("S2-60", "S1"):
        add("married, one death", f"survivor arm {a}", arms[a], f"{a}: all records (base scenario)",
            A[(A.arm == a) & (A.scenario == "base")], ("V0", "V7"), note=note)
    add("married", "all", "all", "married M1 (70 records; base scenario)", M[M.scenario == "base"], TOP)

    J = pd.DataFrame(rows)
    J.insert(5, "b_m", b_m)
    save(J, "J_combined")

    # ---- power of adoption item 2 (section I)
    pw = power_rows("married M1 (70)", M, b_m) + power_rows("single versions (32)", SV, b_m) \
        + power_rows("single broad run (52)", S, b_m) + power_rows("Tier 2 couples (6)", T2W, b_m)
    for spec in ("IV-1", "BU-4", "IV-2", "IV-3", "IV-5", "IV-7", "BR-7", "SR-2", "SR-3"):
        pw += power_rows(f"married M1: {spec}", M[M.spec == spec], b_m)
    PW = pd.DataFrame(pw)
    save(PW, "I_power")

    # ---- J.md
    def show(plan):
        X = J[J.plan == plan]
        T = pd.DataFrame({
            "household": X.household, "persona (claim)": [f"{p} ({c})" if c != "all" else p
                                                         for p, c in zip(X.persona, X.claim)],
            "scope": X.scope, "records": X.records, "paths": X.paths,
            "V0 fail %": X.V0_fail_pct.round(2), "Owl fail %": X.owl_fail_pct.round(2),
            "gap pp": X.V0_gap_pp.round(2),
            "rule/100 0.1%": X["V0_rule_per100_0.1%"].round(3), "rule/100 b_m": X.V0_rule_per100_b_m.round(3),
            "rule/100 0.64%": X["V0_rule_per100_0.64%"].round(3),
            "cap binding % py": X.V0_income_cap_binding_pct_py.round(1),
            "Roth top-up % py": X.V0_topup_roth_pct_py.round(1),
            "V6 gap pp": X.get("V6_gap_pp").round(2), "V7 gap pp": X.V7_gap_pp.round(2),
            "V6 rule/100 0.1%": X.get("V6_rule_per100_0.1%").round(3),
            "V7 rule/100 0.1%": X["V7_rule_per100_0.1%"].round(3),
            "V7 rule/100 b_m": X.V7_rule_per100_b_m.round(3),
            "heirs gap % (both fund, median)": X.V0_heirs_gap_both_fund_median_pct.round(2),
            "median heirs vs Owl % (all paths)": X.V0_median_heirs_all_vs_owl_pct.round(2)})
        return T
    out = ["## J. The combined picture: single and married retirees", "",
           f"V0 against Owl F03 per path, 100 paths per cell; b_m = {100 * b_m:.6f}% (tables_full/B_bm.json). "
           "Rule failure at a band: the rule misses the need by more than the band and Owl funds it by more than the "
           "band. Guardrail columns: V0, share of path-years. Heirs: the median per-path gap of V0's heirs to Owl's "
           "on the paths both fund, and V0's all-path median heirs against Owl's all-path median. V6 and V7 break "
           "Roth last and are reported, not adoptable. V6 was not run on the survivor arms. Source: "
           "tables_full/J_combined.csv.", ""]
    for plan in ("both", "optimized", "base"):
        out += [f"Plan: {plan}", "", md(show(plan), default="{:g}"), ""]
    # (final) the one-holder caveat: every M1 couple holds all money on p1; the Tier 2 couples hold money on both
    # spouses, and their nearest single comparison is the hand-built single cases (vcases)
    t2r = J[J.scope.str.startswith("Tier 2")].set_index("plan")
    vcr = J[J.scope == "single broad run: vcases"].set_index("plan")
    m1r = J[J.scope == "married M1 (70 records)"].set_index("plan")
    cmp_ = "; ".join(f"{pl}: Tier 2 {t2r.at[pl, 'V0_rule_per100_0.1%']:.3f} (gap {t2r.at[pl, 'V0_gap_pp']:.2f} pp) "
                     f"against hand-built singles {vcr.at[pl, 'V0_rule_per100_0.1%']:.3f} "
                     f"({vcr.at[pl, 'V0_gap_pp']:.2f}) and M1 couples {m1r.at[pl, 'V0_rule_per100_0.1%']:.3f} "
                     f"({m1r.at[pl, 'V0_gap_pp']:.2f})" for pl in ("both", "optimized", "base"))
    out += ["One holder against two: every M1 couple holds all money on p1 (one holder, joint brackets). The six "
            "Tier 2 couples hold money on both spouses; their nearest single comparison is the hand-built single "
            f"cases. V0 rule failures per 100 paths at 0.1%: {cmp_}.", ""]
    out += ["Power of adoption item 2 on V0's rule failures (tables_full/I_power.csv): the smallest true reduction a "
            "candidate needs for an 80% chance to pass item 2, if it breaks no path (k0) or 10% of N (k10); phi "
            "inflates the variance for the per-record concentration.", "", md(PW, default="{:.3g}"), ""]
    write_md("J", "\n".join(out))


if __name__ == "__main__":
    main()
