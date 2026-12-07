"""(audit round 1, issue 11) How often VM4's IRMAA guard cuts a conversion and the premium two years later still
pays a tier above the plan's (irmaa_guard_missed), as evidence for the owner's choice of VM4's threshold.

VM4 decides at the start of year n with the threshold above the plan's tier for premium year n + 2, inflated
by the plan's expected inflation for n and n + 1 (rules.irmaa_guard_threshold: design option (b)); the premium
is set on the realised MAGI of n against the realised thresholds of n + 2. A miss is the guard's cut in n with
the tier in n + 2 still above the plan's. The replay itself is unchanged; this only reads the counters.

Cells: the 8 M1 records (IV-1 r0-r7) and the 52 single cases, base scenario, mc100 bank, optimized plan, VM4,
with V0 beside it (irmaa_tier_above_plan with no guard). No Owl solve: the cached setups (require_cache).
Output: checks/out/vm4_miss_rate.json
"""

import sys

import mcommon as mc
import numpy as np

import grid
import rules

CELLS_SCEN, CELLS_BANK, PLAN = "base", "mc100", "optimized"


def one(cid):
    import cases

    r = mc.rs(cid)
    rates, Rs, _ = cases.scenario_inputs(r, CELLS_SCEN, CELLS_BANK)
    R = Rs[PLAN]
    out = {"case": cid}
    for v in ("V0", "VM4"):
        V = rules.VARIANTS[v]
        C = rules.Counters(rates.shape[0], R.P.N)
        o = rules.replay_v(R, rates, V, rules.PRIMARY, C=C)
        ev = C.summary(V)["events"]
        out[v] = {k: {"path_years": ev[k]["path_years"], "usd_real": ev[k]["usd_real"]}
                  for k in ("irmaa_tier_above_plan", "irmaa_guard_cut", "irmaa_guard_short", "irmaa_guard_undone",
                            "irmaa_guard_missed") if k in ev and ev[k]["computed"]}
        out[v]["success_rate"] = float(np.mean(o["success"]))
        out[v]["heirs_real_median"] = float(np.median(o["bequest_real"]))
    c = out["VM4"]
    cut = c["irmaa_guard_cut"]["path_years"]
    out["miss_rate"] = (c["irmaa_guard_missed"]["path_years"] / cut) if cut else None
    return out


def main():
    ids = [f"IV-1_r{k}" for k in range(8)] + grid.single_ok_cases()
    rows = [one(c) for c in ids]

    def agg(sel):
        cut = sum(r["VM4"]["irmaa_guard_cut"]["path_years"] for r in sel)
        miss = sum(r["VM4"]["irmaa_guard_missed"]["path_years"] for r in sel)
        return {"cases": len(sel), "cases_with_a_cut": sum(r["VM4"]["irmaa_guard_cut"]["path_years"] > 0 for r in sel),
                "cut_path_years": cut, "missed_path_years": miss, "miss_rate": round(miss / cut, 4) if cut else None,
                "missed_usd_real": round(sum(r["VM4"]["irmaa_guard_missed"]["usd_real"] for r in sel), 2),
                "short_path_years": sum(r["VM4"]["irmaa_guard_short"]["path_years"] for r in sel),
                "undone_path_years": sum(r["VM4"]["irmaa_guard_undone"]["path_years"] for r in sel),
                "above_plan_path_years_V0": sum(r["V0"]["irmaa_tier_above_plan"]["path_years"] for r in sel),
                "above_plan_path_years_VM4": sum(r["VM4"]["irmaa_tier_above_plan"]["path_years"] for r in sel),
                "above_plan_usd_real_V0": round(sum(r["V0"]["irmaa_tier_above_plan"]["usd_real"] for r in sel), 2),
                "above_plan_usd_real_VM4": round(sum(r["VM4"]["irmaa_tier_above_plan"]["usd_real"] for r in sel), 2)}

    married = [r for r in rows if r["case"].startswith("IV-1_r")]
    single = [r for r in rows if not r["case"].startswith("IV-1_r")]
    out = {"check": "vm4_miss_rate", "date_pin": mc.DATE_PIN, "cells": f"{CELLS_SCEN} / {CELLS_BANK} / {PLAN}",
           "threshold": "rules.irmaa_guard_threshold: irmaaBrackets[1 + plan tier] x g_n (1 + i_n)(1 + i_n+1), "
                        "i the plan's expected inflation (design option (b)); the margin is IRMAA_MARGIN = $1",
           "married_m1": agg(married), "single_52": agg(single), "all": agg(rows), "rows": rows,
           "note": "evidence only: the threshold choice is the owner's (audit round 1, issue 11)"}
    print({k: out[k] for k in ("married_m1", "single_52")}, "->", mc.jdump(out, "vm4_miss_rate.json"))


if __name__ == "__main__":
    sys.exit(main())
