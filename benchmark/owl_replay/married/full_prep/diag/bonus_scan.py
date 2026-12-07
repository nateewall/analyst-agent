"""Senior-bonus loop residual across the full grid's ok plans: the deduction Owl's LP used (e_n) against the exact
deduction at Owl's own accepted MAGI (sigma_unit x gamma + the senior bonus phased out at that MAGI). No solve."""
import json
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc
from owlplanner import tax_federal as tx

rows = []
for cid in mc.full_ok_ids():
    r = mc.rs(cid)
    for w in ("optimized", "base"):
        a = r.plan_arrays[w]
        P = r.R[w].P
        yrs = {}
        for n in range(P.N):
            magi = a["MAGI_n"][n]
            bonus = P.bonus_count[n] * max(0.0, tx.SENIOR_BONUS - tx.SENIOR_BONUS_PHASEOUT_RATE * max(0.0, magi - P.bonus_thr[n]))
            sig = P.sigma_unit[n] * P.gamma_plan[n] + bonus
            d = float(a["e_n"][n] - sig)
            if abs(d) > 1.0 and a["e_n"][n] > 0:
                yrs[n] = round(d, 2)
        rows.append({"case": cid, "plan": w, "convergence": a["convergence"], "years": yrs,
                     "max_abs": max((abs(v) for v in yrs.values()), default=0.0)})
e3 = json.load(open(f"{mc.OUT}/full_e3_meanpath.json"))
print(sum(bool(x["years"]) for x in rows), "of", len(rows), "plans with an e_n residual > $1")
print("max", max(x["max_abs"] for x in rows))
for x in sorted(rows, key=lambda x: -x["max_abs"])[:12]:
    print(" ", x["case"], x["plan"], x["convergence"], x["years"])
json.dump({"plans": len(rows), "with_residual": sum(bool(x["years"]) for x in rows), "rows": rows},
          open(f"{mc.MARRIED}/full_prep/diag/bonus_scan.json", "w"), indent=1)
