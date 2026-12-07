"""A. Failure rates of the rule (V0) per case, plan and scenario, with Owl's failure rate on the same paths.

Failure rate = 1 - probability_of_success. Rule: V0 on mc100 (100 paths) and s1001x1000 (1,000 paths; its
first 100 paths are mc100's). Owl: per-path truth on mc100, CFG=F03 (all scenarios) and CFG=today (base).
Writes tables/A_case_rates.csv, A_group_scenario.csv, A_scenario_all.csv, A.md.
"""

import pandas as pd

from common import GROUPS, PLANS, SCEN, SCEN_SHORT, cells, load, md, save, write_md


def main():
    c = cells()
    c = c[(c.status == "ok") & (c.variant == "V0")]
    r = c.pivot_table(index=["group", "case", "plan", "scenario"], columns="bank", values="fig_probability_of_success")
    r = (1 - r).rename(columns={"mc100": "v0_fail_100", "s1001x1000": "v0_fail_1000"})
    t = load("truth_cells")
    t = t[t.status == "ok"].pivot_table(index=["case", "plan", "scenario"], columns="cfg",
                                        values="fig_probability_of_success")
    t = (1 - t).rename(columns={"F03": "owl_fail_F03", "today": "owl_fail_today"})
    a = r.reset_index().merge(t.reset_index(), on=["case", "plan", "scenario"], how="left")
    # On 100 paths every rate is a whole number of paths, so the gap is a whole number of points; round it
    # so the threshold counts below compare whole numbers, not floating-point noise (2026-12-06 fix).
    a["gap_pp"] = (100 * (a.v0_fail_100 - a.owl_fail_F03)).round(6)
    save(a, "A_case_rates")

    a10 = a[a.scenario.isin(SCEN)]
    g = a10.groupby(["group", "plan", "scenario"]).agg(
        cases=("case", "nunique"), v0_fail_100=("v0_fail_100", "mean"), owl_fail_F03=("owl_fail_F03", "mean"),
        v0_fail_1000=("v0_fail_1000", "mean"), gap_pp=("gap_pp", "mean"), gap_pp_max=("gap_pp", "max")).reset_index()
    save(g, "A_group_scenario")
    s = a10.groupby(["plan", "scenario"]).agg(
        cells=("case", "size"), v0_fail_100=("v0_fail_100", "mean"), owl_fail_F03=("owl_fail_F03", "mean"),
        v0_fail_1000=("v0_fail_1000", "mean"), gap_pp=("gap_pp", "mean"), gap_pp_max=("gap_pp", "max"),
        cells_gap_over_2pp=("gap_pp", lambda x: int((x > 2).sum())),
        cells_gap_at_least_2pp=("gap_pp", lambda x: int((x >= 2).sum())),
        cells_gap_over_5pp=("gap_pp", lambda x: int((x > 5).sum())),
        cells_v0_better=("gap_pp", lambda x: int((x < 0).sum()))).reset_index()
    save(s, "A_scenario_all")

    out = ["## A. Failure rates (share of paths that cannot fund the need)", "",
           "Cell text: rule V0 on 100 paths / Owl F03 on the same 100 paths / rule V0 on 1,000 paths. "
           "Mean over the cases of the group. Source: tables/A_group_scenario.csv.", ""]
    for p in PLANS:
        gp = g[g.plan == p]
        rows = []
        for sc in SCEN:
            row = {"scenario": sc}
            for gr in GROUPS:
                x = gp[(gp.group == gr) & (gp.scenario == sc)]
                if len(x):
                    x = x.iloc[0]
                    row[gr] = f"{100 * x.v0_fail_100:.1f} / {100 * x.owl_fail_F03:.1f} / {100 * x.v0_fail_1000:.1f}"
            rows.append(row)
        out += [f"### {p} plan (failure %, rule / Owl / rule 1,000)", "", md(pd.DataFrame(rows)), ""]
    sd = s.copy()
    for k in ("v0_fail_100", "owl_fail_F03", "v0_fail_1000"):
        sd[k] = (100 * sd[k]).round(2)
    sd["gap_pp"] = sd.gap_pp.round(2)
    sd["gap_pp_max"] = sd.gap_pp_max.round(1)
    sd["scenario"] = pd.Categorical(sd.scenario, SCEN, ordered=True)
    sd = sd.sort_values(["plan", "scenario"])
    sd["scenario"] = sd.scenario.map(SCEN_SHORT)
    out += ["### All 52 cases, per scenario and plan (failure %; gap = rule minus Owl, points). "
            "Source: tables/A_scenario_all.csv.", "", md(sd), ""]
    # today's Owl on the base scenario beside F03
    b = a[(a.scenario == "base") & a.owl_fail_today.notna()]
    out += [f"Base scenario, Owl today against Owl F03 (cells with both: {len(b)}): mean failure "
            f"{100 * b.owl_fail_today.mean():.2f}% against {100 * b.owl_fail_F03.mean():.2f}%.", ""]
    print(write_md("A", "\n".join(out)))


if __name__ == "__main__":
    main()
