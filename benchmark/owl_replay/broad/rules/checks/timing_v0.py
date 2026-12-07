"""Check (d): wall time of V0 (all seven figures, primary settings) for one plan on demo, at 100 and
1,000 paths, counters on and off; and the same under the legacy settings for reference. Median of
3 runs (the Owl solves that produce the plan, path generation and imports are not timed).
Single process. Run under the CPU lock.      Output: checks/out/timing_v0.json
"""
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from cases import Setup, rule_params_for  # noqa: E402
import rules  # noqa: E402

case = sys.argv[1] if len(sys.argv) > 1 else "demo"
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
s = Setup(case)
banks = {100: s.rates("mc100"), 1000: s.rates("s1001x1000")}
V0 = rules.VARIANTS["V0"]
res = {"case": case, "reps": reps}
for w in ("optimized", "base"):
    R = rule_params_for(s, w)
    for n, rates in banks.items():
        for tag, S, cnt in (("primary_counters", rules.PRIMARY, True), ("primary_no_counters", rules.PRIMARY, False),
                            ("legacy_no_counters", rules.LEGACY, False)):
            ts = []
            for _ in range(reps):
                t = time.perf_counter()
                out = rules.figures_v(R, rates, V0, S, per_path=True, counters=cnt)
                ts.append(time.perf_counter() - t)
            res[f"{w}_{n}_{tag}"] = {"median_s": round(statistics.median(ts), 3), "min_s": round(min(ts), 3),
                                     "max_s": round(max(ts), 3), "success": out[0]["probability_of_success"]}
            print(w, n, tag, res[f"{w}_{n}_{tag}"], flush=True)
json.dump(res, open(f"{HERE}/out/timing_v0_{case}.json", "w"), indent=1)
