"""Dev: where Owl's stored w differs from the E7 Tier 2 pins (tests_couple base)."""
import sys, time
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc
import numpy as np
import grid, cases, cases2, rules2
import e7_owl_pinned as e7
from analyst_agent.counterfactual import BASE
from analyst_agent.engines.owl import market
from owlplanner import rates as owl_rates
np.seterr(all="ignore")
e7._patch_owl()
cid, w = sys.argv[1], sys.argv[2]
rs = cases2.load_run_setup2(cid)
a = rs.plan_arrays[w]; R = rs.R[w]; N = R.P.N
mean = a["tau_kn"][:, :N].T[None].copy()
o = rules2.replay_v2(R, mean, rules2.VARIANTS2["V0"], detail=True)
X = np.array(o["x_in_n"][0]); W = {(i, j, n): float(o["w_in_n"][0, i, j, n]) for i in range(2) for j in range(4) for n in range(N)}
with grid.cpu_lock("dev e7 diag4"):
    core = rs.core
    plan = core.build(market.owl_library().resolve(BASE))
    tau = np.ascontiguousarray(a["tau_kn"][:, :N]); plan.tau_kn = tau; plan.gamma_n = owl_rates.gen_gamma_n(tau)
    plan._adjustedParameters = False; plan.caseStatus = "modified"; plan.objective = "maxSpending"
    for i in range(2):
        plan.myRothX_in[i, :N] = X[i]; plan.rothXfixed_in[i, :N] = True
    # drained pins as ranges, as e7_tier2
    for (i, j, n), v in list(W.items()):
        avail = float(o["bal_in_n"][0, i, j, n]) - (X[i, n] if j == 1 else 0.0)
        if v > 0 and v >= avail - 0.01:
            W[(i, j, n)] = (max(0.0, v - 0.05), v)
    plan._pin_w = W; plan._seed_M_n = o["med_n"][0]
    opts = core._spending_options(); opts["bequest"] = 0.0
    plan.solve("maxSpending", core._options(**opts))
    print(plan.caseStatus)
    d = {k: abs(plan.w_ijn[k] - e7._mid(v)) for k, v in W.items()}
    top = sorted(d.items(), key=lambda kv: -kv[1])[:6]
    for k, v in top:
        print(k, "owl", plan.w_ijn[k], "pin", W[k], "diff", v, "rep b", o["bal_in_n"][0, k[0], k[1], k[2]], "owl b", plan.b_ijn[k])
