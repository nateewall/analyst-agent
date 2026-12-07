"""D and F. The seven figures: the ablations against V0 and against Owl (D), V0 against Owl (F), and whether
the rule keeps the optimized plan's edge over the base plan (G).

Units of a difference: success, shortfall severity and the three stress risks in percentage points;
sustainable spending (p10) in % of the need; median heirs in % of the reference's median heirs, only on cells
where both sides fund at least 55% of paths (below that the median path leaves 0 and the ratio is meaningless).
Owl: F03 truth on mc100. On the three stress scenarios Owl's cell has success, p10 and median heirs only.
Writes tables/D_*.csv, F_*.csv, G_*.csv and D.md, F.md, G.md.
"""

import numpy as np
import pandas as pd

from common import FIG_SHORT, FIGS, GROUPS, PLANS, SCEN, SCEN_SHORT, STRESS_SCEN, load, md, save, write_md

KEYS = ["case", "group", "plan", "scenario"]
HEIRS_MIN = 0.55


def diffs(a, b, target, suffix):
    """a - b, per figure, in the units above."""
    out = {}
    for f in FIGS:
        x, y = a[f"fig_{f}"], b[f"fig_{f}"]
        if f == "sustainable_spending":
            out[f] = 100 * (x - y) / target
        elif f == "median_net_to_heirs":
            ok = (a["fig_probability_of_success"] >= HEIRS_MIN) & (b["fig_probability_of_success"] >= HEIRS_MIN) & (y > 0)
            out[f] = np.where(ok, 100 * (x - y) / np.where(y > 0, y, 1), np.nan)
        else:
            out[f] = 100 * (x - y)
    return pd.DataFrame(out).add_suffix(suffix)


def load_frames():
    c = load("cells")
    c = c[(c.status == "ok") & c.scenario.isin(SCEN)]
    t = load("truth_cells")
    t = t[(t.status == "ok") & (t.cfg == "F03") & t.scenario.isin(SCEN)]
    figs = [f"fig_{f}" for f in FIGS]
    owl = t[["case", "plan", "scenario", *figs]].copy()
    for f in ("shortfall_severity", "healthcare_risk", "early_retirement_risk", "inflation_risk"):
        owl.loc[owl.scenario.isin(STRESS_SCEN), f"fig_{f}"] = np.nan
    return c, owl


def summarize(df, by, cols):
    g = df.groupby(by)[cols]
    m = g.mean().add_suffix("|mean")
    a = g.agg(lambda x: np.nanmean(np.abs(x))).add_suffix("|mean_abs")
    w = g.agg(lambda x: x.iloc[np.nanargmax(np.abs(x.values))] if x.notna().any() else np.nan).add_suffix("|worst")
    return pd.concat([m, a, w], axis=1).reset_index()


