"""D. Guardrail invocations of V0 for couples, side by side with the single broad run and with the 8 single
versions of the same records: the event table of broad/report.md section C (share of path-years, share of paths,
real dollars per event-year and as a share of the lifetime need), from the main replay counters of every ok V0
cell (100 paths, 10 scenarios, both plans; and the 1,000-path set where the set has it). Adds the married step's
tracking counters (design B.5). Writes tables/D_*.csv and D.md.

The single broad column is recomputed from the side grid's V0 cells (side_e1: the 52 broad single cases rerun
through the married copy; check E1b found them equal to the stored broad cells, every value). For the 1,000-path
set the side grid has only the base scenario, so the broad run's own table (broad/analysis/tables/C_events_all.csv,
read only) gives the single 1,000-path column.
"""

import os

import numpy as np
import pandas as pd

from common import BROAD, PLANS, SCEN, load, md, save, write_md

# the broad run's event list and labels (broad/analysis/c_guardrails.py), then the top-up counters and the married
# step's tracking counters (design B.5)
BROAD_EVENTS = ["income_cap_binding", "income_cap_conv_cut", "income_cap_w1_cut", "rmd_floor", "rmd_over_cap",
                "rmd_unmet", "xmax", "share_short_pretax", "hsa_cap_shares", "hsa_cap_topup", "topup_any",
                "topup_taxable", "topup_pretax", "topup_hsa", "topup_roth", "topup_exhausted",
                "cap_cut_then_topup_pretax", "share_on_empty_taxable", "share_on_empty_pretax", "share_on_empty_roth",
                "share_on_empty_hsa", "share_on_empty_conversion", "plan_edge_taxable", "plan_edge_pretax",
                "plan_edge_roth", "plan_edge_hsa", "plan_edge_drain", "deposit"]
NEW_EVENTS = ["topup_pretax_in_room", "topup_pretax_over_cap", "topup_raised_income_over_cap",
              "roth_retainer_breach", "income_cap_cut_headroom", "irmaa_tier_above_plan", "rmd_over_cap_p1",
              "rmd_over_cap_p2"]
EVENTS = BROAD_EVENTS + NEW_EVENTS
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
    "topup_pretax_in_room": "(top-up) pre-tax top-up within the cap's room",
    "topup_pretax_over_cap": "(top-up) pre-tax top-up above the cap's room",
    "topup_raised_income_over_cap": "(top-up) income after the top-up above the cap",
    "roth_retainer_breach": "(married) Roth draw below Owl's Roth floor (retainer)",
    "income_cap_cut_headroom": "(married) cap cut in a year with bracket headroom >= $5k",
    "irmaa_tier_above_plan": "(married) IRMAA tier above the plan's",
    "rmd_over_cap_p1": "(married) RMD above the cap, p1",
    "rmd_over_cap_p2": "(married) RMD above the cap, p2",
}
SETS = {"m1": "married M1", "single_version": "single versions", "side_e1": "single 52 (broad)"}


def tidy(c):
    rows = []
    for _, r in c.iterrows():
        for e in EVENTS:
            rows.append({"set": r.set, "case": r.case, "plan": r.plan, "scenario": r.scenario, "bank": r.bank,
                         "event": e, "py": r[f"ev_{e}_py"], "paths": r[f"ev_{e}_paths"], "usd": r[f"ev_{e}_usd"],
                         "py_total": r.py_total, "paths_total": r.paths_total,
                         "need_years": r.target * r.py_total})
    return pd.DataFrame(rows)


def agg(t, keys):
    g = t.groupby(keys + ["event"]).agg(py=("py", "sum"), py_total=("py_total", "sum"), paths=("paths", "sum"),
                                         paths_total=("paths_total", "sum"), usd=("usd", "sum"),
                                         need_years=("need_years", "sum")).reset_index()
    g["pct_path_years"] = 100 * g.py / g.py_total
    g["pct_paths"] = 100 * g.paths / g.paths_total
    g["usd_per_event_year"] = np.where(g.py > 0, g.usd / g.py.where(g.py > 0, 1), np.nan)
    g["usd_pct_of_lifetime_need"] = 100 * g.usd / g.need_years
    return g


