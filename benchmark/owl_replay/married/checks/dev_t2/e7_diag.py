"""Dev: which pins make modest_couple optimized infeasible in E7 Tier 2."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc
import numpy as np
import grid, cases, cases2, rules2
import e7_owl_pinned as e7
np.seterr(all="ignore")
e7._patch_owl()
cid, w = sys.argv[1], sys.argv[2]
rs = cases2.load_run_setup2(cid)
a = rs.plan_arrays[w]; R = rs.R[w]; N = R.P.N
mean = a["tau_kn"][:, :N].T[None].copy()
o = rules2.replay_v2(R, mean, rules2.VARIANTS2["V0"], detail=True)
X = np.array(o["x_in_n"][0]); Wf = {(i, j, n): float(o["w_in_n"][0, i, j, n]) for i in range(2) for j in range(4) for n in range(N)}
seed = o["med_n"][0]
def st(X_, W_):
    big = 1e12
    r = e7.owl_solve(rs, a, X_.copy(), W_, seed, 0.0, None)
    return r["status"]
with grid.cpu_lock("dev e7 diag"):
    print("all", st(X, Wf))
    # conversions only: withdrawals free (0, big)
    Wfree = {k: (0.0, 1e12) for k in Wf}
    print("conv only", st(X, Wfree))
    print("withdrawals only (conversions at plan)", st(np.asarray(a["x_in"])[:, :N], Wf))
    # by person / account
    for i in range(2):
        for j in range(4):
            W2 = {k: (v if (k[0] == i and k[1] == j) else (0.0, 1e12)) for k, v in Wf.items()}
            print("pin only w", i, j, st(np.asarray(a["x_in"])[:, :N], W2))
    for i in range(2):
        X2 = np.asarray(a["x_in"])[:, :N].copy(); X2[i] = X[i]
        print("pin only x person", i, st(X2, Wfree))
    print("rep vs plan x by person/year max diff", np.abs(X - np.asarray(a["x_in"])[:, :N]).max(axis=1))
    print("rep vs plan w max diff per (i,j)", np.abs(o["w_in_n"][0] - np.asarray(a["w_ijn"])[:, :, :N]).max(axis=2).round(3))
    xp = np.asarray(a["x_in"])[:, :N]
    for j in (1, 2):
        bad = []
        for n in range(N):
            W2 = {k: (v if (k[0] == 1 and k[1] == j and k[2] == n) else (0.0, 1e12)) for k, v in Wf.items()}
            s_ = st(xp, W2)
            if s_ != "solved":
                bad.append(n)
        print("person 1 account", j, "infeasible single-year pins:", bad)
        for n in bad:
            print("  n", n, "rep w", o["w_in_n"][0, 1, j, n], "plan w", a["w_ijn"][1, j, n], "rep b", o["bal_in_n"][0, 1, j, n], "plan b", a["b_ijn"][1, j, n], "rep x", o["x_in_n"][0, 1, n], "plan x", a["x_in"][1, n], "rho", R.P.rho[1, n], "horizon", R.P.horizons, "n_d", R.P.n_d)
