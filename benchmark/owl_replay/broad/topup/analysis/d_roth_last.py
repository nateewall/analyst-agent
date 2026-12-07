"""D. The cost to the Roth-last preference: roth_while_pretax_left (the top-up drew Roth while pre-tax top-up room
was left after the fill; $ = Roth drawn) for V7 and V6 (0 for V0 by construction), from each cell's main-replay
counters. By group, scenario and plan: % of path-years, % of paths, $ per event-year, $ as % of the lifetime need
(need x path-years, real, as the broad run). The age profile from the counters' by-year arrays. Then what is left
at the end on paths all three variants fund: pre-tax, HSA, Roth and taxable (real), and the heirs' tax on pre-tax
and HSA. The heirs' rate is read from the data: heirs = taxable + Roth + (1 - rate) x (pre-tax + HSA) on every
funded path (rules.py), so rate = 1 - (heirs - taxable - Roth) / (pre-tax + HSA), median per case over V0's funded
paths with pre-tax + HSA above $10,000; its spread is reported.
Writes tables/D_*.csv and D.md.
"""

import json

import numpy as np
import pandas as pd

from tu_common import BANKS, DATA, GROUPS, PLANS, SCEN, md, save, scen_sort, write_md

EVENTS = ("roth_while_pretax_left", "topup_roth", "topup_pretax", "topup_pretax_over_cap", "topup_any")


