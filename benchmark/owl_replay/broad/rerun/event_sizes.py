"""Size of each guardrail event (real dollars per path-year), base scenario, mc100, V0, both plans, every ok
case: year 0 (every path starts from the plan's own balances and price level, so an event there is the
year's market noise, not the shares drifting) against later years. No Owl solve.
Writes raw/checks/event_sizes_base.json. Date pinned to 2026-12-06 (the setup cache key). Run under the CPU lock.
"""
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
EVENTS = ("income_cap_binding", "income_cap_conv_cut", "rmd_over_cap", "topup_any", "topup_pretax", "topup_roth",
          "cap_cut_then_topup_pretax", "deposit", "hsa_cap_shares", "hsa_cap_topup")


class RecC(rules.Counters):
    def __init__(self, Pn, N):
        super().__init__(Pn, N)
        self.vals = {}

    def add(self, name, n, mask, usd_real=None):
        m = np.asarray(mask, bool)
        if name in EVENTS and usd_real is not None and m.any():
            v = np.asarray(np.broadcast_to(usd_real, m.shape))[m]
            self.vals.setdefault((name, "year0" if n == 0 else "later"), []).extend(v.tolist())
        super().add(name, n, mask, usd_real)


V0 = rules.VARIANTS["V0"]
m = json.load(open(f"{B}/cases/manifest.json"))
ids = [e["id"] for e in m["cases"] if e["status"] == "ok"]
agg = {}
for cid in ids:
    rs = cases.load_run_setup(cid)
    assert rs.from_cache
    rates, R, _ = cases.scenario_inputs(rs, "base", "mc100")
    for plan in ("optimized", "base"):
        C = RecC(len(rates), R[plan].P.N)
        rules.replay_v(R[plan], rates, V0, rules.PRIMARY, C=C)
        for k, v in C.vals.items():
            agg.setdefault((plan,) + k, []).extend(v)
out = []
for (plan, ev, when), v in sorted(agg.items()):
    v = np.array(v)
    out.append({"plan": plan, "event": ev, "years": when, "path_years": int(len(v)),
                "under_100_pct": round(100 * float(np.mean(v < 100)), 2),
                "under_1000_pct": round(100 * float(np.mean(v < 1000)), 2),
                "median_usd": round(float(np.median(v)), 2), "p90_usd": round(float(np.quantile(v, 0.9)), 2)})
with open(f"{B}/raw/checks/event_sizes_base.json", "w") as f:
    json.dump({"rules_rev": "2026-12-06b", "scenario": "base", "bank": "mc100", "variant": "V0", "rows": out}, f,
              indent=0)
for r in out:
    print(r)
