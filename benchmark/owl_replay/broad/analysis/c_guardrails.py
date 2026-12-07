"""C. Guardrail invocations of the rule (V0), main replay counters of every ok V0 cell.

For each event: % of path-years where it fired, % of paths where it ever fired, and real dollars (total per
path over the plan, and per affected path-year). By spec group x scenario x plan, on mc100 and on 1,000 paths.
Also: the top-up account mix, RMD above the income cap (by age), the HSA cap, and which guardrails co-occur
with failure (per-path counters, 1,000 paths).
Writes tables/C_*.csv and C.md.
"""

import json

import numpy as np
import pandas as pd

from common import GROUPS, PLANS, SCEN, SCEN_SHORT, load, md, save, write_md

EVENTS = ["income_cap_binding", "income_cap_conv_cut", "income_cap_w1_cut", "rmd_floor", "rmd_over_cap", "rmd_unmet",
          "xmax", "share_short_pretax", "hsa_cap_shares", "hsa_cap_topup", "topup_any", "topup_taxable",
          "topup_pretax", "topup_hsa", "topup_roth", "topup_exhausted", "cap_cut_then_topup_pretax",
          "share_on_empty_taxable", "share_on_empty_pretax", "share_on_empty_roth", "share_on_empty_hsa",
          "share_on_empty_conversion", "plan_edge_taxable", "plan_edge_pretax", "plan_edge_roth", "plan_edge_hsa",
          "plan_edge_drain", "deposit"]
LABEL = {
    "income_cap_binding": "income cap cut pre-tax outflow",
    "income_cap_conv_cut": "  of which: conversion cut",
    "income_cap_w1_cut": "  of which: pre-tax withdrawal cut",
    "rmd_floor": "RMD raised the pre-tax share",
    "rmd_over_cap": "RMD alone above the income cap",
    "rmd_unmet": "pre-tax withdrawal below the RMD",
    "xmax": "conversion share above the plan's conversion cap",
    "share_short_pretax": "pre-tax share + conversion above balance",
    "hsa_cap_shares": "HSA cap clipped the HSA share",
    "hsa_cap_topup": "HSA cap blocked top-up dollars",
    "topup_any": "shortfall top-up (any account)",
    "topup_taxable": "  top-up from taxable",
    "topup_pretax": "  top-up from pre-tax",
    "topup_hsa": "  top-up from HSA",
    "topup_roth": "  top-up from Roth",
    "topup_exhausted": "need not met after top-up (failing year)",
    "cap_cut_then_topup_pretax": "cap cut, then top-up drew pre-tax back",
    "deposit": "surplus deposited to taxable",
    "plan_edge_taxable": "plan's taxable is 0, path holds money",
    "plan_edge_pretax": "plan's pre-tax is 0, path holds money",
    "plan_edge_roth": "plan's Roth is 0, path holds money",
    "plan_edge_hsa": "plan's HSA is 0, path holds money",
    "plan_edge_drain": "undefined share drained an account",
    "share_on_empty_taxable": "plan draws taxable, path's is empty",
    "share_on_empty_pretax": "plan draws pre-tax, path's is empty",
    "share_on_empty_roth": "plan draws Roth, path's is empty",
    "share_on_empty_hsa": "plan draws HSA, path's is empty",
    "share_on_empty_conversion": "plan converts, path's pre-tax is empty",
}


def tidy(c):
    rows = []
    for _, r in c.iterrows():
        for e in EVENTS:
            rows.append({"group": r.group, "case": r.case, "plan": r.plan, "scenario": r.scenario, "bank": r.bank,
                         "event": e, "computed": r[f"ev_{e}_computed"], "py": r[f"ev_{e}_py"],
                         "paths": r[f"ev_{e}_paths"], "usd": r[f"ev_{e}_usd"], "py_total": r.py_total,
                         "paths_total": r.paths_total, "target": r.target, "horizon": r.horizon})
    return pd.DataFrame(rows)


def agg(t, keys):
    g = t.groupby(keys + ["event"]).agg(py=("py", "sum"), py_total=("py_total", "sum"), paths=("paths", "sum"),
                                         paths_total=("paths_total", "sum"), usd=("usd", "sum"),
                                         need_years=("need_years", "sum")).reset_index()
    g["pct_path_years"] = 100 * g.py / g.py_total
    g["pct_paths"] = 100 * g.paths / g.paths_total
    g["usd_per_path"] = g.usd / g.paths_total
    g["usd_per_event_year"] = np.where(g.py > 0, g.usd / g.py.where(g.py > 0, 1), np.nan)
    g["usd_pct_of_lifetime_need"] = 100 * g.usd / g.need_years
    return g


