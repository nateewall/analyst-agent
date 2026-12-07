"""(full grid) Feasibility of the full married grid's setups, per spec and arm: checks/out/full_feasibility.json.

Reads the married manifest (entries with grid_step "full", assembled by cases/run_married.py from cases/out/) and
map/married_draws.json (the funded ratio of each record). No solve.

Per case: status (ok / owl_failed / refused / unsupported / crashed), the reason, the maxSpending probe as a share
of the need (owl_failed), and for ok cases each plan's convergence, gap, conversions and whether the optimized plan
equals the base plan. Per spec and arm: counts by status, the probe shares of the owl_failed records. Also listed:
plans that stopped at Owl's iteration limit (carry-over note 5: the survivor edge events are to be checked against
them), records whose survivor arms were not built because M1 is not ok, and the setup code revision of every ok
case's cache blob against the current one (the stamp).

usage: full_feasibility.py
"""

import json
import os
import pickle
import sys

import mcommon as mc

import catalog_married as cm


def funded_ratios():
    with open(os.path.join(mc.MAP, "married_draws.json")) as f:
        d = json.load(f)
    return {r["id"]: r["derived"].get("funded_ratio") for r in d["records"]}


def main(argv):
    fr = funded_ratios()
    es = mc.full_entries_list()
    rev = mc.cases.setup_code_rev()["rev"]
    rows, stamp_bad = [], []
    for e in es:
        cid = e["id"]
        row = {"id": cid, "spec": e["source"], "record": e["record_id"], "arm": e["arm"], "status": e["status"],
               "funded_ratio": None if fr.get(e["record_id"]) is None else round(fr[e["record_id"]], 4),
               "state": e["record"].get("state")}
        if e["status"] != "ok":
            row["error"] = (e.get("error") or "")[:400]
            if "max_spending_probe" in e:
                row["max_spending_probe"] = e["max_spending_probe"]
                row["probe_share_of_need"] = e["max_spending_probe"].get("share_of_need")
        else:
            o = e["owl"]
            row["plans"] = {w: {"convergence": o[w]["convergence"], "gap": o[w]["gap"],
                                "objective_value": o[w]["objective_value"], "converts": o[w]["converts"],
                                "n_conversion_years": o[w]["n_conversion_years"],
                                "conversion_cap_years": o[w]["conversion_cap_years"]} for w in ("optimized", "base")}
            row["optimized_minus_base_pct"] = o.get("optimized_minus_base_pct")
            row["optimized_below_base_beyond_gap"] = o.get("optimized_below_base_beyond_gap")
            row["setup_built_now"] = e["setup"]["built"]
            row["n_d"], row["horizon"] = e["facts"]["n_d"], e["facts"]["horizon_years"]
            row["ages_first_year"] = e["facts"]["ages_first_year"]
            with open(os.path.join(mc.MARRIED, e["setup"]["cache_file"]), "rb") as f:
                blob = pickle.load(f)
            row["cache_key_ok"] = blob.get("key") == e["setup"]["key"]
            row["code_rev_current"] = (blob.get("code_rev") or {}).get("rev") == rev
            if not (row["cache_key_ok"] and row["code_rev_current"]):
                stamp_bad.append(cid)
        rows.append(row)
    by_spec_arm = {}
    for r in rows:
        k = (r["spec"], r["arm"])
        b = by_spec_arm.setdefault(k, {"cases": 0})
        b["cases"] += 1
        b[r["status"]] = b.get(r["status"], 0) + 1
        if r["status"] == "owl_failed":
            b.setdefault("owl_failed_probe_share_of_need", {})[r["record"]] = r.get("probe_share_of_need")
            b.setdefault("owl_failed_reasons", {})
            why = "infeasible" if "infeasible" in r["error"] else ("loop did not settle" if "did not settle" in
                                                                     r["error"] else r["error"][:80])
            b["owl_failed_reasons"][why] = b["owl_failed_reasons"].get(why, 0) + 1
    m1_ok = {r["record"] for r in rows if r["arm"] == "M1" and r["status"] == "ok"}
    arms_not_built = sorted(r["record"] for r in rows if r["arm"] == "M1" and r["status"] != "ok")
    iter_limit = [f"{r['id']} {w}" for r in rows if r["status"] == "ok" for w in ("optimized", "base")
                  if "iteration" in str(r["plans"][w]["convergence"])]
    not_clean = [f"{r['id']} {w} ({r['plans'][w]['convergence']})" for r in rows if r["status"] == "ok"
                 for w in ("optimized", "base") if not str(r["plans"][w]["convergence"]).startswith("oscillatory")
                 and r["plans"][w]["convergence"] != "monotonic"]
    gaps = [r["plans"][w]["gap"] for r in rows if r["status"] == "ok" for w in ("optimized", "base")]
    per_spec = {}
    for spec in cm.FULL_SPECS:
        sr = [r for r in rows if r["spec"] == spec]
        per_spec[spec] = {
            arm: {k: v for k, v in by_spec_arm[(spec, arm)].items()} for arm in ("M1", "single", "S2", "S2-60", "S1")
            if (spec, arm) in by_spec_arm}
        per_spec[spec]["m1_ok_records"] = sorted(r["record"] for r in sr if r["arm"] == "M1" and r["status"] == "ok")
    totals = {}
    for r in rows:
        totals.setdefault(r["arm"], {}).setdefault(r["status"], 0)
        totals[r["arm"]][r["status"]] += 1
    out = {
        "check": "full grid: setups (feasibility) per spec and arm", "date_pin": mc.DATE_PIN,
        "scope": {"specs": list(cm.FULL_SPECS), "m1_draws": list(cm.FULL_DRAWS),
                  "single_version_draws": list(cm.FULL_SINGLE_DRAWS), "survivor_arms": list(cm.FULL_SURVIVOR_ARMS),
                  "s2_in_full": cm.FULL_S2_SPEC,
                  "note": "survivor arms are built only for records whose M1 setup is ok"},
        "totals_by_arm": totals, "m1_ok_records": len(m1_ok), "per_spec": per_spec,
        "survivor_arms_not_built_m1_not_ok": arms_not_built,
        "iteration_limit_plans": iter_limit, "plans_not_oscillatory_or_monotonic": not_clean,
        "gap_max_ok_plans": max(gaps) if gaps else None,
        "stamp": {"current_setup_code_rev": rev, "ok_cases": sum(r["status"] == "ok" for r in rows),
                  "cache_key_or_code_rev_not_current": stamp_bad},
        "crashed": [r["id"] for r in rows if r["status"] == "crashed"],
        "ok": not stamp_bad and not any(r["status"] == "crashed" for r in rows)
        and not any(r["status"] == "pending" for r in rows),
        "rows": rows,
    }
    print(json.dumps(totals), "M1 ok records:", len(m1_ok), "iteration-limit plans:", len(iter_limit),
          "stamp bad:", stamp_bad, "ok:", out["ok"], "->", mc.jdump(out, "full_feasibility.json"))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
