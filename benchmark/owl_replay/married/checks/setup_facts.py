"""(audit round 1, issue 9) Facts of the married setups, read from the cached plans, to replace the step-1 notes
where they were wrong: Owl's convergence and gap of every plan, the first-year and total conversions, the years
at the conversion cap, the survivor years, and the xmax167 extra start (the M1 schedule, audit round 1).

Cells: every ok case of the married manifest (48) and the ok probe cases, both plans. No Owl solve.
Output: checks/out/setup_facts.json
"""

import sys

import mcommon as mc
import numpy as np


def plan_row(cid, e, w):
    r = mc.rs(cid)
    a = r.plan_arrays[w]
    N = int(a["N_n"])
    x = a["x_in"][:, :N].sum(0)
    xmax = None if not np.isfinite(r.xmax) else float(r.xmax)
    cap = int(np.sum(x >= _cap_nominal(a) - 1.0)) if xmax is not None and w == "optimized" else None
    row = {"case": cid, "arm": e["arm"], "plan": w, "convergence": str(a["convergence"]),
           "gap_pct": mc.r2(100 * float(a["gap"]), 4), "objective": mc.r2(a["objective_value"]),
           "conversion_year0": mc.r2(x[0]), "conversion_total_nominal": mc.r2(x.sum()),
           "conversion_years": int(np.sum(x > 1.0)), "years_at_cap": cap,
           "survivor_years": N - int(a["n_d"]) if int(a["n_d"]) < N else 0, "N": N}
    if w == "optimized" and "settle" in r.plan_info["optimized"]:
        s = r.plan_info["optimized"]["settle"]
        row["xmax167_extra_start"] = {k: (mc.r2(v, 6) if isinstance(v, float) else v) for k, v in s.items()}
    return row


def _cap_nominal(a):
    """The conversion cap per year: Owl's maxRothConversion ($k in the document), the same nominal amount every
    year (IV-1_r3's optimized plan converts exactly $100,000 in each of its first 21 years)."""
    return float(a["maxRothConversion"]) * 1000.0


def main():
    es = mc.entries()
    ids = mc.ok_ids() + mc.probe_ok_ids()
    rows = [plan_row(c, es[c], w) for c in ids for w in ("optimized", "base")]
    married = [r for r in rows if not es[r["case"]].get("probe")]
    by_arm = {}
    for r in married:
        b = by_arm.setdefault(r["arm"], {"optimized": {}, "base": {}})[r["plan"]]
        b.setdefault("convergence", {})
        b["convergence"][r["convergence"]] = b["convergence"].get(r["convergence"], 0) + 1
        b.setdefault("conversion_year0", []).append(r["conversion_year0"])
        b.setdefault("survivor_years", []).append(r["survivor_years"])
    for arm in by_arm.values():
        for b in arm.values():
            b["conversion_year0_range"] = [min(b["conversion_year0"]), max(b["conversion_year0"])]
            b["survivor_years_range"] = [min(b["survivor_years"]), max(b["survivor_years"])]
            del b["conversion_year0"], b["survivor_years"]
    maxit = [{"case": r["case"], "plan": r["plan"], "gap_pct": r["gap_pct"]} for r in rows
             if "max" in r["convergence"]]
    mono = [{"case": r["case"], "plan": r["plan"]} for r in rows if r["convergence"] == "monotonic"]
    xs = [r for r in married if r["arm"] == "xmax167" and r["plan"] == "optimized"]
    out = {"check": "setup_facts", "date_pin": mc.DATE_PIN,
           "by_arm": by_arm,
           "max_iteration_plans": maxit,
           "monotonic_plans": mono,
           "xmax167_extra_start": {r["case"]: r.get("xmax167_extra_start") for r in xs},
           "corrections_to_step1_notes": [
               "Not every case converts $100k in year 1: S2 and S2-60 optimized plans convert $100,001 in year 0 "
               "(the household cap plus p2's $1 pre-tax token); xmax167 converts $100,000-$167,000 in year 0 "
               "(by_arm.xmax167.optimized.conversion_year0_range); the base plans convert nothing.",
               "Optimized convergence is not 'oscillatory' everywhere: see by_arm[*].optimized.convergence; the "
               "plans that ended at Owl's iteration limit ('max iteration') are listed with their gaps in "
               "max_iteration_plans (the single run also had such cases, gaps up to 0.29%).",
               "S1's survivor phase is 6-10 years (the deceased p2's horizon sets n_d); only S2 and S2-60 have "
               "exactly 10 survivor years (p1 dies at 85).",
               "xmax167 (audit round 1): settled with M1's conversion schedule as an extra start, keeping the "
               "better objective; r0 and r2 now take the M1 schedule start (they were plan-selection effects, not "
               "a cap effect); the gap recorded for an xmax167 plan is max(Owl's gap, the spread between the two "
               "starts)."],
           "rows": rows}
    print({k: out[k] for k in ("max_iteration_plans", "monotonic_plans")}, "->", mc.jdump(out, "setup_facts.json"))
    for arm, v in by_arm.items():
        print(arm, v)


if __name__ == "__main__":
    sys.exit(main())