def main():
    c, owl = load_frames()
    small = c[c.bank == "mc100"]
    v0 = small[small.variant == "V0"].set_index(["case", "plan", "scenario"])
    ow = owl.set_index(["case", "plan", "scenario"]).reindex(v0.index)
    # ---------------- F: V0 against Owl
    F = pd.concat([v0[["group", "target"]], diffs(v0, ow, v0.target, "")], axis=1).reset_index()
    save(F, "F_v0_minus_owl_by_cell")
    fs = summarize(F, ["plan", "scenario"], list(FIGS))
    fg = summarize(F, ["plan", "group"], list(FIGS))
    fa = summarize(F, ["plan"], list(FIGS))
    save(fs, "F_by_scenario")
    save(fg, "F_by_group")
    save(fa, "F_all")
    out = ["## F. Rule V0 against Owl on the seven figures (mc100, 52 cases, 10 distinct scenarios)", "",
           "Each cell: mean signed difference (rule minus Owl) / mean absolute difference / worst. Units: points for "
           "success, shortfall severity and the stress risks; % of the need for p10 spending; % of Owl's for "
           "median heirs. Stress scenarios: Owl reports success, p10 and heirs only. Sources: "
           "tables/F_all.csv, F_by_group.csv, F_by_scenario.csv.", ""]

    def fmt(df, first):
        rows = []
        for _, r in df.iterrows():
            row = {k: r[k] for k in first}
            for f in FIGS:
                if np.isnan(r[f"{f}|mean"]):
                    row[FIG_SHORT[f]] = "-"
                else:
                    row[FIG_SHORT[f]] = f"{r[f'{f}|mean']:+.2f} / {r[f'{f}|mean_abs']:.2f} / {r[f'{f}|worst']:+.1f}"
            rows.append(row)
        return md(pd.DataFrame(rows))

    out += [fmt(fa, ["plan"]), ""]
    fg["group"] = pd.Categorical(fg.group, GROUPS, ordered=True)
    out += ["By group:", "", fmt(fg.sort_values(["plan", "group"]), ["plan", "group"]), ""]
    fs["scenario"] = pd.Categorical(fs.scenario, SCEN, ordered=True)
    fs = fs.sort_values(["plan", "scenario"])
    fs["scenario"] = fs.scenario.map(SCEN_SHORT)
    out += ["By scenario:", "", fmt(fs, ["plan", "scenario"]), ""]
    print(write_md("F", "\n".join(out)))

    # ---------------- D: ablations against V0 and against Owl
    rows_v, rows_o = [], []
    for var in ("V1", "V2", "V3", "V4", "V5"):
        a = small[small.variant == var].set_index(["case", "plan", "scenario"])
        b = v0.reindex(a.index)
        o = ow.reindex(a.index)
        dv = pd.concat([a[["group", "target"]], diffs(a, b, a.target, "")], axis=1).reset_index()
        dv["variant"] = var
        do = pd.concat([a[["group", "target"]], diffs(a, o, a.target, "")], axis=1).reset_index()
        do["variant"] = var
        rows_v.append(dv)
        rows_o.append(do)
    DV = pd.concat(rows_v, ignore_index=True)
    DO = pd.concat(rows_o, ignore_index=True)
    # V0 vs Owl as a reference row
    F2 = F.copy()
    F2["variant"] = "V0"
    DO = pd.concat([F2, DO], ignore_index=True)
    save(DV, "D_variant_minus_v0_by_cell")
    save(DO, "D_variant_minus_owl_by_cell")
    out = ["## D. Ablations on the seven figures (mc100, 52 cases, 10 distinct scenarios)", "",
           "V1 no income cap; V2 Roth before HSA in the top-up; V3 no HSA cap; V4 no conversions (optimized plan "
           "only); V5 fixed real dollars instead of shares (no income cap). Units as in F.", ""]
    for name, D, ref in (("V0", DV, "variant minus V0"), ("Owl", DO, "variant minus Owl")):
        s = summarize(D, ["variant"], list(FIGS))
        save(s, f"D_all_vs_{name}")
        rows = []
        for _, r in s.iterrows():
            row = {"variant": r.variant}
            for f in FIGS:
                row[FIG_SHORT[f]] = "-" if np.isnan(r[f"{f}|mean"]) else \
                    f"{r[f'{f}|mean']:+.2f} / {r[f'{f}|mean_abs']:.2f} / {r[f'{f}|worst']:+.1f}"
            rows.append(row)
        out += [f"All groups and scenarios, both plans ({ref}; mean / mean abs / worst). "
                f"Source: tables/D_all_vs_{name}.csv.", "", md(pd.DataFrame(rows)), ""]
    # by group and by scenario, success and p10 and heirs only, vs V0 and vs Owl
    for name, D in (("V0", DV), ("Owl", DO)):
        for by in ("group", "scenario"):
            s = D.groupby(["variant", by])[list(FIGS)].mean().reset_index()
            save(s, f"D_{by}_vs_{name}")
            piv = []
            keys = GROUPS if by == "group" else SCEN
            for k in keys:
                row = {by: k if by == "group" else SCEN_SHORT[k]}
                for var in sorted(s.variant.unique()):
                    x = s[(s.variant == var) & (s[by] == k)]
                    if len(x):
                        x = x.iloc[0]
                        row[var] = (f"{x.probability_of_success:+.2f} / {x.sustainable_spending:+.2f} / "
                                    f"{x.median_net_to_heirs:+.2f}")
                piv.append(row)
            out += [f"By {by}, against {name}: success (points) / p10 (% of need) / median heirs (%), mean over "
                    f"cells. All seven figures are in tables/D_{by}_vs_{name}.csv.", "", md(pd.DataFrame(piv)), ""]
    # path-level: how many paths each variant funds that V0 fails and the reverse (mc100)
    p = load("paths_mc100", columns=["case", "plan", "scenario", "variant", "path", "success"])
    p = p[p.scenario.isin(SCEN)]
    base = p[p.variant == "V0"].rename(columns={"success": "s0"}).drop(columns="variant")
    pr = []
    for var in ("V1", "V2", "V3", "V4", "V5"):
        x = p[p.variant == var].merge(base, on=["case", "plan", "scenario", "path"])
        pr.append({"variant": var, "paths": len(x), "funds_where_V0_fails": int(((x.success == 1) & (x.s0 == 0)).sum()),
                   "fails_where_V0_funds": int(((x.success == 0) & (x.s0 == 1)).sum())})
    pr = pd.DataFrame(pr)
    save(pr, "D_path_flips_vs_v0")
    out += ["Paths that change outcome against V0 (mc100, both plans, 10 scenarios). "
            "Source: tables/D_path_flips_vs_v0.csv.", "", md(pr), ""]
    # 1,000 paths, base scenario
    big = c[(c.bank == "s1001x1000") & (c.scenario == "base")]
    b0 = big[big.variant == "V0"].set_index(["case", "plan", "scenario"])
    rows = []
    for var in ("V1", "V2", "V3", "V4", "V5"):
        a = big[big.variant == var].set_index(["case", "plan", "scenario"])
        d = diffs(a, b0.reindex(a.index), a.target, "")
        row = {"variant": var, "cells": len(a)}
        for f in ("probability_of_success", "sustainable_spending", "median_net_to_heirs", "shortfall_severity"):
            row[FIG_SHORT[f]] = f"{np.nanmean(d[f]):+.2f} / {np.nanmean(np.abs(d[f])):.2f}"
        rows.append(row)
    save(pd.DataFrame(rows), "D_1000_base_vs_v0")
    out += ["1,000 paths, base scenario, variant minus V0 (mean / mean abs). Source: tables/D_1000_base_vs_v0.csv.",
            "", md(pd.DataFrame(rows)), ""]
    print(write_md("D", "\n".join(out)))

    # ---------------- G: the optimized plan's edge over the base plan, rule against Owl
    def edge(frame):
        o = frame[frame.plan == "optimized"].set_index(["case", "scenario"])
        b = frame[frame.plan == "base"].set_index(["case", "scenario"]).reindex(o.index)
        e = pd.DataFrame({"success_pp": 100 * (o.fig_probability_of_success - b.fig_probability_of_success),
                          "p10_pct_need": 100 * (o.fig_sustainable_spending - b.fig_sustainable_spending) /
                          o.target if "target" in o else np.nan,
                          "heirs_pct": np.where((b.fig_probability_of_success >= HEIRS_MIN) & (
                              o.fig_probability_of_success >= HEIRS_MIN), 100 * (
                              o.fig_median_net_to_heirs / b.fig_median_net_to_heirs.where(
                                  b.fig_median_net_to_heirs > 0) - 1), np.nan)})
        return e

    tg = c[["case", "target"]].drop_duplicates("case").set_index("case").target
    ow2 = owl.copy()
    ow2["target"] = ow2.case.map(tg)
    er = edge(small[small.variant == "V0"]).add_prefix("rule_")
    eo = edge(ow2).add_prefix("owl_")
    E = pd.concat([er, eo], axis=1).reset_index()
    E["group"] = E.case.map(dict(zip(c.case, c.group, strict=False)))
    save(E, "G_edge_by_cell")
    rows = []
    for gr in GROUPS:
        for sc in SCEN:
            x = E[(E.group == gr) & (E.scenario == sc)]
            rows.append({"group": gr, "scenario": SCEN_SHORT[sc],
                         "success rule / Owl (pp)": f"{x.rule_success_pp.mean():+.2f} / {x.owl_success_pp.mean():+.2f}",
                         "p10 rule / Owl (% need)": f"{x.rule_p10_pct_need.mean():+.2f} / {x.owl_p10_pct_need.mean():+.2f}",
                         "heirs rule / Owl (%)": f"{x.rule_heirs_pct.mean():+.2f} / {x.owl_heirs_pct.mean():+.2f}",
                         "heirs cells": int(x.rule_heirs_pct.notna().sum())})
    G = pd.DataFrame(rows)
    save(G, "G_edge_group_scenario")
    agg = E.groupby("group")[["rule_success_pp", "owl_success_pp", "rule_p10_pct_need", "owl_p10_pct_need",
                              "rule_heirs_pct", "owl_heirs_pct"]].mean().reindex(GROUPS).reset_index()
    save(agg, "G_edge_group")
    out = ["## G. Does the rule keep the optimized plan's edge? (optimized minus base plan, mc100)", "",
           "Mean over cases and the 10 scenarios. Source: tables/G_edge_group.csv.", "",
           md(agg, floatfmt={k: "{:+.2f}" for k in agg.columns if k != "group"}), "",
           "By group and scenario. Source: tables/G_edge_group_scenario.csv.", "", md(G), ""]
    print(write_md("G", "\n".join(out)))


if __name__ == "__main__":
    main()
