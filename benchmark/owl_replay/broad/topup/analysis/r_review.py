"""R. Tables added at the review stage, one per verifier finding that needed a number the earlier tables did not
give. Reads topup/analysis/data/ (cells.parquet, b_paths.parquet), tables written earlier in run_all.sh
(F_edge_by_cell.csv, F_minus_v0_by_cell.csv, F_minus_owl_by_cell.csv, D_heirs_rate_by_case.csv) and
topup/checks/out/meanpath_v0_v6_v7.json. Runs no replay and no Owl solve. 100 paths and 10 scenarios unless a
table says otherwise. Writes tables/R_*.csv and R.md.

- R_roth_ahead_shares       Roth drawn while pre-tax was left, as a share of top-up years and of Roth top-up years
- R_heirs_floor             mean and median of the median-heirs change over cells, at success floors 55% to 70%
- R_edge_heirs              optimized-minus-base heirs edge: mean and median over cells, by group, two floors
- R_edge_vcases_top         the vcases cells that drive V7's mean heirs edge above V0's
- R_band_fate               V0's rule failures at each band: funded, still rule, now tie, under V7 and V6;
                            and the variant's rescues of V0 failures that V0 missed by more than the band
- R_flip_profile            rescues and breaks: last-year-only share, worst-year spending, sustainable gap
- R_bu5r0                   BU-5_r0's V0 rule failures, split by whether V7 funds them
- R_severity                shortfall severity: paths both fail, and a per-cell split of V7 minus V0
- R_heirs_rate              heirs' tax rate at which V7's mean heirs gain against V0 would vanish
- R_strict_counts           heirs and tax higher/lower path counts, strict sign against the tables' tolerances
- R_roth_share_end          Roth share of the end balance: pooled dollars and mean of each path's share
- R_figure_extremes         per figure: cells, mean, min and max of the per-cell difference
- R_meanpath_v7_vs_v6       mean-path rows where V7's heirs differ from V6's
"""

import json
import os

import numpy as np
import pandas as pd

from tu_common import DATA, GROUPS, SCEN, TABLES, TOPUP, md, save, write_md

K3 = ["case", "plan", "scenario"]
BANDS = (0.001, 0.002, 0.0031, 0.0064)


def bname(b):
    return f"{100 * b:g}%"


def roth_ahead(c):
    ev = ("roth_while_pretax_left", "topup_roth", "topup_any")
    rows = []
    for keys, x in pd.concat([c.assign(group="all"), c]).groupby(["variant", "bank", "group"]):
        for plan, y in pd.concat([x.assign(plan="both"), x]).groupby("plan"):
            r = dict(zip(["variant", "bank", "group"], keys, strict=True))
            r["plan"] = plan
            r["path_years"] = int(y.py_total.sum())
            for e in ev:
                r[f"{e}_py"] = int(y[f"ev_{e}_py"].sum())
                r[f"{e}_usd"] = float(y[f"ev_{e}_usd"].sum())
            r["topup_roth_pct_of_path_years"] = 100 * r["topup_roth_py"] / r["path_years"]
            r["topup_any_pct_of_path_years"] = 100 * r["topup_any_py"] / r["path_years"]
            r["rwpl_pct_of_topup_years"] = 100 * r["roth_while_pretax_left_py"] / max(r["topup_any_py"], 1)
            r["rwpl_pct_of_roth_topup_years"] = 100 * r["roth_while_pretax_left_py"] / max(r["topup_roth_py"], 1)
            r["rwpl_pct_of_roth_topup_usd"] = 100 * r["roth_while_pretax_left_usd"] / max(r["topup_roth_usd"], 1)
            rows.append(r)
    R = pd.DataFrame(rows)
    R["group"] = pd.Categorical(R.group, ["all"] + GROUPS, ordered=True)
    return R.sort_values(["bank", "variant", "group", "plan"]).reset_index(drop=True)


def heirs_floor(c):
    small = c[c.bank == "mc100"]
    V = {v: small[small.variant == v].set_index(K3) for v in ("V0", "V6", "V7")}
    idx = V["V0"].index
    grp = V["V0"].group
    rows = []
    for v in ("V6", "V7"):
        a, b = V[v].reindex(idx), V["V0"]
        y = b.fig_median_net_to_heirs
        d = 100 * (a.fig_median_net_to_heirs - y) / y.where(y > 0)
        for floor in (0.55, 0.60, 0.65, 0.70):
            ok = (a.fig_probability_of_success >= floor) & (b.fig_probability_of_success >= floor) & (y > 0)
            for g in ["all"] + GROUPS:
                m = ok & ((grp == g) if g != "all" else True)
                x = d[m]
                rows.append({"variant": v, "floor": floor, "group": g, "cells": int(m.sum()),
                             "mean_pct": x.mean(), "median_pct": x.median(),
                             "cells_over_50pct_abs": int((x.abs() > 50).sum()), "max_pct": x.max(),
                             "min_pct": x.min()})
    return pd.DataFrame(rows)