def tidy(c, events):
    rows = []
    for _, r in c.iterrows():
        for e in events:
            rows.append({"variant": r.variant, "bank": r.bank, "group": r.group, "case": r.case, "plan": r.plan,
                         "scenario": r.scenario, "event": e, "py": r[f"ev_{e}_py"], "paths": r[f"ev_{e}_paths"],
                         "usd": r[f"ev_{e}_usd"], "py_total": r.py_total, "paths_total": r.paths_total,
                         "need_years": r.target * r.py_total, "by_year": r[f"ev_{e}_by_year"], "age0": r.age0,
                         "horizon": r.horizon})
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
    t = tidy(c, EVENTS)
    save(t.drop(columns=["by_year"]), "D_events_by_cell")
    A = agg(t, ["variant", "bank", "plan"])
    A2 = agg(t.assign(plan="both"), ["variant", "bank", "plan"])
    A = pd.concat([A, A2], ignore_index=True)
    save(A, "D_all")
    G = agg(t, ["variant", "bank", "group", "plan"])
    save(G, "D_by_group")
    S = agg(t, ["variant", "bank", "scenario", "plan"])
    save(S, "D_by_scenario")
    # share of each variant's Roth top-up dollars that were drawn while pre-tax room was left
    piv = A.pivot_table(index=["variant", "bank", "plan"], columns="event", values="usd").reset_index()
    piv["roth_while_pretax_left_share_of_roth_topup_pct"] = 100 * piv.roth_while_pretax_left / piv.topup_roth
    save(piv, "D_share_of_roth_topup")

    # age profile (mc100, 10 scenarios, both plans): event path-years / path-years alive at that age
    rows = []
    for (v, bank), x in t[t.event.isin(["roth_while_pretax_left", "topup_roth", "topup_pretax_over_cap"])].groupby(
            ["variant", "bank"]):
        acc = {}
        for _, r in x.iterrows():
            by = json.loads(r.by_year)
            for n, k in enumerate(by):
                age = int(r.age0 + n)
                a = acc.setdefault((r.event, age), [0, 0])
                a[0] += k
                a[1] += r.paths_total
        for (e, age), (k, tot) in acc.items():
            rows.append({"variant": v, "bank": bank, "event": e, "age": age, "event_path_years": k, "path_years": tot})
    AG = pd.DataFrame(rows)
    AG["band"] = pd.cut(AG.age, [0, 64, 69, 74, 79, 84, 89, 200], labels=["<65", "65-69", "70-74", "75-79", "80-84",
                                                                          "85-89", "90+"])
    AB = AG.groupby(["variant", "bank", "event", "band"], observed=True)[["event_path_years", "path_years"]].sum()
    AB = AB.reset_index()
    AB["pct_path_years"] = 100 * AB.event_path_years / AB.path_years
    save(AG, "D_age_profile_by_age")
    save(AB, "D_age_profile")

    # what is left at the end, on paths all three variants fund (mc100, 10 scenarios)
    W = pd.read_parquet(f"{DATA}/b_paths.parquet")
    v0f = W[(W.V0_success == 1)].copy()
    den = v0f.V0_end_pretax + v0f.V0_end_hsa
    ok = den > 10000
    v0f = v0f[ok]
    v0f["rate"] = 1 - (v0f.V0_heirs - v0f.V0_end_taxable - v0f.V0_end_roth) / (v0f.V0_end_pretax + v0f.V0_end_hsa)
    nu = v0f.groupby("case").rate.agg(["median", "min", "max", "size"]).reset_index()
    nu.columns = ["case", "heirs_rate", "rate_min", "rate_max", "paths_used"]
    save(nu, "D_heirs_rate_by_case")
    F = W[(W.V0_success == 1) & (W.V6_success == 1) & (W.V7_success == 1)].merge(nu[["case", "heirs_rate"]], on="case")
    rows = []
    for (grp, plan), x in pd.concat([F, F.assign(group="all")]).groupby(["group", "plan"]):
        r = {"group": grp, "plan": plan, "paths": len(x)}
        for v in ("V0", "V6", "V7"):
            for a in ("pretax", "roth", "hsa", "taxable"):
                r[f"{v}_end_{a}_mean_yrs"] = (x[f"{v}_end_{a}"] / x.target).mean()
            r[f"{v}_heirs_tax_mean_yrs"] = (x.heirs_rate * (x[f"{v}_end_pretax"] + x[f"{v}_end_hsa"]) / x.target).mean()
            r[f"{v}_heirs_mean_yrs"] = (x[f"{v}_heirs"] / x.target).mean()
            r[f"{v}_roth_share_of_end_pct"] = 100 * x[f"{v}_end_roth"].sum() / sum(
                x[f"{v}_end_{a}"].sum() for a in ("pretax", "roth", "hsa", "taxable"))
        for v in ("V6", "V7"):
            r[f"{v}_minus_V0_pretax_median_yrs"] = ((x[f"{v}_end_pretax"] - x.V0_end_pretax) / x.target).median()
            r[f"{v}_minus_V0_roth_median_yrs"] = ((x[f"{v}_end_roth"] - x.V0_end_roth) / x.target).median()
            r[f"{v}_minus_V0_heirs_median_yrs"] = ((x[f"{v}_heirs"] - x.V0_heirs) / x.target).median()
            r[f"{v}_minus_V0_heirs_mean_yrs"] = ((x[f"{v}_heirs"] - x.V0_heirs) / x.target).mean()
            r[f"{v}_minus_V0_tax_mean_yrs"] = ((x[f"{v}_lifetime_tax"] - x.V0_lifetime_tax) / x.target).mean()
            r[f"{v}_heirs_higher_paths"] = int((x[f"{v}_heirs"] > x.V0_heirs + 1).sum())
            r[f"{v}_heirs_lower_paths"] = int((x[f"{v}_heirs"] < x.V0_heirs - 1).sum())
        rows.append(r)
    E = pd.DataFrame(rows)
    E["group"] = pd.Categorical(E.group, GROUPS + ["all"], ordered=True)
    E = E.sort_values(["plan", "group"])
    save(E, "D_end_balances_all_fund")

    # markdown
    out = ["## D. The cost to Roth last", "",
           "roth_while_pretax_left: the top-up drew Roth while pre-tax top-up room was left after the fill. "
           "$ = Roth drawn, real. Lifetime need = need x path-years, real. 10 scenarios.", ""]
    a = A[A.event == "roth_while_pretax_left"]
    out += ["All cases. Source: tables/D_all.csv.", "",
            md(a[["variant", "bank", "plan", "py", "pct_path_years", "paths", "pct_paths", "usd_per_event_year",
                  "usd_pct_of_lifetime_need"]], floatfmt={"usd_per_event_year": "{:,.0f}"}), "",
            "Share of the Roth top-up dollars drawn while pre-tax room was left. Source: tables/D_share_of_roth_topup.csv.",
            "", md(piv[["variant", "bank", "plan", "topup_roth", "roth_while_pretax_left",
                        "roth_while_pretax_left_share_of_roth_topup_pct"]],
                   floatfmt={"topup_roth": "{:,.0f}", "roth_while_pretax_left": "{:,.0f}"}), ""]
    for name, D, k in (("group", G, "group"), ("scenario", S, "scenario")):
        x = D[(D.event == "roth_while_pretax_left") & (D.bank == "mc100") & D.variant.isin(["V6", "V7"])]
        x = x.pivot_table(index=[k, "plan"], columns="variant",
                          values=["pct_path_years", "pct_paths", "usd_per_event_year", "usd_pct_of_lifetime_need"])
        x.columns = [f"{v} {c}" for c, v in x.columns]
        x = x.reset_index()
        if k == "scenario":
            x = scen_sort(x)
        else:
            x["group"] = pd.Categorical(x.group, GROUPS, ordered=True)
            x = x.sort_values(["plan", "group"])
        out += [f"By {name}, 100 paths. Source: tables/D_by_{name}.csv.", "",
                md(x, floatfmt={c: "{:,.0f}" for c in x.columns if "usd_per" in c}), ""]
    ab = AB[(AB.bank == "mc100")].pivot_table(index="band", columns=["event", "variant"], values="pct_path_years",
                                               observed=True)
    ab.columns = [f"{e} {v}" for e, v in ab.columns]
    out += ["Age profile, % of path-years at that age (100 paths, both plans, 10 scenarios). "
            "Source: tables/D_age_profile.csv.", "", md(ab.reset_index()), ""]
    out += ["End balances on paths all three variants fund, mean, in years of the need; heirs' tax = rate x "
            "(pre-tax + HSA). Source: tables/D_end_balances_all_fund.csv.", "", md(E, default="{:.3f}"), "",
            "Heirs' rate read from the data, per case. Source: tables/D_heirs_rate_by_case.csv.", "",
            md(nu, floatfmt={"heirs_rate": "{:.4f}", "rate_min": "{:.4f}", "rate_max": "{:.4f}"}), ""]
    print(write_md("D", "\n".join(out)))


if __name__ == "__main__":
    main()
