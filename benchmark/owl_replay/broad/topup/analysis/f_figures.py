"""F. The seven figures for V6 and V7 against V0 and against Owl F03 (V0 against Owl as the reference row), the
optimized-minus-base edge, and lifetime tax and heirs per path against V0 in years of the need.

Units of a difference (as broad/analysis/df_figures.py): success, shortfall severity and the three stress risks in
percentage points; sustainable spending (p10) in % of the need; median heirs in % of the reference's median heirs,
only on cells where both sides fund at least 55% of paths. On the three stress scenarios Owl reports success, p10
and heirs only. Each summary: mean / mean absolute / worst (largest absolute) over cells. 100 paths, 10 scenarios.
Writes tables/F_*.csv and F.md.
"""

import numpy as np
import pandas as pd

from tu_common import DATA, FIG_SHORT, FIGS, GROUPS, SCEN, STRESS_SCEN, md, save, scen_sort, write_md

K3 = ["case", "plan", "scenario"]
HEIRS_MIN = 0.55


def diffs(a, b, target):
    out = {}
    for f in FIGS:
        x, y = a[f"fig_{f}"], b[f"fig_{f}"]
        if f == "sustainable_spending":
            out[f] = 100 * (x - y) / target
        elif f == "median_net_to_heirs":
            ok = (a.fig_probability_of_success >= HEIRS_MIN) & (b.fig_probability_of_success >= HEIRS_MIN) & (y > 0)
            out[f] = np.where(ok, 100 * (x - y) / np.where(y > 0, y, 1), np.nan)
        else:
            out[f] = 100 * (x - y)
    return pd.DataFrame(out, index=a.index)


def summarize(df, by):
    cols = list(FIGS)
    g = df.groupby(by)[cols]
    m = g.mean().add_suffix("|mean")
    a = g.agg(lambda x: np.nanmean(np.abs(x)) if x.notna().any() else np.nan).add_suffix("|mean_abs")
    w = g.agg(lambda x: x.iloc[np.nanargmax(np.abs(x.values))] if x.notna().any() else np.nan).add_suffix("|worst")
    return pd.concat([m, a, w], axis=1).reset_index()


def fmt(df, first):
    rows = []
    for _, r in df.iterrows():
        row = {k: r[k] for k in first}
        for f in FIGS:
            row[FIG_SHORT[f]] = "-" if np.isnan(r[f"{f}|mean"]) else \
                f"{r[f'{f}|mean']:+.2f} / {r[f'{f}|mean_abs']:.2f} / {r[f'{f}|worst']:+.1f}"
        rows.append(row)
    return md(pd.DataFrame(rows))


