import sys, time, json
from cases import Setup, np
import rules
from cases import rule_params_for
case = sys.argv[1] if len(sys.argv) > 1 else "demo"
s = Setup(case)
print("xmax", rule_params_for(s, "optimized").xmax)
mean = s.mean_rates()
for which in ("optimized", "base"):
    R = rule_params_for(s, which)
    _, plan = s.plan(which)
    N = R.P.N
    for rule in rules.RULES:
        r = rules.replay(R, mean, rule, detail=True)
        x = r["x_n"][0]
        print(which, rule, "ok", bool(r["success"][0]), "heirs", round(float(r["bequest_real"][0])), "owl", round(float(plan.bequest)),
              "max|dx|", round(float(np.max(np.abs(x - plan.x_in[0, :N])))), "sum x", round(float(x.sum())), "owl", round(float(plan.x_in[0,:N].sum())), "evals", r.get("tax_evals"))
