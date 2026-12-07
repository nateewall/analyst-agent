"""E. The income cap under each top-up (V0, V6, V7), from the main-replay counters of every ok cell, 10 scenarios:
- income_cap_binding: the cap cut pre-tax outflow (step 3; the same decision in all three variants)
- cap_cut_then_topup_pretax: the cap cut pre-tax outflow and the top-up drew pre-tax money in the same year
- topup_pretax_in_room / topup_pretax_over_cap: pre-tax top-up dollars within / above the cap's remaining room L
- topup_raised_income_over_cap: ordinary income after the top-up above max(cap target, income after the cut)
- rmd_over_cap: the RMD alone above the cap
Top-up mix by account (share of top-up dollars). Numerical checks per variant on the per-path data.
Writes tables/E_*.csv and E.md.
"""

import numpy as np
import pandas as pd

from tu_common import ACCT, DATA, GROUPS, SCEN, md, save, scen_sort, write_md

CAP_EVENTS = ("income_cap_binding", "cap_cut_then_topup_pretax", "topup_pretax_in_room", "topup_pretax_over_cap",
              "topup_raised_income_over_cap", "rmd_over_cap", "topup_any", "topup_exhausted")
MIX = ("topup_taxable", "topup_pretax", "topup_hsa", "topup_roth")


def tidy(c, events):
    rows = []
    for _, r in c.iterrows():
        for e in events:
            rows.append({"variant": r.variant, "bank": r.bank, "group": r.group, "case": r.case, "plan": r.plan,
                         "scenario": r.scenario, "event": e, "py": r[f"ev_{e}_py"], "paths": r[f"ev_{e}_paths"],
                         "usd": r[f"ev_{e}_usd"], "py_total": r.py_total, "paths_total": r.paths_total,
                         "need_years": r.target * r.py_total})
    return pd.DataFrame(rows)


def agg(t, keys):
    g = t.groupby(keys + ["event"]).agg(py=("py", "sum"), py_total=("py_total", "sum"), paths=("paths", "sum"),
                                         paths_total=("paths_total", "sum"), usd=("usd", "sum"),
                                         need_years=("need_years", "sum")).reset_index()
    g["pct_path_years"] = 100 * g.py / g.py_total
    g["pct_paths"] = 100 * g.paths / g.paths_total
    g["usd_per_event_year"] = g.usd / g.py.where(g.py > 0)
    g["usd_pct_of_lifetime_need"] = 100 * g.usd / g.need_years
    return g


def main():
    c = pd.read_parquet(f"{DATA}/cells.parquet")
    c = c[(c.status == "ok") & c.scenario.isin(SCEN)]
    t = tidy(c, CAP_EVENTS + MIX)
    A = pd.concat([agg(t, ["variant", "bank", "plan"]), agg(t.assign(plan="both"), ["variant", "bank", "plan"])],
                  ignore_index=True)
    save(A, "E_cap_all")
    G = agg(t, ["variant", "bank", "group", "plan"])
    save(G, "E_cap_by_group")
    S = agg(t, ["variant", "bank", "scenario", "plan"])
    save(S, "E_cap_by_scenario")
    # top-up mix by account, mc100, group x plan x variant
    m = t[t.event.isin(MIX + ("topup_any",)) & (t.bank == "mc100")]
    rows = []
    for (grp, plan, v), x in pd.concat([m, m.assign(group="all")]).groupby(["group", "plan", "variant"]):
        tot = x[x.event == "topup_any"].usd.sum()
        r = {"group": grp, "plan": plan, "variant": v,
             "topup_pct_of_lifetime_need": 100 * tot / x[x.event == "topup_any"].need_years.sum()}
        for e in MIX:
            r[e.replace("topup_", "") + "_pct"] = 100 * x[x.event == e].usd.sum() / tot
        rows.append(r)
    MX = pd.DataFrame(rows)
    MX["group"] = pd.Categorical(MX.group, GROUPS + ["all"], ordered=True)
    MX = MX.sort_values(["plan", "group", "variant"])
    save(MX, "E_topup_mix")

    # numerical checks per variant (mc100 per-path data, all 11 scenarios)
    p = pd.read_parquet(f"{DATA}/paths_mc100.parquet")
    rows = []
    for v, x in p.groupby("variant"):
        f = x[x.success == 0]
        money = [c for c in x.columns if c.startswith(("fail_start_", "fail_left_", "end_", "lifetime_", "pp_"))
                 or c in ("spending", "heirs")]
        rows.append({"variant": v, "paths": len(x), "failing": len(f),
                     "nan_spending": int(x.spending.isna().sum()),
                     "negative_money_values": int((x[money].fillna(0) < -0.005).sum().sum()),
                     "failing_without_fail_year": int((f.first_fail_year < 0).sum()),
                     "max_left_after_fail_taxable": f.fail_left_taxable.max(),
                     "max_left_after_fail_pretax": f.fail_left_pretax.max(),
                     "max_left_after_fail_roth": f.fail_left_roth.max(),
                     "failing_with_hsa_left": int((f.fail_left_hsa > 1).sum()),
                     "max_hsa_left_after_fail": f.fail_left_hsa.max()})
    NC = pd.DataFrame(rows)
    save(NC, "E_numeric_checks")

    out = ["## E. The income cap under each top-up", "",
           "10 scenarios, real dollars. Lifetime need = need x path-years. Source: tables/E_cap_all.csv.", ""]
    x = A[A.event.isin(CAP_EVENTS) & (A.plan == "both")]
    out += [md(x[["event", "variant", "bank", "py", "pct_path_years", "paths", "pct_paths", "usd", "usd_per_event_year",
                  "usd_pct_of_lifetime_need"]],
               floatfmt={"usd": "{:,.0f}", "usd_per_event_year": "{:,.0f}", "usd_pct_of_lifetime_need": "{:.3f}"}), ""]
    for e in ("topup_pretax_over_cap", "topup_raised_income_over_cap", "cap_cut_then_topup_pretax"):
        y = G[(G.event == e) & (G.bank == "mc100")].pivot_table(index=["group", "plan"], columns="variant",
                                                                values="pct_path_years").reset_index()
        y["group"] = pd.Categorical(y.group, GROUPS, ordered=True)
        out += [f"{e}, % of path-years by group (100 paths). Source: tables/E_cap_by_group.csv.", "",
                md(y.sort_values(["plan", "group"])), ""]
        z = scen_sort(S[(S.event == e) & (S.bank == "mc100")].pivot_table(
            index=["scenario", "plan"], columns="variant", values="pct_path_years").reset_index())
        out += [f"{e}, % of path-years by scenario (100 paths). Source: tables/E_cap_by_scenario.csv.", "", md(z), ""]
    out += ["Top-up mix: share of top-up dollars from each account, 100 paths. Source: tables/E_topup_mix.csv.", "",
            md(MX, default="{:.1f}"), "", "Numerical checks (100 paths, 11 scenarios). Source: tables/E_numeric_checks.csv.",
            "", md(NC, default="{:.4f}"), ""]
    print(write_md("E", "\n".join(out)))


if __name__ == "__main__":
    main()
