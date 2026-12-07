"""Print the markdown tables report.md uses, straight from analysis/tables/ (no computation beyond
formatting and relabelling). Run after analysis/run_all.sh."""
import os

import pandas as pd

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = f"{B}/analysis/tables"
SHORT = {"base": "base", "stress_early": "early", "stress_inflation": "infl+2", "stress_healthcare": "health",
         "lower_returns": "lowret", "higher_inflation": "hiinfl", "higher_volatility": "hivol",
         "resampled_history": "history", "social_security_cut": "SS cut", "tax_cuts_expire_early": "tax"}
ORDER = list(SHORT.values())
GROUPS = ["BU-1", "BU-2", "BU-3", "BU-5", "IV-4", "vcases"]


def md(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def sec(t):
    print(f"\n===== {t}\n")


# A: optimized plan, group x scenario
g = pd.read_csv(f"{T}/A_group_scenario.csv")
g = g[g.scenario.isin(SHORT)]
g["s"] = g.scenario.map(SHORT)
for plan in ("optimized",):
    sec(f"A {plan}")
    rows = []
    for s in ORDER:
        r = [s]
        for gr in GROUPS:
            x = g[(g.plan == plan) & (g.s == s) & (g.group == gr)].iloc[0]
            r.append(f"{100*x.v0_fail_100:.1f} / {100*x.owl_fail_F03:.1f} / {100*x.v0_fail_1000:.1f}")
        rows.append(r)
    print(md(rows, ["scenario"] + GROUPS))

sec("A all")
a = pd.read_csv(f"{T}/A_scenario_all.csv")
a = a[a.scenario.isin(SHORT)]
a["scenario"] = a.scenario.map(SHORT)
for col in ("v0_fail_100", "owl_fail_F03", "v0_fail_1000"):
    a[col] = 100 * a[col]
rows = []
for plan in ("optimized", "base"):
    for s in ORDER:
        x = a[(a.plan == plan) & (a.scenario == s)].iloc[0]
        rows.append([plan, s, f"{x.v0_fail_100:.2f}", f"{x.owl_fail_F03:.2f}", f"{x.v0_fail_1000:.2f}", f"{x.gap_pp:.2f}",
                     f"{x.gap_pp_max:.0f}", int(x.cells_gap_over_2pp), int(x.cells_gap_at_least_2pp),
                     int(x.cells_gap_over_5pp), int(x.cells_v0_better)])
print(md(rows, ["plan", "scenario", "rule fail % (100)", "Owl fail %", "rule fail % (1,000)", "mean gap", "worst gap",
                "cells gap > 2", "cells gap >= 2", "cells gap > 5", "cells rule better"]))

sec("B by scenario")
c = pd.read_csv(f"{T}/B_class_by_scenario.csv")
print(c.columns.tolist())
rows = []
for plan in ("optimized", "base"):
    for s in ORDER:
        x = c[(c.plan == plan) & (c.scenario.map(lambda v: SHORT.get(v, v)) == s)].iloc[0]
        rows.append([plan, s, int(x.paths), int(x.v0_fail), int(x.market), int(x.tie), int(x.rule), int(x.rev), int(x.rev_tie)])
print(md(rows, ["plan", "scenario", "paths", "rule fails", "market", "tie", "rule", "rule funds, Owl fails",
                "same, Owl within 0.1%"]))

sec("B by group")
c = pd.read_csv(f"{T}/B_class_by_group.csv")
rows = []
for plan in ("optimized", "base"):
    for gr in GROUPS:
        x = c[(c.plan == plan) & (c.group == gr)].iloc[0]
        rows.append([plan, gr, int(x.paths), int(x.v0_fail), int(x.market), int(x.tie), int(x.rule),
                     f"{x.rule_pct_of_paths:.2f}", f"{x.rule_pct_of_failures:.1f}"])
print(md(rows, ["plan", "group", "paths", "rule fails", "market", "tie", "rule", "rule failures, % of paths",
                "rule failures, % of the rule's failures"]))

sec("B summary")
s = pd.read_csv(f"{T}/B_rule_failure_summary.csv")
print(s.columns.tolist())
rows = []
for st in ["all rule failures", "plan optimized", "plan base"] + GROUPS:
    x = s[s.set == st].iloc[0]
    f = lambda v: "-" if pd.isna(v) else f"{v:.1f}%"
    rows.append([st, int(x.paths), f"{x.rule_margin_median_pct:.2f}", f"{x.rule_margin_p90_pct:.2f}",
                 f"{x.rule_margin_max_pct:.2f}", f"{x.owl_margin_median_pct:.2f}", f"{x.owl_margin_max_pct:.2f}",
                 f(x.fixed_by_V1_pct), f(x.fixed_by_V2_pct), f(x.fixed_by_V3_pct), f(x.fixed_by_V4_pct), f(x.fixed_by_V5_pct)])
print(md(rows, ["set", "paths", "rule short, median", "rule short, p90", "rule short, max", "Owl over, median",
                "Owl over, max", "V1", "V2", "V3", "V4 (opt.)", "V5"]))

sec("B tie band")
t = pd.read_csv(f"{T}/B_tie_band_sensitivity.csv")
print(md([[f"{x.band_pct:g}%", int(x.market), int(x.tie), int(x.rule), f"{x.rule_pct_of_paths:.2f}",
           f"{x.rule_pct_of_failures:.2f}"] for x in t.itertuples()],
         ["band", "market", "tie", "rule", "rule, % of paths", "rule, % of failures"]))

sec("B conv detail")
d = pd.read_csv(f"{T}/B_rule_failure_by_group_detail.csv")
d = d[d.plan == "optimized"]
k = lambda v: "-" if pd.isna(v) else f"${v/1000:,.1f}k"
print(md([[x.group, int(x.paths), f"{x.v0_converts_pct:.1f}", k(x.v0_conv_median), int(x.owl_valid_paths),
           int(x.owl_missing_paths), k(x.owl_conv_median), k(x.v0_conv_median_owl_valid)] for x in d.itertuples()],
         ["group", "rule failures", "rule converts, % of paths", "rule's lifetime conversions, median",
          "Owl valid paths", "Owl missing", "Owl's, median (valid paths)", "rule's, median (same valid paths)"]))

sec("B events")
e = pd.read_csv(f"{T}/B_events_by_class.csv", index_col=0)
h = pd.read_csv(f"{T}/B_events_by_class_hsa_groups.csv", index_col=0)
print(e.index.tolist())
LAB = {"income_cap_binding": "income cap cut pre-tax outflow", "income_cap_conv_cut": "income cap cut the conversion",
       "cap_cut_then_topup_pretax": "cap cut, then top-up drew pre-tax back",
       "rmd_over_cap": "RMD alone above the income cap", "xmax": "conversion share above the conversion cap",
       "topup_pretax": "top-up from pre-tax", "topup_hsa": "top-up from HSA", "topup_roth": "top-up from Roth",
       "hsa_cap_shares": "HSA cap clipped the share", "hsa_cap_topup": "HSA cap blocked top-up dollars",
       "share_on_empty_pretax": "plan draws pre-tax, path's is empty"}
rows = []
for ev, lab in LAB.items():
    rows.append([lab] + [f"{e.loc[ev, c]:.1f}" for c in ("funded", "market", "rule", "tie")]
                + [f"{h.loc[ev, c]:.1f}" for c in ("funded", "market", "rule", "tie")])
rows.append(["paths"] + ["-"] * 4 + [f"{int(h.loc['paths', c]):,}" for c in ("funded", "market", "rule", "tie")])
print(md(rows, ["guardrail", "all: funded", "market", "rule", "tie", "HSA groups: funded", "market", "rule", "tie"]))

sec("C all")
c = pd.read_csv(f"{T}/C_events_all.csv")
EV = [("income_cap_binding", "income cap cut pre-tax outflow"),
      ("income_cap_conv_cut", "of which: conversion cut"),
      ("income_cap_w1_cut", "of which: pre-tax withdrawal cut"),
      ("rmd_over_cap", "RMD alone above the income cap"),
      ("rmd_floor", "RMD floor raised the pre-tax withdrawal"),
      ("xmax", "conversion share above the plan's conversion cap"),
      ("hsa_cap_shares", "HSA cap clipped the HSA share"),
      ("hsa_cap_topup", "HSA cap blocked top-up dollars"),
      ("topup_any", "shortfall top-up (any account)"),
      ("topup_taxable", "top-up from taxable"), ("topup_pretax", "top-up from pre-tax"),
      ("topup_hsa", "top-up from HSA"), ("topup_roth", "top-up from Roth"),
      ("topup_exhausted", "need not met after top-up (a failing year)"),
      ("cap_cut_then_topup_pretax", "cap cut, then top-up drew pre-tax back"),
      ("deposit", "surplus deposited to taxable"),
      ("plan_edge_taxable", "plan's taxable is 0, path holds money"),
      ("plan_edge_hsa", "plan's HSA is 0, path holds money"),
      ("share_on_empty_taxable", "plan draws taxable, path's is empty"),
      ("share_on_empty_pretax", "plan draws pre-tax, path's is empty"),
      ("share_on_empty_roth", "plan draws Roth, path's is empty"),
      ("share_on_empty_hsa", "plan draws HSA, path's is empty"),
      ("share_on_empty_conversion", "plan converts, path's pre-tax is empty")]
print(sorted(c.event.unique()))
rows = []
for ev, lab in EV:
    x = c[c.event == ev]
    if x.empty:
        rows.append([lab, "MISSING"]); continue
    cell = lambda b, p: x[(x.bank == b) & (x.plan == p)].iloc[0]
    r = [lab]
    for b, p in (("mc100", "optimized"), ("mc100", "base"), ("s1001x1000", "optimized"), ("s1001x1000", "base")):
        y = cell(b, p)
        r.append(f"{y.pct_path_years:.2f} / {y.pct_paths:.1f}")
    both = x[x.bank == "mc100"]
    r.append(f"{int(both.py.sum()):,} / {int(both.paths.sum()):,}")
    o = cell("mc100", "optimized")
    r.append("-" if pd.isna(o.usd_per_event_year) else f"{o.usd_per_event_year:,.0f}")
    r.append(f"{o.usd_pct_of_lifetime_need:.2f}")
    rows.append(r)
print(md(rows, ["guardrail", "opt 100", "base 100", "opt 1,000", "base 1,000", "100 paths, both plans: path-years / paths",
                "$ per event-year", "$ % of need"]))

for plan in ("optimized",):
    sec(f"C base by group {plan}")
    x = pd.read_csv(f"{T}/C_events_base_group_plan.csv")
    print(x.columns.tolist()[:8], x.shape)
sec("C scen")
x = pd.read_csv(f"{T}/C_events_scenario_plan.csv")
print(x.columns.tolist()[:8], x.shape)
