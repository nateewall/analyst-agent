"""A and G. Failure rates of V0, V6 and V7: on 100 paths (mc100), Owl F03 on the same 100 paths, and on 1,000 paths
(s1001x1000, rule only; its first 100 paths are the mc100 paths). Per group x plan, per scenario x plan, pooled.
G: on 1,000 paths, paths that change outcome against V0, per scenario x plan.
Failure rate = 1 - probability_of_success (cell figure). Every cell has the same number of paths, so a mean over
cells is the pooled share of paths. faster_healthcare_costs is left out.
Writes tables/A_*.csv, A.md, G_*.csv, G.md.
"""

import numpy as np
import pandas as pd

from tu_common import GROUPS, PLANS, SCEN, VARS, group_sort, load, md, save, scen_sort, write_md

K3 = ["case", "plan", "scenario"]


def rates():
    c = load("cells")
    c = c[(c.status == "ok") & c.scenario.isin(SCEN)]
    r = c.pivot_table(index=["group", *K3], columns=["variant", "bank"], values="fig_probability_of_success")
    r.columns = [f"{v}_fail_{'100' if b == 'mc100' else '1000'}" for v, b in r.columns]
    r = 1 - r
    t = load("truth_cells")
    t = t[(t.status == "ok") & t.scenario.isin(SCEN)].set_index(K3)
    a = r.reset_index().merge((1 - t.fig_probability_of_success).rename("owl_fail").reset_index(), on=K3,
                              how="left", validate="1:1")
    for v in VARS:
        # whole numbers of paths on 100 paths: round so threshold counts compare whole numbers
        a[f"{v}_gap_pp"] = (100 * (a[f"{v}_fail_100"] - a.owl_fail)).round(6)
    return a


def agg(a, keys):
    cols = [f"{v}_fail_{b}" for v in VARS for b in ("100", "1000")] + ["owl_fail"]
    g = a.groupby(keys)
    out = g[cols].mean().mul(100)
    out.insert(0, "cells", g.size())
    for v in VARS:
        out[f"{v}_gap_pp"] = g[f"{v}_gap_pp"].mean()
        out[f"{v}_gap_pp_max"] = g[f"{v}_gap_pp"].max()
        out[f"{v}_cells_gap_over_2pp"] = g[f"{v}_gap_pp"].apply(lambda x: int((x > 2).sum()))
    out["V7_minus_V0_pp"] = out.V7_fail_100 - out.V0_fail_100
    out["V6_minus_V0_pp"] = out.V6_fail_100 - out.V0_fail_100
    out["V7_minus_V0_pp_1000"] = out.V7_fail_1000 - out.V0_fail_1000
    out["V6_minus_V0_pp_1000"] = out.V6_fail_1000 - out.V0_fail_1000
    return out.reset_index()


def cell_text(x, bank="100"):
    return f"{x[f'V0_fail_{bank}']:.2f} / {x[f'V6_fail_{bank}']:.2f} / {x[f'V7_fail_{bank}']:.2f}"


