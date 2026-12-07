"""The rule under test (V0, PRIMARY settings, rules_rev 2026-12-06b) on Owl's own mean-rate path, every ok
case, both plans, from the setup cache (no Owl solve). Writes rerun/meanpath_v0.json: whether it funds the
need, heirs against Owl's plan, total conversions against Owl's, and which guardrails fire on that path.
Date pinned to 2026-12-06 (the setup cache key). Run under the CPU lock."""
import datetime
import json
import os
import sys

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
sys.path.insert(0, f"{B}/rules")
import numpy as np  # noqa: E402

import cases  # noqa: E402
import rules  # noqa: E402


class FixedDate(datetime.date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 6)


cases.date = FixedDate
V0 = rules.VARIANTS["V0"]
m = json.load(open(f"{B}/cases/manifest.json"))
ids = [e["id"] for e in m["cases"] if e["status"] == "ok"]
rows = []
for cid in ids:
    rs = cases.load_run_setup(cid)
    assert rs.from_cache
    _, R, _ = cases.scenario_inputs(rs, "base", "mc100")
    for plan in ("optimized", "base"):
        Rp = R[plan]
        N = Rp.P.N
        mean = Rp.tau_exp[None, :, :].copy()  # the plan's own rates (constant BASE means)
        C = rules.Counters(1, N)
        r = rules.replay_v(Rp, mean, V0, rules.PRIMARY, C=C, detail=True)
        ev = {k: {"path_years": v["path_years"], "usd_real": v["usd_real"]}
              for k, v in C.summary(V0)["events"].items() if v["path_years"]}
        owl_beq = rs.plan_info[plan]["bequest_real"]
        beq = float(r["bequest_real"][0])
        conv_rule = float(r["x_n"][0].sum())
        conv_owl = rs.plan_info[plan]["conversions_total_nominal"]
        rows.append({"case": cid, "plan": plan, "funds_need": bool(r["success"][0]),
                     "min_spend_ratio": float(r["min_ratio"][0]), "heirs_rule": beq, "heirs_owl": owl_beq,
                     "bequest_err_pct": 100 * (beq / owl_beq - 1) if abs(owl_beq) > 1000 else None,
                     "conv_rule_nominal": conv_rule, "conv_owl_nominal": conv_owl, "events": ev})
    print(cid, [(x["plan"], x["funds_need"], round(x["min_spend_ratio"], 7)) for x in rows[-2:]], flush=True)
with open(f"{B}/rerun/meanpath_v0.json", "w") as f:
    json.dump({"rules_rev": "2026-12-06b", "settings": rules.PRIMARY.describe(), "rows": rows}, f, indent=0)
print("funds", sum(x["funds_need"] for x in rows), "of", len(rows))
