"""H. The rule on Owl's own mean path, V0 against V6 and V7: tables from the build checks' file
topup/checks/out/meanpath_v0_v6_v7.json (checks/d_meanpath.py; no Owl solve). Per variant: rows funded, heirs
against Owl's plan, and the top-up events on that path. Writes tables/H_*.csv and H.md.
"""

import json
import os

import pandas as pd

from tu_common import TOPUP, md, save, write_md

SRC = os.path.join(TOPUP, "checks", "out", "meanpath_v0_v6_v7.json")


def main():
    m = json.load(open(SRC))
    rows = []
    for v, d in m["summary"].items():
        for plan, s in d.items():
            rows.append({"variant": v, "plan": plan, **{k: s[k] for k in (
                "rows", "funded", "heirs_err_pct_median", "heirs_err_pct_min", "heirs_err_pct_max",
                "heirs_within_1pct", "heirs_rows_compared", "heirs_rule_sum", "heirs_owl_sum")}})
    S = pd.DataFrame(rows)
    save(S, "H_mean_path_summary")
    R = pd.DataFrame(m["rows"])
    ev = ("topup_any", "topup_pretax", "topup_roth", "topup_hsa", "roth_while_pretax_left", "topup_pretax_over_cap",
          "topup_pretax_in_room", "income_cap_binding", "cap_cut_then_topup_pretax", "topup_raised_income_over_cap")
    for e in ev:
        R[f"{e}_py"] = R.events.map(lambda x, e=e: x.get(e, {}).get("path_years", 0))
        R[f"{e}_usd"] = R.events.map(lambda x, e=e: x.get(e, {}).get("usd_real", 0.0))
    R = R.drop(columns=["events"])
    save(R, "H_mean_path_rows")
    E = R.groupby("variant").agg(rows=("case", "size"), **{f"{e}_rows": (f"{e}_py", lambda x: int((x > 0).sum()))
                                                          for e in ev},
                                 **{f"{e}_py": (f"{e}_py", "sum") for e in ev},
                                 **{f"{e}_usd": (f"{e}_usd", "sum") for e in ev}).reset_index()
    save(E, "H_mean_path_events")
    ch = []
    for v, lst in m["rows_changed_vs_v0"].items():
        for r in lst:
            ch.append({"variant": v, **r})
    C = pd.DataFrame(ch)
    C["heirs_minus_v0"] = C[[c for c in C.columns if c.startswith("heirs_V")]].bfill(axis=1).iloc[:, 0] - C.heirs_v0
    save(C, "H_mean_path_changed_rows")
    big = C.loc[C.groupby("variant").heirs_minus_v0.idxmin()]
    out = ["## H. On Owl's own mean path (52 cases x 2 plans). Source: topup/checks/out/meanpath_v0_v6_v7.json.", "",
           "Summary. Source: tables/H_mean_path_summary.csv.", "",
           md(S, floatfmt={"heirs_rule_sum": "{:,.0f}", "heirs_owl_sum": "{:,.0f}", "heirs_err_pct_median": "{:+.3f}",
                           "heirs_err_pct_min": "{:+.3f}", "heirs_err_pct_max": "{:+.3f}"}), "",
           "Top-up events on the mean path, summed over the 104 rows. Source: tables/H_mean_path_events.csv.", "",
           md(E.set_index("variant").T.reset_index().rename(columns={"index": "measure"}), default="{:,.2f}"), "",
           f"Rows whose heirs differ from V0's: V6 {len(m['rows_changed_vs_v0']['V6'])}, "
           f"V7 {len(m['rows_changed_vs_v0']['V7'])}. Largest drop per variant. "
           "Source: tables/H_mean_path_changed_rows.csv.", "", md(big, default="{:,.2f}"), "",
           f"V0's rows match rerun/meanpath_v0.json: {m['v0_matches_broad_run_file']}.", ""]
    print(write_md("H", "\n".join(out)))


if __name__ == "__main__":
    main()
