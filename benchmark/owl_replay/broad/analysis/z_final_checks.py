"""Z. Exact counts behind statements the report makes in words (2026-12-06 verification pass).

Reads analysis/data/, data/b_paths_v0.parquet (b_why.py) and the side checks in raw/checks/
(topup_order_paths.parquet, event_sizes_base.json, health_shares.json; scripts in rerun/). Writes
tables/Z_checks.csv (one row per check), tables/Z_xmax_vcases.csv, tables/Z_year0_events_base.csv,
tables/Z_topup_order.csv, tables/Z_topup_order_cells.csv, tables/Z_event_sizes_base.csv and Z.md.
"""

import json
import os

import numpy as np
import pandas as pd

from common import SCEN, load, md, save, write_md

BROAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    rows = []

    def add(check, value, source):
        rows.append({"check": check, "value": value, "source": source})

    c = load("cells")
    ok = c[(c.status == "ok") & (c.scenario.isin(SCEN))]
    v0 = ok[ok.variant == "V0"]
    # 1. RMD floor in the rule's cells, both banks
    for bank in ("mc100", "s1001x1000"):
        x = v0[v0.bank == bank]
        add(f"V0 RMD floor raised a withdrawal: path-years ({bank})", int(x.ev_rmd_floor_py.sum()), "cells")
        add(f"V0 RMD floor raised a withdrawal: dollars ({bank})", round(float(x.ev_rmd_floor_usd.sum()), 2), "cells")
        hit = x[x.ev_rmd_floor_py > 0]
        add(f"V0 RMD floor cells ({bank})", "; ".join(f"{r.case} {r.plan} {r.scenario}" for r in hit.itertuples()) or "none",
            "cells")
        add(f"V0 RMD left unmet: path-years ({bank})", int(x.ev_rmd_unmet_py.sum()), "cells")
    for var in ("V1", "V2", "V3", "V4", "V5"):
        x = ok[ok.variant == var]
        add(f"{var} RMD left unmet: path-years (both banks)", int(x.ev_rmd_unmet_py.sum()), "cells")
        add(f"{var} conversion cut for the RMD's room: path-years (both banks)",
            int(x.ev_rmd_room_conv_cut_py.sum()) if "ev_rmd_room_conv_cut_py" in x else "n/a", "cells")
    add("V0 conversion cut for the RMD's room: path-years (both banks)",
        int(v0.ev_rmd_room_conv_cut_py.sum()) if "ev_rmd_room_conv_cut_py" in v0 else "n/a", "cells")

    # 2. guardrails on failing paths, exact
    b = pd.read_parquet("data/b_paths_v0.parquet")
    b = b[b.scenario.isin(SCEN)]
    f = b[b.success == 0]
    add("mc100 V0 failing paths", len(f), "b_paths_v0")
    add("mc100 V0 failing paths where the HSA share clip fired", int((f.pp_hsa_cap_shares_years > 0).sum()), "b_paths_v0")
    p = load("paths_1000")
    p = p[(p.variant == "V0") & (p.scenario.isin(SCEN))]
    f1 = p[p.success == 0]
    add("1,000-path V0 failing paths", len(f1), "paths_1000")
    add("1,000-path V0 failing paths where the HSA share clip fired", int((f1.pp_hsa_cap_shares_years > 0).sum()),
        "paths_1000")
    add("1,000-path V0 failing paths with no pre-tax top-up", int((f1.pp_topup_pretax_years == 0).sum()), "paths_1000")
    add("1,000-path V0 failing paths with no Roth top-up", int((f1.pp_topup_roth_years == 0).sum()), "paths_1000")

    # 3. conversion cap: the cap per case, and where it binds for the vcases (optimized plan, mc100)
    xm = v0[(v0.bank == "mc100")].drop_duplicates("case")[["case", "group", "xmax"]]
    for val, g in xm.groupby("xmax"):
        add(f"cases with conversion cap ${val:,.0f}", f"{len(g)}: " + (", ".join(g.case) if len(g) < 5 else "the rest"),
            "cells.xmax")
    vc = v0[(v0.bank == "mc100") & (v0.plan == "optimized") & (v0.group == "vcases")]
    t = vc.pivot_table(index="case", columns="scenario", values="ev_xmax_py", aggfunc="sum", fill_value=0)
    t["all"] = t.sum(axis=1)
    t = t[t["all"] > 0]
    save(t, "Z_xmax_vcases", index=True)
    add("vcases: conversion-cap path-years, optimized plan, mc100, base scenario",
        int(vc[vc.scenario == "base"].ev_xmax_py.sum()), "cells")
    add("vcases: conversion-cap path-years, optimized plan, mc100, 10 scenarios", int(vc.ev_xmax_py.sum()), "cells")
    add("vcases: conversion-cap path-years, optimized plan, mc100, resampled history",
        int(vc[vc.scenario == "resampled_history"].ev_xmax_py.sum()), "cells")

    # 4. year-0 events in the base scenario (the cap is a start-of-year decision: on every path year 0 starts
    # from the same balances and price level as the plan)
    y0 = []
    base = v0[(v0.bank == "mc100") & (v0.scenario == "base")]
    for ev in ("income_cap_binding", "income_cap_conv_cut", "rmd_over_cap", "topup_any", "deposit"):
        for plan in ("optimized", "base"):
            x = base[base.plan == plan]
            yr0 = int(sum(json.loads(v)[0] for v in x[f"ev_{ev}_by_year"]))
            y0.append({"event": ev, "plan": plan, "year0_path_years": yr0, "path_years_in_year0": int(x.paths_total.sum())})
    y0 = pd.DataFrame(y0)
    save(y0, "Z_year0_events_base")

    # 5. lifetime shortfall of a rule failure against its extra tax
    hz = load("cells", columns=["case", "horizon"]).dropna().drop_duplicates("case")
    R = b[(b.cls == "rule")].merge(hz, on="case")
    R["short_years"] = R.rule_margin * R.horizon
    add("rule failures: median horizon (years)", float(R.horizon.median()), "b_paths_v0 + cells")
    add("rule failures: median lifetime shortfall, years of the need (shortfall x horizon)",
        round(float(R.short_years.median()), 3), "b_paths_v0 + cells")
    for lab, m in (("V5 funds them", R.V5_success == 1), ("V5 also fails", R.V5_success == 0)):
        add(f"rule failures, {lab}: median lifetime shortfall, years of the need",
            round(float(R[m].short_years.median()), 3), "b_paths_v0 + cells")

    # 6. the reverse: rule funds, Owl fails by more than 0.1%
    rv = b[b.rev == "rev"]
    add("paths the rule funds and Owl fails by more than 0.1%", len(rv), "b_paths_v0")
    add("  Owl's largest miss on them (% of the need)", round(float(-100 * rv.owl_margin.min()), 3) if len(rv) else 0,
        "b_paths_v0")
    add("paths the rule funds and Owl fails within 0.1%", int((b.rev == "rev_tie").sum()), "b_paths_v0")

    # 7. side check: pre-tax last in the top-up (raw/checks/topup_order_paths.parquet, rerun/topup_order_check.py)
    to = pd.read_parquet(os.path.join(BROAD, "raw", "checks", "topup_order_paths.parquet"))
    j = b[["case", "plan", "scenario", "path", "success", "cls", "group"]].merge(
        to, on=["case", "plan", "scenario", "path"], how="inner", validate="1:1")
    add("top-up order side check: paths", len(j), "topup_order_paths")
    add("top-up order side check: V0 success in the side run equals the grid's on every path",
        bool((j.v0_success == j.success).all()), "topup_order_paths + b_paths_v0")
    tt = []
    for cls in ("rule", "tie", "market"):
        x = j[j.cls == cls]
        tt.append({"set": f"{cls} failures", "paths": len(x), "pretax_last_funds": int((x.v6_success == 1).sum()),
                   "pct": 100 * (x.v6_success == 1).mean() if len(x) else np.nan,
                   "tax_V0_minus_V6_years_median": float(((x.v0_lifetime_tax - x.v6_lifetime_tax) / x.target).median())})
    x = j[j.success == 1]
    tt.append({"set": "paths V0 funds", "paths": len(x), "pretax_last_funds": int((x.v6_success == 1).sum()),
               "pct": 100 * (x.v6_success == 1).mean(),
               "tax_V0_minus_V6_years_median": float(((x.v0_lifetime_tax - x.v6_lifetime_tax) / x.target)[
                   x.v6_success == 1].median())})
    for gr, x in j[j.cls == "rule"].groupby("group"):
        tt.append({"set": f"rule failures, {gr}", "paths": len(x), "pretax_last_funds": int((x.v6_success == 1).sum()),
                   "pct": 100 * (x.v6_success == 1).mean(),
                   "tax_V0_minus_V6_years_median": float(((x.v0_lifetime_tax - x.v6_lifetime_tax) / x.target).median())})
    tt = pd.DataFrame(tt)
    save(tt, "Z_topup_order")
    j2 = j.merge(b[["case", "plan", "scenario", "path", "owl_margin"]], on=["case", "plan", "scenario", "path"])
    mk = j2[(j2.cls == "market") & (j2.v6_success == 1)]
    add("top-up order side check: market failures V6 funds, by group",
        "; ".join(f"{k} {v}" for k, v in mk.groupby("group").size().items()) or "none", "topup_order_paths + b_paths_v0")
    if len(mk):
        add("  Owl's miss on them, % of the need (min / median / max)",
            f"{-100 * mk.owl_margin.max():.2f} / {-100 * mk.owl_margin.median():.2f} / {-100 * mk.owl_margin.min():.2f}",
            "topup_order_paths + b_paths_v0")
    lost = j2[(j2.success == 1) & (j2.v6_success == 0)]
    add("top-up order side check: paths V0 funds and V6 fails, by group",
        "; ".join(f"{k} {v}" for k, v in lost.groupby("group").size().items()) or "none", "topup_order_paths + b_paths_v0")

    # 7b. what the health scenarios shock (raw/checks/health_shares.json, rerun/health_shares.py)
    with open(os.path.join(BROAD, "raw", "checks", "health_shares.json")) as fh:
        hs = json.load(fh)
    add("persona records: base Medicare premium as % of the record's health bill (min / max)",
        f"{hs['medicare_share_of_health_pct_min']:.1f} / {hs['medicare_share_of_health_pct_max']:.1f}", "health_shares")
    add("persona records: other medical spending (health bill - Medicare) as % of the need (min / max)",
        f"{hs['other_medical_share_of_need_pct_min']:.1f} / {hs['other_medical_share_of_need_pct_max']:.1f}",
        "health_shares")
    # per cell: success and median heirs (heirs 0 on a failing path, as the figures count them), V6 minus V0
    to["h0"] = np.where(to.v0_success == 1, to.v0_bequest_real, 0.0)
    to["h6"] = np.where(to.v6_success == 1, to.v6_bequest_real, 0.0)
    to["group"] = to.case.map(b.drop_duplicates("case").set_index("case").group)
    pc = to.groupby(["group", "case", "plan", "scenario"]).agg(
        s0=("v0_success", "mean"), s6=("v6_success", "mean"), h0=("h0", "median"), h6=("h6", "median")).reset_index()
    pc["success_pp"] = 100 * (pc.s6 - pc.s0)
    okh = (pc.s0 >= 0.55) & (pc.s6 >= 0.55) & (pc.h0 > 0)
    pc["heirs_pct"] = np.where(okh, 100 * (pc.h6 / pc.h0.where(pc.h0 > 0, 1) - 1), np.nan)
    tc = [{"set": "all cells", "cells": len(pc), "success_pp_mean": pc.success_pp.mean(),
           "success_pp_max": pc.success_pp.max(), "success_pp_min": pc.success_pp.min(),
           "heirs_pct_mean": pc.heirs_pct.mean(), "heirs_pct_min": pc.heirs_pct.min(),
           "heirs_pct_max": pc.heirs_pct.max(), "heirs_cells": int(pc.heirs_pct.notna().sum())}]
    for key, x in list(pc.groupby("group")) + list(pc.groupby("plan")):
        tc.append({"set": key, "cells": len(x), "success_pp_mean": x.success_pp.mean(),
                   "success_pp_max": x.success_pp.max(), "success_pp_min": x.success_pp.min(),
                   "heirs_pct_mean": x.heirs_pct.mean(), "heirs_pct_min": x.heirs_pct.min(),
                   "heirs_pct_max": x.heirs_pct.max(), "heirs_cells": int(x.heirs_pct.notna().sum())})
    tc = pd.DataFrame(tc)
    save(tc, "Z_topup_order_cells")

    # 8. event sizes, base scenario: year 0 against later years (raw/checks/event_sizes_base.json, rerun/event_sizes.py)
    with open(os.path.join(BROAD, "raw", "checks", "event_sizes_base.json")) as fh:
        es = pd.DataFrame(json.load(fh)["rows"])
    save(es, "Z_event_sizes_base")

    Z = pd.DataFrame(rows)
    save(Z, "Z_checks")
    out = ["## Z. Exact counts behind statements in words", "", "Source: tables/Z_checks.csv.", "", md(Z), "",
           "Conversion-cap path-years for the vcases, optimized plan, 100 paths. Source: tables/Z_xmax_vcases.csv.", "",
           md(t, index=True), "",
           "Side check, pre-tax last in the top-up (V6: taxable, HSA, Roth, pre-tax), 100 paths, 10 scenarios: "
           "the share of each set V6 funds, and the lifetime tax V0 pays minus V6's (years of the need). "
           "Source: tables/Z_topup_order.csv.", "", md(tt), "",
           "Per cell, V6 minus V0: success (points) and median heirs (%, cells where both fund at least 55% of "
           "paths). Source: tables/Z_topup_order_cells.csv.", "", md(tc), "",
           "Year-0 events, base scenario, 100 paths, all 52 cases. Source: tables/Z_year0_events_base.csv.", "", md(y0), "",
           "Event sizes (real dollars per path-year), base scenario, 100 paths, V0: year 0 against later years. "
           "Source: tables/Z_event_sizes_base.csv.", "", md(es), ""]
    print(write_md("Z", "\n".join(out)))


if __name__ == "__main__":
    main()