def main():
    c = pd.read_parquet(f"{DATA}/cells.parquet")
    c = c[(c.status == "ok") & c.scenario.isin(SCEN)]
    t = pd.read_parquet(f"{DATA}/truth_cells.parquet")
    t = t[(t.status == "ok") & t.scenario.isin(SCEN)].set_index(K3)
    for f in ("shortfall_severity", "healthcare_risk", "early_retirement_risk", "inflation_risk"):
        t.loc[t.index.get_level_values("scenario").isin(STRESS_SCEN), f"fig_{f}"] = np.nan
    small = c[c.bank == "mc100"]
    V = {v: small[small.variant == v].set_index(K3) for v in ("V0", "V6", "V7")}
    idx = V["V0"].index
    meta = V["V0"][["group", "target"]]
    vs0, vso = [], []
    for v in ("V6", "V7"):
        a = V[v].reindex(idx)
        d = pd.concat([meta, diffs(a, V["V0"], meta.target)], axis=1).reset_index()
        d["variant"] = v
        vs0.append(d)
    for v in ("V0", "V6", "V7"):
        a = V[v].reindex(idx)
        d = pd.concat([meta, diffs(a, t.reindex(idx), meta.target)], axis=1).reset_index()
        d["variant"] = v
        vso.append(d)
    D0, DO = pd.concat(vs0, ignore_index=True), pd.concat(vso, ignore_index=True)
    save(D0, "F_minus_v0_by_cell")
    save(DO, "F_minus_owl_by_cell")
    out = ["## F. The seven figures (100 paths, 52 cases, both plans, 10 scenarios)", "",
           "Each cell: mean / mean absolute / worst over cells. Units: points for success, shortfall severity and the "
           "stress risks; % of the need for p10; % for median heirs (cells where both sides fund at least 55%).", ""]
    for name, D in (("V0", D0), ("Owl", DO)):
        s = pd.concat([summarize(D, ["variant"]).assign(plan="both"), summarize(D, ["variant", "plan"])],
                      ignore_index=True)
        save(s, f"F_all_vs_{name}")
        out += [f"Variant minus {name}. Source: tables/F_all_vs_{name}.csv.", "", fmt(s, ["variant", "plan"]), ""]
        for by in ("group", "scenario"):
            sb = summarize(D, ["variant", by])
            save(sb, f"F_{by}_vs_{name}")
            rows = []
            keys = GROUPS if by == "group" else SCEN
            for k in keys:
                row = {by: k}
                for v in sorted(sb.variant.unique()):
                    x = sb[(sb.variant == v) & (sb[by] == k)]
                    if len(x):
                        x = x.iloc[0]
                        row[v] = (f"{x['probability_of_success|mean']:+.2f} / {x['sustainable_spending|mean']:+.2f} / "
                                  f"{x['median_net_to_heirs|mean']:+.2f}")
                rows.append(row)
            R = pd.DataFrame(rows)
            if by == "scenario":
                R = scen_sort(R)
            out += [f"By {by}, minus {name}: success (pp) / p10 (% need) / median heirs (%), mean over cells. "
                    f"All seven figures with mean abs and worst: tables/F_{by}_vs_{name}.csv.", "", md(R), ""]

    # edge: optimized minus base, rule variants and Owl
    def edge(frame, tgt):
        o = frame[frame.index.get_level_values("plan") == "optimized"].droplevel("plan")
        b = frame[frame.index.get_level_values("plan") == "base"].droplevel("plan").reindex(o.index)
        tg = tgt.reindex(o.index.get_level_values("case")).to_numpy()
        heirs_ok = (b.fig_probability_of_success >= HEIRS_MIN) & (o.fig_probability_of_success >= HEIRS_MIN)
        return pd.DataFrame({
            "success_pp": 100 * (o.fig_probability_of_success - b.fig_probability_of_success),
            "p10_pct_need": 100 * (o.fig_sustainable_spending - b.fig_sustainable_spending) / tg,
            "heirs_pct": np.where(heirs_ok, 100 * (o.fig_median_net_to_heirs /
                                                   b.fig_median_net_to_heirs.where(b.fig_median_net_to_heirs > 0) - 1),
                                  np.nan)}, index=o.index)

    tgt = meta.reset_index().drop_duplicates("case").set_index("case").target
    E = []
    for name, frame in (("V0", V["V0"]), ("V6", V["V6"]), ("V7", V["V7"]), ("Owl", t)):
        e = edge(frame, tgt).add_prefix(f"{name}_")
        E.append(e)
    E = pd.concat(E, axis=1).reset_index()
    grp = meta.reset_index().drop_duplicates("case").set_index("case").group
    E["group"] = E.case.map(grp)
    save(E, "F_edge_by_cell")
    cols = [f"{n}_{m}" for m in ("success_pp", "p10_pct_need", "heirs_pct") for n in ("V0", "V6", "V7", "Owl")]
    EG = E.groupby("group")[cols].mean().reindex(GROUPS).reset_index()
    save(EG, "F_edge_group")
    ES = E.groupby(["group", "scenario"])[cols].mean().reset_index()
    save(ES, "F_edge_group_scenario")
    out += ["Optimized minus base plan (the conversions' value), mean over cases and 10 scenarios. "
            "Source: tables/F_edge_group.csv.", "", md(EG, default="{:+.2f}"), ""]

    # per path: lifetime tax and heirs against V0, in years of the need
    W = pd.read_parquet(f"{DATA}/b_paths.parquet")
    rows = []
    for v in ("V6", "V7"):
        sets = {"paths V0 and the variant both fund": (W.V0_success == 1) & (W[f"{v}_success"] == 1),
                "V0's rule failures (0.1%)": W.cls0 == "rule",
                "V0's rule failures the variant funds": (W.cls0 == "rule") & (W[f"{v}_success"] == 1),
                "V0's ties": W.cls0 == "tie", "V0's market failures": W.cls0 == "market"}
        for (name, m), grp_ in [((n, mm), g) for n, mm in sets.items() for g in ["all"] + GROUPS]:
            x = W[m & ((W.group == grp_) if grp_ != "all" else True)]
            if not len(x):
                continue
            dt = (x[f"{v}_lifetime_tax"] - x.V0_lifetime_tax) / x.target
            dh = (x[f"{v}_heirs"] - x.V0_heirs) / x.target
            rows.append({"variant": v, "set": name, "group": grp_, "paths": len(x),
                         "tax_minus_V0_median_yrs": dt.median(), "tax_minus_V0_mean_yrs": dt.mean(),
                         "tax_lower_paths": int((dt < -1e-6).sum()), "tax_higher_paths": int((dt > 1e-6).sum()),
                         "heirs_minus_V0_median_yrs": dh.median(), "heirs_minus_V0_mean_yrs": dh.mean(),
                         "heirs_minus_V0_p10_yrs": dh.quantile(0.1), "heirs_minus_V0_p90_yrs": dh.quantile(0.9)})
    PT = pd.DataFrame(rows)
    save(PT, "F_paths_tax_heirs_vs_v0")
    out += ["Lifetime tax and heirs per path, variant minus V0, years of the need. Source: "
            "tables/F_paths_tax_heirs_vs_v0.csv.", "", md(PT[PT.group == "all"], default="{:+.3f}"), ""]

    # 1,000 paths: figures against V0, every scenario
    big = c[c.bank == "s1001x1000"]
    b0 = big[big.variant == "V0"].set_index(K3)
    rows = []
    for v in ("V6", "V7"):
        a = big[big.variant == v].set_index(K3).reindex(b0.index)
        d = diffs(a, b0, b0.target).reset_index()
        for sc, x in pd.concat([d, d.assign(scenario="all 10")]).groupby("scenario"):
            r = {"variant": v, "scenario": sc, "cells": len(x)}
            for f in ("probability_of_success", "sustainable_spending", "median_net_to_heirs", "shortfall_severity"):
                r[f"{FIG_SHORT[f]} mean"] = x[f].mean()
                r[f"{FIG_SHORT[f]} mean abs"] = x[f].abs().mean()
            rows.append(r)
    F1 = pd.DataFrame(rows)
    save(F1, "F_1000_vs_v0")
    out += ["1,000 paths, variant minus V0, mean and mean absolute over cells. Source: tables/F_1000_vs_v0.csv.", "",
            md(F1, default="{:+.3f}"), ""]
    print(write_md("F", "\n".join(out)))


if __name__ == "__main__":
    main()