def edge_heirs(c, E):
    """Mean and median over cells of the optimized-minus-base heirs edge, at the tables' 55% floor (as
    F_edge_by_cell.csv) and at a 70% floor (both plans of that variant fund at least 70% of paths)."""
    small = c[c.bank == "mc100"].set_index(["variant", *K3]).fig_probability_of_success
    t = pd.read_parquet(f"{DATA}/truth_cells.parquet")
    t = t[(t.status == "ok") & t.scenario.isin(SCEN)].set_index(K3).fig_probability_of_success
    rows = []
    for name in ("V0", "V6", "V7", "Owl"):
        col = f"{name}_heirs_pct"
        for floor in (0.55, 0.70):
            if name == "Owl":
                so = t.reindex(pd.MultiIndex.from_arrays([E.case, ["optimized"] * len(E), E.scenario])).to_numpy()
                sb = t.reindex(pd.MultiIndex.from_arrays([E.case, ["base"] * len(E), E.scenario])).to_numpy()
            else:
                so = small.reindex(pd.MultiIndex.from_arrays([[name] * len(E), E.case, ["optimized"] * len(E),
                                                              E.scenario])).to_numpy()
                sb = small.reindex(pd.MultiIndex.from_arrays([[name] * len(E), E.case, ["base"] * len(E),
                                                              E.scenario])).to_numpy()
            ok = E[col].notna().to_numpy() & (so >= floor) & (sb >= floor)
            for g in ["all"] + GROUPS:
                m = ok & ((E.group == g).to_numpy() if g != "all" else True)
                x = E.loc[m, col]
                rows.append({"who": name, "floor": floor, "group": g, "cells": int(m.sum()), "mean_pct": x.mean(),
                             "median_pct": x.median()})
    return pd.DataFrame(rows)


def edge_vcases_top(c, E):
    """The vcases cells that move V7's mean heirs edge most against V0's (V7 edge minus V0 edge), with both
    plans' success and median heirs under V0 and V7, and each cell's share of the mean gap."""
    v = E[E.group == "vcases"].copy()
    v["V7_minus_V0_edge_pct"] = v.V7_heirs_pct - v.V0_heirs_pct
    n = int(v.V7_minus_V0_edge_pct.notna().sum())
    gap = v.V7_heirs_pct.mean() - v.V0_heirs_pct.mean()
    top = v.sort_values("V7_minus_V0_edge_pct", ascending=False).head(6)
    small = c[c.bank == "mc100"].set_index(["variant", *K3])
    rows = []
    for _, r in top.iterrows():
        row = {"case": r.case, "scenario": r.scenario, "V0_edge_pct": r.V0_heirs_pct, "V7_edge_pct": r.V7_heirs_pct,
               "V6_edge_pct": r.V6_heirs_pct, "Owl_edge_pct": r.Owl_heirs_pct,
               "V7_minus_V0_edge_pct": r.V7_minus_V0_edge_pct,
               "contribution_to_mean_gap_pts": r.V7_minus_V0_edge_pct / n}
        for v_ in ("V0", "V7"):
            for plan in ("base", "optimized"):
                s = small.loc[(v_, r.case, plan, r.scenario)]
                row[f"{v_}_{plan}_success"] = s.fig_probability_of_success
                row[f"{v_}_{plan}_median_heirs"] = s.fig_median_net_to_heirs
        rows.append(row)
    T = pd.DataFrame(rows)
    T["cells_in_mean"] = n
    T["mean_gap_V7_minus_V0_pts"] = gap
    return T


