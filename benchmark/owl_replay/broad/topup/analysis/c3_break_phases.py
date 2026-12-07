"""C3. Where the extra tax on the break paths comes from (paths V7 fails and V0 funds; V6's breaks for contrast).
From the year-by-year detail rerun data/detail_years.parquet (c_detail.py; no Owl solve). Real dollars.

Each break path's years fall in three phases, read under the breaking variant:
- 'taxable gone': the path's taxable account is empty while the plan draws from taxable that year (tx_gone);
- 'V0 pre-tax gone': not taxable gone, V0's pre-tax account is empty at the start of the year and the breaking
  variant's is not (V0 lives on Roth, the breaker still draws pre-tax);
- 'other': every other year.
Per phase: years, and breaker minus V0 sums of tax, ordinary income, pre-tax withdrawals and Roth withdrawals.
Writes tables/C3_break_phases.csv (one row per path x phase), C3_break_phases_summary.csv, C3_example.csv
(one path year by year) and C3.md.
"""

import numpy as np
import pandas as pd

from tu_common import DATA, KEY, md, save, write_md

EXAMPLE = ("demo", "base", "resampled_history", 38)


def phases(D, breaker):
    rows = []
    for k, x in D.groupby(KEY):
        a = x[x.variant == "V0"].set_index("year").sort_index()
        b = x[x.variant == breaker].set_index("year").sort_index()
        if not (b.fail.any() and not a.fail.any()):
            continue
        tgt = float(a.target.iloc[0])
        txg = b.tx_gone.astype(bool)
        v0_pre_gone = (~txg) & (a.bal_pretax < 1.0) & (b.bal_pretax >= 1.0)
        ph = pd.Series("other", index=a.index)
        ph[txg] = "taxable gone"
        ph[v0_pre_gone] = "V0 pre-tax gone"
        for name in ("taxable gone", "V0 pre-tax gone", "other", "all years"):
            m = ph.index if name == "all years" else ph.index[ph == name]
            r = dict(zip(KEY, k, strict=True))
            r.update(breaker=breaker, phase=name, years=len(m), target=tgt,
                     tax_diff_usd=float((b.tax[m] - a.tax[m]).sum()),
                     ordinary_income_diff_usd=float((b.ordinary_income[m] - a.ordinary_income[m]).sum()),
                     pretax_w_diff_usd=float((b.w_pretax[m] + b.x[m] - a.w_pretax[m] - a.x[m]).sum()),
                     roth_w_diff_usd=float((b.w_roth[m] - a.w_roth[m]).sum()),
                     V0_tax_usd=float(a.tax[m].sum()), breaker_tax_usd=float(b.tax[m].sum()),
                     shortfall_usd=float((b.need[m] - b.spend[m]).clip(lower=0).sum()))
            for c in ("tax_diff", "ordinary_income_diff", "pretax_w_diff", "roth_w_diff", "shortfall"):
                r[f"{c}_yrs"] = r[f"{c}_usd"] / tgt
            rows.append(r)
    return pd.DataFrame(rows)


def main():
    D = pd.read_parquet(f"{DATA}/detail_years.parquet")
    P = pd.concat([phases(D, "V7"), phases(D, "V6")], ignore_index=True)
    save(P, "C3_break_phases")
    rows = []
    for (br, name), x in P.groupby(["breaker", "phase"], sort=False):
        rows.append({"breaker": br, "phase": name, "paths": x[KEY].drop_duplicates().shape[0],
                     "paths_with_years": int((x.years > 0).sum()), "years_sum": int(x.years.sum()),
                     "tax_diff_usd_sum": x.tax_diff_usd.sum(), "tax_diff_yrs_median": x.tax_diff_yrs.median(),
                     "tax_diff_positive_paths": int((x.tax_diff_usd > 0.5).sum()),
                     "tax_diff_negative_paths": int((x.tax_diff_usd < -0.5).sum()),
                     "ordinary_income_diff_usd_sum": x.ordinary_income_diff_usd.sum(),
                     "pretax_w_diff_usd_sum": x.pretax_w_diff_usd.sum(), "roth_w_diff_usd_sum": x.roth_w_diff_usd.sum(),
                     "shortfall_usd_sum": x.shortfall_usd.sum()})
    S = pd.DataFrame(rows)
    save(S, "C3_break_phases_summary")
    c, p, s, i = EXAMPLE
    e = D[(D.case == c) & (D.plan == p) & (D.scenario == s) & (D.path == i) & D.variant.isin(["V0", "V7"])]
    cols = ["tax", "ordinary_income", "cap_target", "bal_pretax", "bal_roth", "w_pretax", "w_roth", "spend", "need",
            "tx_gone"]
    E = e.pivot(index="year", columns="variant", values=cols)
    E.columns = [f"{v}_{c}" for c, v in E.columns]
    E = E.reset_index()
    E.insert(1, "age", e[e.variant == "V0"].set_index("year").age.reindex(E.year).to_numpy())
    save(E, "C3_example")
    out = ["## C3. Where the extra tax on the break paths comes from", "",
           "Breaker minus V0, summed over the break paths' years in each phase. 'taxable gone': the path's taxable "
           "account is empty while the plan draws from taxable. 'V0 pre-tax gone': V0's pre-tax account is empty and "
           "the breaker's is not. Real dollars. Source: tables/C3_break_phases_summary.csv (per path: "
           "tables/C3_break_phases.csv).", "",
           md(S, floatfmt={k: "{:,.0f}" for k in S.columns if k.endswith("usd_sum")}), "",
           f"One path year by year: {c}, {p} plan, {s}, path {i}. Source: tables/C3_example.csv.", "",
           md(E[["year", "age", "V0_tx_gone", "V0_cap_target", "V0_ordinary_income", "V7_ordinary_income", "V0_tax",
                 "V7_tax", "V0_w_pretax", "V7_w_pretax", "V0_w_roth", "V7_w_roth", "V0_bal_pretax", "V7_bal_pretax",
                 "V0_bal_roth", "V7_bal_roth", "V7_spend"]], default="{:,.0f}"), ""]
    print(write_md("C3", "\n".join(out)))


if __name__ == "__main__":
    main()
