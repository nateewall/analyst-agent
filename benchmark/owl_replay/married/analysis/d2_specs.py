"""(full married grid) D by spec: how often each guardrail of V0 fires for couples, per spec, with the single versions
of the same specs and the single broad run's groups beside it (share of path-years / share of paths, and real dollars
as a share of the lifetime need), 100 paths, 10 scenarios, both plans and per plan.

Full scope only (MARRIED_ANALYSIS_SCOPE=full). Reads tables_full/D_events_by_case.csv (d_guardrails.py) and
data_full/cells.parquet (the single side grid's groups). Writes tables_full/D2_*.csv and D2.md.
"""

import os

import pandas as pd

from common import FULL, SPEC_ORDER, TABLES, load, md, save, spec_of, write_md
from d_guardrails import EVENTS, LABEL

assert FULL, "d2_specs.py is a full-scope section (set MARRIED_ANALYSIS_SCOPE=full)"
SHOW = ["income_cap_binding", "income_cap_conv_cut", "income_cap_w1_cut", "rmd_over_cap", "xmax", "hsa_cap_shares",
        "topup_any", "topup_taxable", "topup_pretax", "topup_hsa", "topup_roth", "topup_exhausted",
        "cap_cut_then_topup_pretax", "share_on_empty_pretax", "share_on_empty_roth", "plan_edge_taxable",
        "plan_edge_hsa", "plan_edge_pretax", "rmd_floor", "rmd_unmet", "plan_edge_drain", "income_cap_cut_headroom",
        "irmaa_tier_above_plan", "roth_retainer_breach", "topup_pretax_over_cap", "rmd_over_cap_p1", "rmd_over_cap_p2"]
SET_LABEL = {"m1": "married", "single_version": "single version", "side_e1": "single 52"}


def main():
    E = pd.read_csv(os.path.join(TABLES, "D_events_by_case.csv"))
    E = E[E.set.isin(SET_LABEL)]
    c = load("cells", columns=["case", "group", "set", "status"])
    grp = c[(c.set == "side_e1") & (c.status == "ok")].drop_duplicates("case").set_index("case").group
    E["spec"] = [grp.get(k, spec_of(k)) if s == "side_e1" else spec_of(k) for k, s in zip(E.case, E.set)]
    rows = []
    for plan_lab, X in (("both", E), ("optimized", E[E.plan == "optimized"]), ("base", E[E.plan == "base"])):
        g = X.groupby(["set", "spec", "event"]).agg(py=("py", "sum"), py_total=("py_total", "sum"),
                                                    paths=("paths", "sum"), paths_total=("paths_total", "sum"),
                                                    usd=("usd", "sum"), need_years=("need_years", "sum"),
                                                    records=("case", "nunique")).reset_index()
        g["plan"] = plan_lab
        rows.append(g)
    G = pd.concat(rows, ignore_index=True)
    G["pct_path_years"] = 100 * G.py / G.py_total
    G["pct_paths"] = 100 * G.paths / G.paths_total
    G["usd_pct_of_lifetime_need"] = 100 * G.usd / G.need_years
    G = G[G.event.isin(EVENTS)]
    save(G, "D2_events_by_spec")

    def wide(set_name, plan, value):
        X = G[(G.set == set_name) & (G.plan == plan) & G.event.isin(SHOW)]
        w = X.pivot_table(index="event", columns="spec", values=value).reindex(SHOW)
        cols = [s for s in SPEC_ORDER if s in w.columns] + [s for s in w.columns if s not in SPEC_ORDER]
        w = w[cols]
        w.index = [LABEL.get(e, e) for e in w.index]
        return w

    out = ["## D by spec: guardrail activity of V0 (full married grid)", "",
           "Share of path-years / share of paths, 100 paths, 10 scenarios (tables_full/D2_events_by_spec.csv).", ""]
    tabs = {}
    for set_name in ("m1", "single_version", "side_e1"):
        for plan in ("both", "optimized", "base"):
            py = wide(set_name, plan, "pct_path_years")
            pp = wide(set_name, plan, "pct_paths")
            T = py.copy().astype(object)
            for col in py.columns:
                T[col] = [f"{a:.1f} / {b:.1f}" if pd.notna(a) else "-" for a, b in zip(py[col], pp[col])]
            T = T.reset_index().rename(columns={"index": "guardrail"})
            tabs[(set_name, plan)] = T
            name = f"D2_event_table_{set_name}_{plan}"
            save(T, name)
            if plan == "both" or set_name == "m1":
                out += [f"{SET_LABEL[set_name]}, plan {plan} (tables_full/{name}.csv):", "", md(T), ""]
    usd = wide("m1", "both", "usd_pct_of_lifetime_need").reset_index().rename(columns={"index": "guardrail"})
    save(usd, "D2_usd_pct_need_m1")
    out += ["Married, dollars as % of the lifetime need, both plans (tables_full/D2_usd_pct_need_m1.csv):", "",
            md(usd), ""]
    write_md("D2", "\n".join(out))


if __name__ == "__main__":
    main()