def band_fate(W):
    rows = []
    for b in BANDS:
        c0 = W[f"V0_cls_{bname(b)}"]
        r0 = c0 == "rule"
        r = {"band": bname(b), "V0_rule_failures": int(r0.sum())}
        for v in ("V7", "V6"):
            cv = W[f"{v}_cls_{bname(b)}"]
            r[f"{v}_funds"] = int((r0 & (W[f"{v}_success"] == 1)).sum())
            r[f"{v}_still_rule"] = int((r0 & (cv == "rule")).sum())
            r[f"{v}_now_tie"] = int((r0 & (cv == "tie")).sum())
            r[f"{v}_rule_failures_own"] = int((cv == "rule").sum())
            r[f"{v}_rule_own_from_V0_rule"] = int(((cv == "rule") & r0).sum())
            r[f"{v}_rule_own_from_V0_tie"] = int(((cv == "rule") & (c0 == "tie")).sum())
            r[f"{v}_rule_own_from_V0_funded"] = int(((cv == "rule") & (W.V0_success == 1)).sum())
            resc = (W.V0_success == 0) & (W[f"{v}_success"] == 1)
            r[f"{v}_rescues"] = int(resc.sum())
            r[f"{v}_rescues_V0_short_more_than_band"] = int((resc & (W.V0_rule_margin > b)).sum())
        r["V0_rule_minus_V7_rule"] = r["V0_rule_failures"] - r["V7_rule_failures_own"]
        r["V0_rule_minus_V6_rule"] = r["V0_rule_failures"] - r["V6_rule_failures_own"]
        rows.append(r)
    return pd.DataFrame(rows)


def flip_profile(W):
    rows = []
    for v in ("V7", "V6"):
        sets = {"rescues (V0 fails, variant funds)": ((W.V0_success == 0) & (W[f"{v}_success"] == 1), "V0"),
                "breaks (V0 funds, variant fails)": ((W.V0_success == 1) & (W[f"{v}_success"] == 0), v)}
        for name, (m, who) in sets.items():
            x = W[m]
            last = x[f"{who}_first_fail_year"] == x.horizon - 1
            rows.append({"variant": v, "set": name, "failing_rule": who, "paths": len(x),
                         "first_fail_in_last_year": int(last.sum()),
                         "first_fail_in_last_year_pct": 100 * last.mean(),
                         "worst_year_spend_pct_of_need_median": 100 * x[f"{who}_min_spend_ratio"].median(),
                         "worst_year_spend_pct_of_need_min": 100 * x[f"{who}_min_spend_ratio"].min(),
                         "sustainable_gap_pct_median": 100 * x[f"{who}_rule_margin"].median(),
                         "sustainable_gap_pct_max": 100 * x[f"{who}_rule_margin"].max(),
                         "owl_margin_pct_median": 100 * x.owl_margin.median()})
    return pd.DataFrame(rows)


def bu5r0(W):
    x = W[(W.case == "BU-5_r0") & (W.cls0 == "rule")]
    rows = []
    for name, y in (("V7 funds", x[x.V7_success == 1]), ("V7 fails", x[x.V7_success == 0]), ("all", x)):
        t = y.target
        rows.append({"set": name, "paths": len(y), "V6_funds": int((y.V6_success == 1).sum()),
                     "V0_short_pct_median": 100 * y.V0_rule_margin.median(),
                     "owl_over_pct_median": 100 * y.owl_margin.median(),
                     "V0_pretax_over_cap_yrs_need_median": (y.V0_pp_topup_pretax_over_cap_usd / t).median(),
                     "V7_roth_while_pretax_left_yrs_need_median": (y.V7_pp_roth_while_pretax_left_usd / t).median(),
                     "V7_pretax_over_cap_yrs_need_median": (y.V7_pp_topup_pretax_over_cap_usd / t).median(),
                     "tax_V0_minus_V7_yrs_median": ((y.V0_lifetime_tax - y.V7_lifetime_tax) / t).median(),
                     "tax_V0_minus_V6_yrs_median": ((y.V0_lifetime_tax - y.V6_lifetime_tax) / t).median()})
    return pd.DataFrame(rows)


