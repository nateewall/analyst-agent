"""C (continued). Guardrail invocations as spec group x scenario grids, one grid per guardrail and plan
(rule V0, mc100). Cell: % of path-years / % of paths. Reads tables/C_events_group_scenario_plan.csv.
Writes tables/C2_<event>_<plan>.csv and C2.md.
"""

import pandas as pd

from common import GROUPS, PLANS, SCEN, SCEN_SHORT, TABLES, md, save, write_md

SHOW = ["income_cap_binding", "income_cap_conv_cut", "rmd_over_cap", "xmax", "hsa_cap_shares", "hsa_cap_topup",
        "topup_any", "topup_pretax", "topup_roth", "cap_cut_then_topup_pretax"]
TITLE = {"income_cap_binding": "Income cap cut pre-tax outflow", "income_cap_conv_cut": "Income cap cut the conversion",
         "rmd_over_cap": "RMD alone above the income cap", "xmax": "Conversion share above the plan's conversion cap",
         "hsa_cap_shares": "HSA cap clipped the HSA share", "hsa_cap_topup": "HSA cap blocked top-up dollars",
         "topup_any": "Shortfall top-up (any account)", "topup_pretax": "Top-up from pre-tax",
         "topup_roth": "Top-up from Roth", "cap_cut_then_topup_pretax": "Cap cut, then top-up drew pre-tax back"}


def main():
    G = pd.read_csv(f"{TABLES}/C_events_group_scenario_plan.csv")
    G = G[G.bank == "mc100"]
    out = ["Guardrails by spec group and scenario (rule V0, 100 paths). Cell: % of path-years / % of paths.", ""]
    for e in SHOW:
        for p in PLANS:
            x = G[(G.event == e) & (G.plan == p)]
            rows = []
            for sc in SCEN:
                row = {"scenario": SCEN_SHORT[sc]}
                for gr in GROUPS:
                    y = x[(x.group == gr) & (x.scenario == sc)].iloc[0]
                    row[gr] = f"{y.pct_path_years:.1f} / {y.pct_paths:.0f}"
                rows.append(row)
            T = pd.DataFrame(rows)
            save(T, f"C2_{e}_{p}")
            out += [f"### {TITLE[e]}, {p} plan", "", f"Source: tables/C2_{e}_{p}.csv.", "", md(T), ""]
    print(write_md("C2", "\n".join(out)))


if __name__ == "__main__":
    main()
