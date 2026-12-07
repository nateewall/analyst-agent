"""Summary totals for the report's opening section, read from the other tables (run after them).
Writes tables/S_totals.csv (metric, value, source) and S.md.
"""

import os

import pandas as pd

from tu_common import TABLES, md, save, write_md


def t(name):
    return pd.read_csv(os.path.join(TABLES, name + ".csv"))


def main():
    rows = []

    def add(metric, value, source):
        rows.append({"metric": metric, "value": value, "source": f"tables/{source}.csv"})

    P = t("A_pooled").set_index("plan")
    b = P.loc["both"]
    add("paths, 100-path set (52 cases x 2 plans x 10 scenarios)", int(b.cells * 100), "A_pooled")
    for v in ("V0", "V6", "V7"):
        add(f"{v} fail %, 100 paths", round(b[f"{v}_fail_100"], 2), "A_pooled")
    add("Owl fail %, same 100 paths", round(b.owl_fail, 2), "A_pooled")
    for v in ("V0", "V6", "V7"):
        add(f"{v} fail %, 1,000 paths", round(b[f"{v}_fail_1000"], 2), "A_pooled")
    CB = t("B_class_bands")
    for v in ("V0", "V6", "V7"):
        x = CB[(CB.variant == v) & (CB.plan == "both")].set_index("band")
        add(f"{v} failing paths, 100 paths", int(x.loc["0.1%", "fails"]), "B_class_bands")
        for band in ("0.1%", "0.2%", "0.31%", "0.64%"):
            add(f"{v} rule failures at band {band}", int(x.loc[band, "rule"]), "B_class_bands")
        add(f"{v} ties at band 0.1%", int(x.loc["0.1%", "tie"]), "B_class_bands")
        add(f"{v} market failures at band 0.1%", int(x.loc["0.1%", "market"]), "B_class_bands")
    FT = t("B_v0_rule_failures_fate").set_index("band")
    for k in ("V0_rule_failures", "V7_funds", "V6_funds", "both_fund", "only_V7_funds", "only_V6_funds",
              "neither_funds"):
        add(f"band 0.1%: {k}", int(FT.loc["0.1%", k]), "B_v0_rule_failures_fate")
    FG = t("B_flips_by_group")
    a = FG[FG.group == "all"]
    for k in ("V7_funds_V0_fails", "V7_fails_V0_funds", "V6_funds_V0_fails", "V6_fails_V0_funds"):
        add(f"100 paths: {k}", int(a[k].sum()), "B_flips_by_group")
    G = t("G_1000_flips")
    g = G[G.scenario == "all 10"].iloc[0]
    for k in ("V7_funds_V0_fails", "V7_fails_V0_funds", "V6_funds_V0_fails", "V6_fails_V0_funds", "paths"):
        add(f"1,000 paths: {k}", int(g[k]), "G_1000_flips")
    D = t("D_all")
    for v in ("V6", "V7"):
        x = D[(D.event == "roth_while_pretax_left") & (D.variant == v) & (D.bank == "mc100") & (D.plan == "both")].iloc[0]
        add(f"{v} roth_while_pretax_left, % path-years (100 paths)", round(x.pct_path_years, 2), "D_all")
        add(f"{v} roth_while_pretax_left, % paths (100 paths)", round(x.pct_paths, 2), "D_all")
        add(f"{v} roth_while_pretax_left, $ per event-year (100 paths)", round(x.usd_per_event_year, 0), "D_all")
        add(f"{v} roth_while_pretax_left, % of lifetime need (100 paths)", round(x.usd_pct_of_lifetime_need, 2), "D_all")
    S = pd.DataFrame(rows)
    save(S, "S_totals")
    print(write_md("S", "## Summary totals\n\n" + md(S, default="{:g}")))


if __name__ == "__main__":
    main()