def severity(W, c):
    """Shortfall per failing path = clip((need - spending) / need, 0, 1), as rules.figures_v; severity = its
    median over a cell's failing paths (0 if none). Per cell: V7 minus V0 = composition + same paths, where
    composition = V0's median shortfall over V7's failing set (0 for paths V0 funds) minus V0's own severity,
    and same paths = V7's severity minus that."""
    W = W.copy()
    for v in ("V0", "V7"):
        W[f"{v}_sf"] = np.where(W[f"{v}_success"] == 1, 0.0, np.clip(1 - W[f"{v}_spending"] / W.target, 0, 1))
    both = W[(W.V0_success == 0) & (W.V7_success == 0)]
    d = 100 * (both.V7_sf - both.V0_sf)
    rows = [{"measure": "paths both V0 and V7 fail", "value": len(both)},
            {"measure": "V7 shortfall smaller, paths", "value": int((d < 0).sum())},
            {"measure": "V7 shortfall larger, paths", "value": int((d > 0).sum())},
            {"measure": "V7 minus V0 shortfall, mean, points", "value": d.mean()}]

    def med(s, m):
        return float(np.median(s[m])) if m.any() else 0.0

    cel = []
    for k, x in W.groupby(K3):
        f0, f7 = (x.V0_success == 0).to_numpy(), (x.V7_success == 0).to_numpy()
        s0, s7 = med(x.V0_sf.to_numpy(), f0), med(x.V7_sf.to_numpy(), f7)
        s0_on7 = med(x.V0_sf.to_numpy(), f7)
        cel.append({**dict(zip(K3, k, strict=True)), "sev_V0": 100 * s0, "sev_V7": 100 * s7,
                    "composition": 100 * (s0_on7 - s0), "same_paths": 100 * (s7 - s0_on7)})
    C = pd.DataFrame(cel)
    small = c[(c.bank == "mc100") & c.variant.isin(["V0", "V7"])].set_index(["variant", *K3]).fig_shortfall_severity
    chk0 = (C.sev_V0 - 100 * small.loc["V0"].reindex(pd.MultiIndex.from_frame(C[K3])).to_numpy()).abs().max()
    chk7 = (C.sev_V7 - 100 * small.loc["V7"].reindex(pd.MultiIndex.from_frame(C[K3])).to_numpy()).abs().max()
    rows += [{"measure": "cells", "value": len(C)},
             {"measure": "per cell V7 minus V0 severity, mean, points", "value": (C.sev_V7 - C.sev_V0).mean()},
             {"measure": "per cell composition part, mean, points", "value": C.composition.mean()},
             {"measure": "per cell same-paths part, mean, points", "value": C.same_paths.mean()},
             {"measure": "check: largest gap to the cells' stored V0 severity, points", "value": chk0},
             {"measure": "check: largest gap to the cells' stored V7 severity, points", "value": chk7}]
    return pd.DataFrame(rows)


def heirs_rate(W):
    """heirs = end balance - rate x (pre-tax + HSA) on funded paths (D_heirs_rate_by_case.csv: 0.30 everywhere).
    With the paths and plans fixed, V7 minus V0 heirs at a rate r = gross - r x d_ph, so the gain vanishes at
    r* = gross / d_ph (when d_ph > 0)."""
    F = W[(W.V0_success == 1) & (W.V6_success == 1) & (W.V7_success == 1)]
    rate = pd.read_csv(os.path.join(TABLES, "D_heirs_rate_by_case.csv")).set_index("case").heirs_rate
    rows = []
    for (g, plan), x in pd.concat([F.assign(group="all"), F]).groupby(["group", "plan"]):
        t = x.target
        bal = {v: sum(x[f"{v}_end_{a}"] for a in ("taxable", "pretax", "roth", "hsa")) for v in ("V0", "V7")}
        gross = ((bal["V7"] - bal["V0"]) / t).mean()
        d_ph = ((x.V7_end_pretax + x.V7_end_hsa - x.V0_end_pretax - x.V0_end_hsa) / t).mean()
        h = ((x.V7_heirs - x.V0_heirs) / t).mean()
        r = rate.reindex(x.case).to_numpy()
        rows.append({"group": g, "plan": plan, "paths": len(x), "rate_used_min": r.min(), "rate_used_max": r.max(),
                     "heirs_diff_mean_yrs": h, "gross_end_balance_diff_mean_yrs": gross,
                     "pretax_plus_hsa_diff_mean_yrs": d_ph,
                     "break_even_rate": gross / d_ph if d_ph > 0 else np.nan,
                     "check_heirs_at_used_rate": gross - float(np.mean(r)) * d_ph})
    R = pd.DataFrame(rows)
    R["group"] = pd.Categorical(R.group, ["all"] + GROUPS, ordered=True)
    return R.sort_values(["plan", "group"]).reset_index(drop=True)


