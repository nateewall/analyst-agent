"""Headline totals for the report summary, each from the extracted data (one place to cite).
Writes tables/S_totals.csv.
"""

import pandas as pd

from common import SCEN, load, save


def main():
    rows = []

    def add(k, v, src):
        rows.append({"quantity": k, "value": v, "from": src})

    b = pd.read_parquet("data/b_paths_v0.parquet")
    b = b[b.scenario.isin(SCEN)]
    n = len(b)
    add("path-plan-scenarios on 100 paths (52 cases x 2 plans x 10 scenarios x 100)", n, "b_paths_v0")
    add("rule V0 fails", int((b.success == 0).sum()), "b_paths_v0")
    add("rule V0 failure rate %", round(100 * (b.success == 0).mean(), 2), "b_paths_v0")
    add("Owl F03 fails", int((b.owl_success == 0).sum()), "b_paths_v0")
    add("Owl F03 failure rate %", round(100 * (b.owl_success == 0).mean(), 2), "b_paths_v0")
    for k in ("market", "tie", "rule"):
        add(f"rule failures classed {k}", int((b.cls == k).sum()), "b_paths_v0")
    add("rule failures classed rule, % of all paths", round(100 * (b.cls == "rule").mean(), 2), "b_paths_v0")
    add("rule failures classed rule, % of rule failures",
        round(100 * (b.cls == "rule").sum() / (b.success == 0).sum(), 2), "b_paths_v0")
    add("rule failures classed market, % of rule failures",
        round(100 * (b.cls == "market").sum() / (b.success == 0).sum(), 2), "b_paths_v0")
    add("rule funds, Owl fails by more than 0.1%", int((b.rev == "rev").sum()), "b_paths_v0")
    add("rule funds, Owl fails within 0.1%", int((b.rev == "rev_tie").sum()), "b_paths_v0")
    pk = load("paths_1000", columns=["scenario", "variant", "success"])
    pk = pk[(pk.variant == "V0") & pk.scenario.isin(SCEN)]
    add("1,000 paths: path-plan-scenarios", len(pk), "paths_1000")
    add("1,000 paths: rule V0 failure rate %", round(100 * (pk.success == 0).mean(), 2), "paths_1000")
    c = load("cells")
    c = c[(c.status == "ok") & (c.variant == "V0") & (c.bank == "mc100") & c.scenario.isin(SCEN)]
    add("100 paths: path-years of V0 (both plans, 10 scenarios)", int(c.py_total.sum()), "cells")
    S = pd.DataFrame(rows)
    save(S, "S_totals")
    print(S.to_string())


if __name__ == "__main__":
    main()
