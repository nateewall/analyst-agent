"""B (continued). When in the plan the rule's failures happen, how deep they are, and the lifetime tax the rule
pays against the ablations on the same paths. Reads data/b_paths_v0.parquet (written by b_why.py) and
data/paths_mc100.parquet. Tax figures are the replay's own per-path lifetime tax (real dollars), expressed in
years of the need. Owl's tax per path was not recorded, so there is no tax comparison with Owl.
Writes tables/B2_*.csv and B2.md.
"""

import pandas as pd

from common import SCEN, load, md, save, write_md

K = ["case", "plan", "scenario", "path"]


def main():
    b = pd.read_parquet("data/b_paths_v0.parquet")
    b = b[b.scenario.isin(SCEN)]
    hz = load("cells", columns=["case", "horizon"]).dropna().drop_duplicates("case")
    b = b.merge(hz, on="case")
    b["years_before_end"] = b.horizon - 1 - b.first_fail_year
    f = b[b.success == 0]
    rows = []
    for cls, x in f.groupby("cls"):
        y = x.years_before_end
        rows.append({"class": cls, "paths": len(x), "fail_in_last_year_pct": 100 * (y == 0).mean(),
                     "fail_in_last_3_years_pct": 100 * (y <= 2).mean(), "years_before_end_median": y.median(),
                     "years_before_end_p90": y.quantile(0.9),
                     "worst_year_spending_share_median": x.min_spend_ratio.median(),
                     "worst_year_spending_share_p10": x.min_spend_ratio.quantile(0.1)})
    T = pd.DataFrame(rows)
    save(T, "B2_timing_by_class")

    p = load("paths_mc100", columns=[*K, "variant", "lifetime_tax"])
    for var in ("V1", "V4", "V5"):
        q = p[p.variant == var][[*K, "lifetime_tax"]].rename(columns={"lifetime_tax": f"tax_{var}"})
        b = b.merge(q, on=K, how="left")
    for var in ("V1", "V4", "V5"):
        b[f"tax_V0_minus_{var}_years"] = (b.lifetime_tax - b[f"tax_{var}"]) / b.target
    sets = {
        "rule failures, V5 funds them": (b.cls == "rule") & (b.V5_success == 1),
        "rule failures, V5 also fails": (b.cls == "rule") & (b.V5_success == 0),
        "paths V0 and V5 both fund": (b.success == 1) & (b.V5_success == 1),
        "paths V0 and V1 both fund": (b.success == 1) & (b.V1_success == 1),
        "paths V0 and V4 both fund (optimized plan)": (b.success == 1) & (b.V4_success == 1) & (b.plan == "optimized"),
    }
    rows = []
    for name, m in sets.items():
        x = b[m]
        row = {"set": name, "paths": int(m.sum())}
        for var in ("V1", "V4", "V5"):
            row[f"V0 minus {var}, median"] = x[f"tax_V0_minus_{var}_years"].median()
        rows.append(row)
    X = pd.DataFrame(rows)
    save(X, "B2_lifetime_tax_vs_ablations")
    out = ["When the rule's failing paths fail, and how deep (mc100, 10 scenarios). 'Worst-year spending share' is "
           "the lowest share of the need the path paid in any year. Source: tables/B2_timing_by_class.csv.", "",
           md(T, floatfmt={c: "{:.2f}" for c in T.columns if c not in ("class", "paths")}), "",
           "Lifetime tax the rule pays minus the tax of an ablation on the same path, in years of the need "
           "(positive: the rule pays more). Replay's own lifetime tax; Owl's was not recorded. "
           "Source: tables/B2_lifetime_tax_vs_ablations.csv.", "",
           md(X, floatfmt={c: "{:+.3f}" for c in X.columns if c.startswith("V0")}), ""]
    print(write_md("B2", "\n".join(out)))


if __name__ == "__main__":
    main()
