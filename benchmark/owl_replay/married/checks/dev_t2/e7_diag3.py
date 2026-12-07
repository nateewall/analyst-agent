"""Dev: prefix search for the infeasible pin set on modest_couple optimized."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc
import numpy as np
import grid, cases, cases2, rules2
import e7_owl_pinned as e7
np.seterr(all="ignore")
e7._patch_owl()
cid, w = "modest_couple", "optimized"
rs = cases2.load_run_setup2(cid)
a = rs.plan_arrays[w]; R = rs.R[w]; N = R.P.N
mean = a["tau_kn"][:, :N].T[None].copy()
o = rules2.replay_v2(R, mean, rules2.VARIANTS2["V0"], detail=True)
X = np.array(o["x_in_n"][0])
Wf = {(i, j, n): float(o["w_in_n"][0, i, j, n]) for i in range(2) for j in range(4) for n in range(N)}
free = {k: (0.0, 1e12) for k in Wf}
def st(W_, X_=X):
    return e7.owl_solve(rs, a, X_.copy(), W_, o["med_n"][0], 0.0, None)["status"]
with grid.cpu_lock("dev e7 diag3"):
    for j in (1, 2):
        for k in range(1, N + 1):
            W2 = dict(free); W2.update({(1, j, n): Wf[(1, j, n)] for n in range(k)})
            s_ = st(W2)
            if s_ != "solved":
                print("account", j, "first infeasible prefix ends at year", k - 1); break
        else:
            print("account", j, "all prefixes solved with x at replay values")
    for n in range(N):
        print(n, "p1 b", np.round(o["bal_in_n"][0, 1, :3, n], 3), "w", np.round(o["w_in_n"][0, 1, :3, n], 3), "x", round(float(X[1, n]), 3),
              "| plan b", np.round(a["b_ijn"][1, :3, n], 3), "w", np.round(a["w_ijn"][1, :3, n], 3), "x", round(float(a["x_in"][1, n]), 3))