def main():
    c = load("cells")
    c = c[(c.status == "ok") & (c.variant == "V0") & c.set.isin(list(SETS)) & c.scenario.isin(SCEN)]
    t = tidy(c)
    T = agg(t, ["set", "bank", "plan"])
    Tb = agg(t, ["set", "bank"]).assign(plan="both")
    T = pd.concat([T, Tb], ignore_index=True)
    save(T, "D_events_all")
    # by scenario, married and single 52, optimized plan, mc100 (key events)
    S = agg(t[t.bank == "mc100"], ["set", "plan", "scenario"])
    save(S, "D_events_scenario")
    R = agg(t[(t.bank == "mc100")], ["set", "case", "plan"])
    save(R, "D_events_by_case")
    broad = pd.read_csv(os.path.join(BROAD, "analysis", "tables", "C_events_all.csv"))

    rows = []
    for e in EVENTS:
        row = {"guardrail": LABEL[e]}
        for s, sl in SETS.items():
            for p in PLANS:
                x = T[(T.set == s) & (T.bank == "mc100") & (T.plan == p) & (T.event == e)]
                row[f"{sl}, {p[:3]}"] = f"{x.pct_path_years.iloc[0]:.2f} / {x.pct_paths.iloc[0]:.1f}" if len(x) else "-"
        x = T[(T.set == "m1") & (T.bank == "s1001x1000") & (T.plan == "both") & (T.event == e)]
        row["married M1, 1,000, both"] = f"{x.pct_path_years.iloc[0]:.2f} / {x.pct_paths.iloc[0]:.1f}" if len(x) else "-"
        y = broad[(broad.bank == "s1001x1000") & (broad.event == e)]
        if len(y):
            row["single 52, 1,000, both (broad table)"] = \
                f"{100 * y.py.sum() / y.py_total.sum():.2f} / {100 * y.paths.sum() / y.paths_total.sum():.1f}"
        else:
            row["single 52, 1,000, both (broad table)"] = "-"
        for s, sl in SETS.items():
            x = T[(T.set == s) & (T.bank == "mc100") & (T.plan == "optimized") & (T.event == e)]
            row[f"{sl} opt: $ per event-year"] = f"{x.usd_per_event_year.iloc[0]:,.0f}" if len(x) and x.py.iloc[0] else "-"
            row[f"{sl} opt: $ % of need"] = f"{x.usd_pct_of_lifetime_need.iloc[0]:.3f}" if len(x) else "-"
        rows.append(row)
    D = pd.DataFrame(rows)
    save(D, "D_event_table")

    # the top-up account mix (share of top-up dollars), 100 paths, 10 scenarios, by set and plan
    mix = []
    for (s, p), g in T[(T.bank == "mc100") & (T.plan != "both")].groupby(["set", "plan"]):
        tot = float(g[g.event == "topup_any"].usd.iloc[0])
        r = {"set": SETS[s], "plan": p, "topup_pct_of_need": float(g[g.event == "topup_any"].usd_pct_of_lifetime_need.iloc[0])}
        for a in ("taxable", "pretax", "hsa", "roth"):
            r[a] = 100 * float(g[g.event == f"topup_{a}"].usd.iloc[0]) / tot if tot else np.nan
        mix.append(r)
    mix = pd.DataFrame(mix)
    save(mix, "D_topup_mix")

    # married minus single-version, events in points (path-years), mc100, both plans
    k = T[(T.bank == "mc100") & (T.plan == "both")].pivot(index="event", columns="set", values="pct_path_years")
    k["married_minus_single_version_pp"] = k["m1"] - k["single_version"]
    k["married_minus_single52_pp"] = k["m1"] - k["side_e1"]
    k = k.reset_index()
    k["guardrail"] = k.event.map(LABEL)
    save(k, "D_married_minus_single")

    out = ["## D. Guardrail invocations of V0: couples against singles", "",
           "Each cell is % path-years / % paths, 100 paths, 10 scenarios (tables/D_event_table.csv; "
           "all numbers in tables/D_events_all.csv).", "", md(D), "",
           "Top-up account mix, % of top-up dollars (tables/D_topup_mix.csv):", "", md(mix), "",
           "Married minus single, points of path-years, both plans (tables/D_married_minus_single.csv):", "",
           md(k[["guardrail", "m1", "single_version", "side_e1", "married_minus_single_version_pp",
                 "married_minus_single52_pp"]]), ""]
    write_md("D", "\n".join(out))


if __name__ == "__main__":
    main()
