import sys, time, json
from cases import Setup, np, rule_params_for
import rules
case = sys.argv[1] if len(sys.argv) > 1 else "demo"
s = Setup(case)
rates = s.rates("mc100")
for which in ("optimized", "base"):
    R = rule_params_for(s, which)
    for rule in rules.RULES:
        t = time.perf_counter()
        f = rules.figures(R, rates, rule)
        dt = time.perf_counter() - t
        print(which, rule, f"{dt:.2f}s", {k: round(v, 4) for k, v in f.items()}, flush=True)
