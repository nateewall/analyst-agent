"""When the top-up departures happen (from data/attrib_paths.parquet, c_attrib.py): the share of V7's
'Roth while pre-tax room was left' years and dollars, and of V0's and V7's pre-tax top-up above the cap, that fall
in years where the path's taxable account is empty while the plan draws from taxable ('taxable gone'); and in years
where the income cap cut pre-tax outflow. By group and plan, and by the path's outcome (V0 funded / V0 rule failure
etc., from data/b_paths.parquet). 100 paths, 10 scenarios.
Writes tables/C2_*.csv and C2.md.
"""

import pandas as pd

from tu_common import DATA, GROUPS, KEY, md, save, write_md

EV = {"rwpl": "Roth drawn while pre-tax room was left", "over_cap": "pre-tax top-up above the cap's room",
      "roth": "Roth top-up", "pretax": "pre-tax top-up", "topup": "any top-up"}


def shares(x, keys):
    rows = []
    for k, y in x.groupby(keys):
        k = k if isinstance(k, tuple) else (k,)
        tot_years = y.years_txgone.sum() + y.years_txok.sum()
        r = dict(zip(keys, k, strict=True))
        r["path_years"] = int(tot_years)
        r["taxable_gone_pct_of_path_years"] = 100 * y.years_txgone.sum() / tot_years
        r["cap_cut_pct_of_path_years"] = 100 * y.years_cut.sum() / tot_years
        for e in EV:
            ny = y[f"{e}_txgone_years"].sum() + y[f"{e}_txok_years"].sum()
            usd = y[f"{e}_txgone_usd"].sum() + y[f"{e}_txok_usd"].sum()
            r[f"{e}_years"] = int(ny)
            r[f"{e}_usd"] = usd
            r[f"{e}_years_taxable_gone_pct"] = 100 * y[f"{e}_txgone_years"].sum() / ny if ny else float("nan")
            r[f"{e}_usd_taxable_gone_pct"] = 100 * y[f"{e}_txgone_usd"].sum() / usd if usd else float("nan")
            r[f"{e}_years_cap_cut_pct"] = 100 * y[f"{e}_cut_years"].sum() / ny if ny else float("nan")
            r[f"{e}_years_L0_pct"] = 100 * y[f"{e}_L0_years"].sum() / ny if ny else float("nan")
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    A = pd.read_parquet(f"{DATA}/attrib_paths.parquet")
    W = pd.read_parquet(f"{DATA}/b_paths.parquet", columns=[*KEY, "group", "cls0", "cls7", "V0_success", "V7_success",
                                                             "V6_success"])
    A = A.merge(W, on=KEY, how="left", validate="m:1")
    T = shares(A, ["variant"])
    save(T, "C2_attrib_all")
    G = shares(pd.concat([A, A.assign(group="all")]), ["variant", "group", "plan"])
    G["group"] = pd.Categorical(G.group, GROUPS + ["all"], ordered=True)
    G = G.sort_values(["variant", "plan", "group"])
    save(G, "C2_attrib_by_group")
    A["outcome"] = "V0 funds, V7 funds"
    A.loc[(A.V0_success == 1) & (A.V7_success == 0), "outcome"] = "V0 funds, V7 fails"
    A.loc[A.cls0 == "rule", "outcome"] = "V0 rule failure"
    A.loc[A.cls0 == "market", "outcome"] = "V0 market failure"
    A.loc[A.cls0 == "tie", "outcome"] = "V0 tie"
    O = shares(A, ["variant", "outcome"])
    save(O, "C2_attrib_by_outcome")
    A["outcome7"] = A.cls7.map({"": "V7 funds", "market": "V7 market failure", "tie": "V7 tie", "rule": "V7 rule failure"})
    A.loc[(A.cls7 == "rule") & (A.V6_success == 1), "outcome7"] = "V7 rule failure, V6 funds"
    A.loc[(A.cls7 == "rule") & (A.V6_success == 0), "outcome7"] = "V7 rule failure, V6 fails"
    O7 = shares(A, ["variant", "outcome7"])
    save(O7, "C2_attrib_by_v7_outcome")
    cols = ["variant", "path_years", "taxable_gone_pct_of_path_years", "cap_cut_pct_of_path_years"]
    out = ["## C2. When the top-up departs from the order (100 paths, 10 scenarios, both plans)", "",
           "'Taxable gone': the path's taxable account is empty while the plan draws from taxable that year. "
           "Source: tables/C2_attrib_all.csv.", ""]
    rows = []
    for _, r in T.iterrows():
        for e in ("rwpl", "over_cap", "roth", "pretax"):
            rows.append({"variant": r.variant, "event": EV[e], "path-years": r[f"{e}_years"],
                         "$ real": r[f"{e}_usd"], "% of years in taxable-gone years": r[f"{e}_years_taxable_gone_pct"],
                         "% of $ in taxable-gone years": r[f"{e}_usd_taxable_gone_pct"],
                         "% of years with a cap cut": r[f"{e}_years_cap_cut_pct"],
                         "% of years with L = 0": r[f"{e}_years_L0_pct"]})
    out += [md(T[cols]), "", md(pd.DataFrame(rows), floatfmt={"$ real": "{:,.0f}"}), ""]
    sel = ["variant", "outcome", "path_years", "taxable_gone_pct_of_path_years", "rwpl_years", "rwpl_usd",
           "rwpl_usd_taxable_gone_pct", "over_cap_years", "over_cap_usd", "over_cap_usd_taxable_gone_pct"]
    out += ["By the path's outcome. Source: tables/C2_attrib_by_outcome.csv.", "",
            md(O[sel], floatfmt={"rwpl_usd": "{:,.0f}", "over_cap_usd": "{:,.0f}"}), ""]
    sel7 = [c if c != "outcome" else "outcome7" for c in sel]
    out += ["By the path's outcome under V7. Source: tables/C2_attrib_by_v7_outcome.csv.", "",
            md(O7[sel7], floatfmt={"rwpl_usd": "{:,.0f}", "over_cap_usd": "{:,.0f}"}), ""]
    sel = ["variant", "group", "plan", "taxable_gone_pct_of_path_years", "rwpl_years", "rwpl_usd_taxable_gone_pct",
           "over_cap_years", "over_cap_usd_taxable_gone_pct"]
    out += ["By group. Source: tables/C2_attrib_by_group.csv.", "", md(G[G.variant != "V6"][sel]), ""]
    print(write_md("C2", "\n".join(out)))


if __name__ == "__main__":
    main()