def strict_counts(W):
    rows = []
    F = W[(W.V0_success == 1) & (W.V6_success == 1) & (W.V7_success == 1)]
    for (g, plan), x in pd.concat([F.assign(group="all"), F]).groupby(["group", "plan"]):
        d = x.V7_heirs - x.V0_heirs
        rows.append({"measure": "V7 heirs vs V0, paths all three fund", "group": g, "plan": plan,
                     "higher_by_more_than_1usd": int((d > 1).sum()), "lower_by_more_than_1usd": int((d < -1).sum()),
                     "higher_strict": int((d > 0).sum()), "lower_strict": int((d < 0).sum())})
    for v in ("V6", "V7"):
        x = W[(W.V0_success == 1) & (W[f"{v}_success"] == 1)]
        dt = (x[f"{v}_lifetime_tax"] - x.V0_lifetime_tax) / x.target
        rows.append({"measure": f"{v} lifetime tax vs V0, paths both fund", "group": "all", "plan": "both",
                     "higher_by_more_than_1e-6_yrs": int((dt > 1e-6).sum()),
                     "lower_by_more_than_1e-6_yrs": int((dt < -1e-6).sum()),
                     "higher_strict": int((dt > 0).sum()), "lower_strict": int((dt < 0).sum())})
    R = pd.DataFrame(rows)
    return R[R.group.isin(["all", "vcases", "IV-4"])].reset_index(drop=True)


def roth_share_end(W):
    F = W[(W.V0_success == 1) & (W.V6_success == 1) & (W.V7_success == 1)]
    rows = []
    for plan, x in F.groupby("plan"):
        r = {"plan": plan, "paths": len(x)}
        for v in ("V0", "V7", "V6"):
            tot = sum(x[f"{v}_end_{a}"] for a in ("taxable", "pretax", "roth", "hsa"))
            r[f"{v}_pooled_pct"] = 100 * x[f"{v}_end_roth"].sum() / tot.sum()
            r[f"{v}_mean_of_paths_pct"] = 100 * (x[f"{v}_end_roth"] / tot.where(tot > 0)).mean()
        rows.append(r)
    return pd.DataFrame(rows)


def figure_extremes():
    rows = []
    for ref in ("V0", "Owl"):
        D = pd.read_csv(os.path.join(TABLES, f"F_minus_{ref.lower()}_by_cell.csv"))
        for v, x in D.groupby("variant"):
            for f in ("probability_of_success", "sustainable_spending", "median_net_to_heirs", "shortfall_severity",
                      "healthcare_risk", "early_retirement_risk", "inflation_risk"):
                s = x[f].dropna()
                rows.append({"against": ref, "variant": v, "figure": f,
                             "cells": len(s), "mean": s.mean(), "median": s.median(), "min": s.min(),
                             "max": s.max()})
    return pd.DataFrame(rows)


def meanpath_v7_vs_v6():
    m = json.load(open(os.path.join(TOPUP, "checks", "out", "meanpath_v0_v6_v7.json")))
    R = pd.DataFrame(m["rows"])
    h = R.pivot_table(index=["case", "plan"], columns="variant", values="heirs_rule").reset_index()
    h["V7_minus_V6"] = h.V7 - h.V6
    return h[h.V7_minus_V6.abs() > 0.005].reset_index(drop=True), h


def main():
    c = pd.read_parquet(f"{DATA}/cells.parquet")
    c = c[(c.status == "ok") & c.scenario.isin(SCEN)]
    W = pd.read_parquet(f"{DATA}/b_paths.parquet")
    E = pd.read_csv(os.path.join(TABLES, "F_edge_by_cell.csv"))
    out = ["## R. Tables added at the review stage", ""]
    T = {}
    T["R_roth_ahead_shares"] = roth_ahead(c)
    T["R_heirs_floor"] = heirs_floor(c)
    T["R_edge_heirs"] = edge_heirs(c, E)
    T["R_edge_vcases_top"] = edge_vcases_top(c, E)
    T["R_band_fate"] = band_fate(W)
    T["R_flip_profile"] = flip_profile(W)
    T["R_bu5r0"] = bu5r0(W)
    T["R_severity"] = severity(W, c)
    T["R_heirs_rate"] = heirs_rate(W)
    T["R_strict_counts"] = strict_counts(W)
    T["R_roth_share_end"] = roth_share_end(W)
    T["R_figure_extremes"] = figure_extremes()
    mp, allrows = meanpath_v7_vs_v6()
    T["R_meanpath_v7_vs_v6"] = mp
    for name, df in T.items():
        save(df, name)
        out += [f"### {name}", "", f"Source: tables/{name}.csv.", "", md(df, default="{:.4g}"), ""]
    out += [f"Mean-path rows compared for V7 against V6: {len(allrows)}; rows that differ by more than half a cent: "
            f"{len(mp)}.", ""]
    print(write_md("R", "\n".join(out)))


if __name__ == "__main__":
    main()