def main():
    a = rates()
    save(a, "A_case_rates")
    G = agg(a, ["group", "plan"])
    Gall = agg(a.assign(group="all"), ["group", "plan"])
    G = group_sort(pd.concat([G, Gall], ignore_index=True))
    save(G, "A_group_plan")
    S = scen_sort(agg(a, ["plan", "scenario"]), short=False)
    save(S, "A_scenario_plan")
    P = agg(a, ["plan"])
    Pall = agg(a.assign(plan="both"), ["plan"])
    P = pd.concat([P, Pall], ignore_index=True)
    save(P, "A_pooled")
    GS = agg(a, ["group", "plan", "scenario"])
    save(GS, "A_group_scenario_plan")
    # cells where V7 is worse / better than V0 (100 paths)
    d = a.assign(diff7=(100 * (a.V7_fail_100 - a.V0_fail_100)).round(6),
                 diff6=(100 * (a.V6_fail_100 - a.V0_fail_100)).round(6))
    cc = []
    for name, x in (("all", d), *[(g, d[d.group == g]) for g in GROUPS]):
        cc.append({"group": name, "cells": len(x),
                   "V7 lower than V0": int((x.diff7 < 0).sum()), "V7 same as V0": int((x.diff7 == 0).sum()),
                   "V7 higher than V0": int((x.diff7 > 0).sum()), "V7 minus V0 max pp": x.diff7.max(),
                   "V7 minus V0 min pp": x.diff7.min(),
                   "V6 lower than V0": int((x.diff6 < 0).sum()), "V6 higher than V0": int((x.diff6 > 0).sum()),
                   "V6 minus V0 max pp": x.diff6.max()})
    CC = pd.DataFrame(cc)
    save(CC, "A_cells_vs_v0")

    out = ["## A. Failure rates (share of paths that cannot fund the need)", "",
           "Each cell: failure % of V0 / V6 / V7. Mean over the cells (cases x 10 scenarios), which equals the pooled "
           "share of paths. 'Owl' is Owl F03 with hindsight on the same 100 paths.", ""]
    rows = []
    for _, x in P.iterrows():
        rows.append({"plan": x.plan, "paths (100-path set)": int(x.cells * 100),
                     "rule, 100 paths: V0 / V6 / V7": cell_text(x), "Owl, same paths": f"{x.owl_fail:.2f}",
                     "rule, 1,000 paths: V0 / V6 / V7": cell_text(x, "1000"),
                     "gap to Owl (pp): V0 / V6 / V7": f"{x.V0_gap_pp:+.2f} / {x.V6_gap_pp:+.2f} / {x.V7_gap_pp:+.2f}"})
    out += ["### Pooled. Source: tables/A_pooled.csv.", "", md(pd.DataFrame(rows)), ""]
    for name, D, k in (("group", G, "group"), ("scenario", S, "scenario")):
        rows = []
        for _, x in (scen_sort(D) if k == "scenario" else D).iterrows():
            rows.append({k: x[k], "plan": x.plan, "rule 100: V0 / V6 / V7": cell_text(x),
                         "Owl": f"{x.owl_fail:.2f}", "rule 1,000: V0 / V6 / V7": cell_text(x, "1000"),
                         "V7 minus V0 (pp)": f"{x.V7_minus_V0_pp:+.2f}", "V6 minus V0 (pp)": f"{x.V6_minus_V0_pp:+.2f}",
                         "cells gap>2pp V0 / V6 / V7": f"{x.V0_cells_gap_over_2pp} / {x.V6_cells_gap_over_2pp} / "
                                                       f"{x.V7_cells_gap_over_2pp}"})
        src = "A_group_plan" if k == "group" else "A_scenario_plan"
        out += [f"### By {name} and plan (failure %). Source: tables/{src}.csv.", "", md(pd.DataFrame(rows)), ""]
    out += ["### Cells where V7 or V6 differs from V0 (100 paths, both plans). Source: tables/A_cells_vs_v0.csv.", "",
            md(CC, floatfmt={c: "{:+.0f}" for c in CC.columns if "pp" in c}), ""]
    print(write_md("A", "\n".join(out)))

    # ---------------- G: 1,000 paths, outcome flips against V0
    p = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success"])
    p = p[p.scenario.isin(SCEN)]
    w = p.pivot_table(index=["case", "plan", "scenario", "path"], columns="variant", values="success").reset_index()
    rows = []
    for (plan, sc), x in w.groupby(["plan", "scenario"]):
        r = {"plan": plan, "scenario": sc, "paths": len(x)}
        for v in VARS:
            r[f"{v}_fails"] = int((x[v] == 0).sum())
        for v in ("V6", "V7"):
            r[f"{v}_funds_V0_fails"] = int(((x[v] == 1) & (x.V0 == 0)).sum())
            r[f"{v}_fails_V0_funds"] = int(((x[v] == 0) & (x.V0 == 1)).sum())
        r["V7_funds_V6_fails"] = int(((x.V7 == 1) & (x.V6 == 0)).sum())
        r["V7_fails_V6_funds"] = int(((x.V7 == 0) & (x.V6 == 1)).sum())
        rows.append(r)
    F = scen_sort(pd.DataFrame(rows), short=False)
    tot = F.drop(columns=["plan", "scenario"]).sum()
    F = pd.concat([F, pd.DataFrame([{"plan": "both", "scenario": "all 10", **tot.to_dict()}])], ignore_index=True)
    for v in VARS:
        F[f"{v}_fail_pct"] = 100 * F[f"{v}_fails"] / F.paths
    save(F, "G_1000_flips")
    # the same on the 100-path set for reference, and the overlap check (first 100 of the 1,000 are mc100)
    p1 = load("paths_mc100", columns=["case", "plan", "scenario", "variant", "path", "success", "first_fail_year"])
    p1 = p1[p1.scenario.isin(SCEN)]
    p2 = load("paths_1000", columns=["case", "plan", "scenario", "variant", "path", "success", "first_fail_year"])
    p2 = p2[p2.scenario.isin(SCEN) & (p2.path < 100)]
    m = p1.merge(p2, on=["case", "plan", "scenario", "variant", "path"], suffixes=("_100", "_1000"))
    ov = m.groupby("variant").apply(lambda x: pd.Series({
        "paths": len(x), "success_equal": int((x.success_100 == x.success_1000).sum()),
        "first_fail_equal": int((x.first_fail_year_100 == x.first_fail_year_1000).sum())})).reset_index()
    save(ov, "G_bank_overlap")
    Fd = scen_sort(F[F.scenario != "all 10"])
    Fd = pd.concat([Fd, F[F.scenario == "all 10"]], ignore_index=True)
    cols = ["plan", "scenario", "paths", "V0_fail_pct", "V6_fail_pct", "V7_fail_pct", "V7_funds_V0_fails",
            "V7_fails_V0_funds", "V6_funds_V0_fails", "V6_fails_V0_funds", "V7_funds_V6_fails", "V7_fails_V6_funds"]
    out = ["## G. 1,000-path check (s1001x1000, rule only, 10 scenarios)", "",
           "Failure % per variant and the paths that change outcome against V0. Source: tables/G_1000_flips.csv.", "",
           md(Fd[cols], floatfmt={c: "{:.2f}" for c in cols if c.endswith("pct")}), "",
           "The first 100 paths of the 1,000-path set are the 100-path set: per-path success and first failing year "
           "agree on these counts of paths. Source: tables/G_bank_overlap.csv.", "", md(ov), ""]
    print(write_md("G", "\n".join(out)))


if __name__ == "__main__":
    main()
