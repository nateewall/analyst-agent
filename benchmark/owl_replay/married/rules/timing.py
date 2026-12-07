"""Wall time per plan for all seven figures (cheap bisection), per rule, at 100 and 1,000 paths.

usage: timing.py <case> [reps]     Run under flock. Paths prebuilt (not timed); imports and the
Owl solves that produce the plan are not timed. Single process, single thread of numpy work.
Output: out/timing_<case>.json
"""

import json
import statistics
import sys
import time

from cases import OUT, Setup, rule_params_for
from analyst_agent.engines.owl import market
from analyst_agent.placeholders import MARKET_SETS, MarketSet
import rules

case = sys.argv[1] if len(sys.argv) > 1 else "demo"
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
s = Setup(case)
H = s.core.horizon()
banks = {
    100: market.paths(s.scenario, market.bank_for(MARKET_SETS["owl-mc-v0"], H), H),
    1000: market.paths(s.scenario, market.bank_for(MarketSet("owl-mc-1000", 1000, 1001, "run"), H), H),
}
res = {"case": case, "reps": reps}
t = time.perf_counter()
Rs = {w: rule_params_for(s, w) for w in ("optimized", "base")}
res["rule_params_s"] = round((time.perf_counter() - t) / 2, 5)
only = sys.argv[3].split(",") if len(sys.argv) > 3 else list(rules.RULES)
import os
path = f"{OUT}/timing_{case}.json"
if len(sys.argv) > 3 and os.path.exists(path):
    res = {**json.load(open(path)), **{k: v for k, v in res.items() if k in ("case", "reps", "rule_params_s")}}
for rule in only:
    res[rule] = {}
    for which in ("optimized", "base"):
        for n, rates in banks.items():
            ts, fig = [], None
            for _ in range(reps):
                t = time.perf_counter()
                fig = rules.figures(Rs[which], rates, rule)
                ts.append(time.perf_counter() - t)
            t = time.perf_counter()
            main = rules.replay(Rs[which], rates, rule)
            t_main = time.perf_counter() - t
            res[rule][f"{which}_{n}"] = {"all7_median_s": round(statistics.median(ts), 3),
                                         "all7_min_s": round(min(ts), 3), "all7_max_s": round(max(ts), 3),
                                         "success_only_s": round(t_main, 3),
                                         "tax_evals_per_year_main": round(main.get("tax_evals", 0) / H, 1),
                                         "figures": fig}
            print(case, rule, which, n, res[rule][f"{which}_{n}"]["all7_median_s"], round(t_main, 3), flush=True)
with open(f"{OUT}/timing_{case}.json", "w") as f:
    json.dump(res, f, indent=1)
