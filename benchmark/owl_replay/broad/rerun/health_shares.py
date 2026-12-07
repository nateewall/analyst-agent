"""What the health scenarios shock: Owl's medical factor applies to Medicare premiums (and the HSA cap's
other_medical_expenses), not to the rest of the record's health bill, which sits in netSpending and grows
with general inflation. Per persona record (status ok): the base Medicare premium B0 as a share of the
record's health bill, and other_medical_expenses (health bill - B0) as a share of the need (netSpending).
Reads cases/manifest.json only. Writes raw/checks/health_shares.json.
"""
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
m = json.load(open(f"{B}/cases/manifest.json"))
rows = []
for e in m["cases"]:
    if e["status"] != "ok" or e.get("source_kind") != "record":
        continue
    health = e["record"]["health_expenses"]
    b0 = e["mapping"]["medicare_base_annual"]
    opt = e["build"]["document_body"]["case"]
    need_k = opt["solver_options"]["netSpending"]
    other_k = opt["optimization_parameters"]["other_medical_expenses"]
    rows.append({"case": e["id"], "health_bill": round(health, 2), "medicare_base": b0,
                 "medicare_share_of_health_pct": round(100 * b0 / health, 2),
                 "other_medical_share_of_need_pct": round(100 * other_k / need_k, 2)})
out = {"records": len(rows),
       "medicare_share_of_health_pct_min": min(r["medicare_share_of_health_pct"] for r in rows),
       "medicare_share_of_health_pct_max": max(r["medicare_share_of_health_pct"] for r in rows),
       "other_medical_share_of_need_pct_min": min(r["other_medical_share_of_need_pct"] for r in rows),
       "other_medical_share_of_need_pct_max": max(r["other_medical_share_of_need_pct"] for r in rows),
       "rows": rows}
with open(f"{B}/raw/checks/health_shares.json", "w") as f:
    json.dump(out, f, indent=1)
print({k: v for k, v in out.items() if k != "rows"})
