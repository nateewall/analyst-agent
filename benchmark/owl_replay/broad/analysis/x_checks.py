"""Two small checks the report cites:
- the 1,000-path bank's first 100 paths are the 100-path bank (rule V0, per-path success and first failing year);
- the rule's median-heirs gap to Owl in years of the need, and Owl's median heirs in years of the need.
Writes tables/X_bank_overlap.csv and tables/X_heirs_years.csv.
"""

import pandas as pd

from common import SCEN, load, save


def main():
    k = ["case", "plan", "scenario", "variant", "path"]
    p = load("paths_mc100", columns=[*k, "success", "first_fail_year"])
    b = load("paths_1000", columns=[*k, "success", "first_fail_year"])
    m = p[p.variant == "V0"].merge(b[(b.variant == "V0") & (b.path < 100)], on=k, suffixes=("", "_1000"))
    save(pd.DataFrame([{"pairs": len(m), "success_equal": int((m.success == m.success_1000).sum()),
                        "first_fail_year_equal": int((m.first_fail_year == m.first_fail_year_1000).sum())}]),
         "X_bank_overlap")
    c = load("cells")
    c = c[(c.status == "ok") & (c.variant == "V0") & (c.bank == "mc100") & c.scenario.isin(SCEN)]
    t = load("truth_cells")
    t = t[(t.status == "ok") & (t.cfg == "F03")]
    x = c.merge(t[["case", "plan", "scenario", "fig_median_net_to_heirs", "fig_probability_of_success"]],
                on=["case", "plan", "scenario"], suffixes=("", "_owl"))
    x = x[(x.fig_probability_of_success >= 0.55) & (x.fig_probability_of_success_owl >= 0.55)]
    x["gap_years"] = (x.fig_median_net_to_heirs - x.fig_median_net_to_heirs_owl) / x.target
    x["owl_heirs_years"] = x.fig_median_net_to_heirs_owl / x.target
    g = x.groupby(["group", "plan"]).agg(cells=("case", "size"), heirs_gap_years_mean=("gap_years", "mean"),
                                         owl_median_heirs_years_median=("owl_heirs_years", "median")).reset_index()
    save(g, "X_heirs_years")
    print(g.to_string())


if __name__ == "__main__":
    main()