def main():
    c = load("cells")
    c = c[(c.status == "ok") & (c.variant == "V0")]
    t = tidy(c)
    t["need_years"] = t.target * t.py_total  # real lifetime need over every path of the cell
    t = t[t.scenario.isin(SCEN)]
    save(t, "C_events_by_cell")
    G = agg(t, ["bank", "group", "plan", "scenario"])
    save(G, "C_events_group_scenario_plan")
    A = agg(t, ["bank", "plan", "scenario"])
    save(A, "C_events_scenario_plan")
    B = agg(t[t.scenario == "base"], ["bank", "group", "plan"])
    save(B, "C_events_base_group_plan")
    T = agg(t, ["bank", "plan"])
    save(T, "C_events_all")

    out = ["## C. Guardrail invocations (rule V0, main replay)", ""]
    # 1. overall table, mc100 and 1,000 paths, both plans
    rows = []
    for e in LABEL:
        row = {"guardrail": LABEL[e]}
        for bank, bl in (("mc100", "100"), ("s1001x1000", "1k")):
            for p in PLANS:
                x = T[(T.bank == bank) & (T.plan == p) & (T.event == e)].iloc[0]
                row[f"{p[:3]} {bl}: % py / % paths"] = f"{x.pct_path_years:.2f} / {x.pct_paths:.1f}"
        y = T[(T.bank == "mc100") & (T.event == e)]
        row["100 paths, both plans: path-years / paths"] = f"{int(y.py.sum()):,} / {int(y.paths.sum()):,}"
        x = T[(T.bank == "mc100") & (T.plan == "optimized") & (T.event == e)].iloc[0]
        row["opt 100: $ per event-year"] = f"{x.usd_per_event_year:,.0f}" if x.py else "-"
        row["opt 100: $ % of need"] = f"{x.usd_pct_of_lifetime_need:.2f}"
        rows.append(row)
    out += ["All 52 cases and 10 distinct scenarios pooled. % py = share of path-years where it fired; % paths = "
            "share of paths where it fired at least once; $ = real dollars per path-year where it fired, and the "
            "event's real dollars as a share of the real lifetime need of all paths. Source: "
            "tables/C_events_all.csv.", "", md(pd.DataFrame(rows)), ""]

    # 2. base scenario by group (mc100), key events, both plans
    key = ["income_cap_binding", "income_cap_conv_cut", "rmd_over_cap", "xmax", "hsa_cap_shares", "hsa_cap_topup",
           "topup_any", "topup_pretax", "topup_hsa", "topup_roth", "cap_cut_then_topup_pretax", "topup_exhausted"]
    for p in PLANS:
        rows = []
        for gr in GROUPS:
            row = {"group": gr}
            for e in key:
                x = B[(B.bank == "mc100") & (B.plan == p) & (B.group == gr) & (B.event == e)].iloc[0]
                row[e] = f"{x.pct_path_years:.1f} / {x.pct_paths:.0f}"
            rows.append(row)
        out += [f"Base scenario, {p} plan, by group (% path-years / % paths, mc100). "
                "Source: tables/C_events_base_group_plan.csv.", "", md(pd.DataFrame(rows)), ""]

    # 3. by scenario (all groups pooled), optimized plan, mc100
    for p in PLANS:
        rows = []
        for sc in SCEN:
            row = {"scenario": SCEN_SHORT[sc]}
            for e in key:
                x = A[(A.bank == "mc100") & (A.plan == p) & (A.scenario == sc) & (A.event == e)].iloc[0]
                row[e] = f"{x.pct_path_years:.1f} / {x.pct_paths:.0f}"
            rows.append(row)
        out += [f"By scenario, {p} plan, all groups (% path-years / % paths, mc100). "
                "Source: tables/C_events_scenario_plan.csv.", "", md(pd.DataFrame(rows)), ""]

    # 4. top-up account mix (share of top-up dollars), by group x plan, base and all scenarios
    mix = []
    for (bank, gr, p), x in G[G.bank == "mc100"].groupby(["bank", "group", "plan"]):
        tot = x[x.event == "topup_any"].usd.sum()
        row = {"group": gr, "plan": p, "topup_usd_pct_of_need": 100 * tot / x[x.event == "topup_any"].need_years.sum()}
        for a in ("taxable", "pretax", "hsa", "roth"):
            row[f"{a}_share_pct"] = 100 * x[x.event == f"topup_{a}"].usd.sum() / tot
        mix.append(row)
    mix = pd.DataFrame(mix)
    mix["group"] = pd.Categorical(mix.group, GROUPS, ordered=True)
    mix = mix.sort_values(["plan", "group"])
    save(mix, "C_topup_mix")
    out += ["Top-up account mix: share of all top-up dollars drawn from each account (10 scenarios pooled, mc100), "
            "and top-up dollars as a share of the lifetime need. Source: tables/C_topup_mix.csv.", "",
            md(mix, floatfmt={c: "{:.1f}" for c in mix.columns if c.endswith("pct")}), ""]

    # 5. RMD above the income cap: by age (from by_year), groups
    rm = []
    for _, r in c[(c.bank == "mc100") & (c.scenario == "base")].iterrows():
        by = json.loads(r["ev_rmd_over_cap_by_year"])
        for n, k in enumerate(by):
            if k:
                rm.append({"group": r.group, "case": r.case, "plan": r.plan, "age": int(r.age0 + n), "py": k})
    rm = pd.DataFrame(rm)
    if len(rm):
        ra = rm.groupby(["group"]).apply(lambda x: pd.Series({
            "path_years": x.py.sum(), "first_age": x.age.min(),
            "median_age": float(np.repeat(x.age.values, x.py.values).mean())}), include_groups=False).reset_index()
        save(ra, "C_rmd_over_cap_ages_base")
        out += ["RMD alone above the income cap, base scenario, mc100, both plans: path-years and ages. "
                "Source: tables/C_rmd_over_cap_ages_base.csv.", "", md(ra, floatfmt={"median_age": "{:.1f}"}), ""]

    # 6. co-occurrence with failure, 1,000 paths, V0, per-path lifetime counters
    pk = load("paths_1000")
    pk = pk[(pk.variant == "V0") & pk.scenario.isin(SCEN)]
    pk["group"] = pk.case.map(dict(zip(c.case, c.group, strict=False)))
    evs = ["income_cap_binding", "income_cap_conv_cut", "cap_cut_then_topup_pretax", "rmd_over_cap", "xmax",
           "topup_pretax", "topup_hsa", "topup_roth", "hsa_cap_shares", "hsa_cap_topup", "plan_edge_hsa",
           "share_on_empty_pretax"]
    rows = []
    for e in evs:
        has = pk[f"pp_{e}_years"] > 0
        rows.append({"guardrail": e, "pct_failing_paths_with_it": 100 * has[pk.success == 0].mean(),
                     "pct_funded_paths_with_it": 100 * has[pk.success == 1].mean(),
                     "failure_rate_if_fired": 100 * (pk.success[has] == 0).mean() if has.any() else np.nan,
                     "failure_rate_if_not": 100 * (pk.success[~has] == 0).mean()})
    co = pd.DataFrame(rows)
    save(co, "C_cooccurrence_1000")
    out += ["Which guardrails co-occur with failure (1,000 paths, V0, 52 cases x 2 plans x 10 scenarios; a path "
            "counts if the guardrail fired in any year). Source: tables/C_cooccurrence_1000.csv.", "",
            md(co, floatfmt={c: "{:.1f}" for c in co.columns if c != "guardrail"}), ""]
    # HSA cap detail by group
    h = G[(G.bank == "mc100") & G.event.isin(["hsa_cap_shares", "hsa_cap_topup", "topup_hsa", "plan_edge_hsa"])]
    hp = h.groupby(["group", "event"]).agg(py=("py", "sum"), py_total=("py_total", "sum"), usd=("usd", "sum")).reset_index()
    hp["pct_py"] = 100 * hp.py / hp.py_total
    hp["usd_per_event_year"] = hp.usd / hp.py.where(hp.py > 0)
    save(hp, "C_hsa_by_group")
    hw = hp.pivot(index="group", columns="event", values="pct_py").reset_index()
    hu = hp.pivot(index="group", columns="event", values="usd_per_event_year").reset_index()
    out += ["HSA guardrails by group (10 scenarios, both plans, mc100): % of path-years. "
            "Source: tables/C_hsa_by_group.csv.", "", md(hw, floatfmt={c: "{:.2f}" for c in hw.columns if c != "group"}),
            "", "Real dollars per path-year where it fired:", "",
            md(hu, floatfmt={c: "{:,.0f}" for c in hu.columns if c != "group"}), ""]
    print(write_md("C", "\n".join(out)))


if __name__ == "__main__":
    main()
