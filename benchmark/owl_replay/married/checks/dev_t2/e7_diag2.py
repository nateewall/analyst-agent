"""Dev: drained-account pins with a 5-cent range."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc
import numpy as np
import grid, cases, cases2, rules2
import e7_owl_pinned as e7
np.seterr(all="ignore")
e7._patch_owl()
for cid in ("modest_couple", "tests_couple"):
  for w in ("optimized", "base"):
    rs = cases2.load_run_setup2(cid)
    a = rs.plan_arrays[w]; R = rs.R[w]; N = R.P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    o = rules2.replay_v2(R, mean, rules2.VARIANTS2["V0"], detail=True)
    X = np.array(o["x_in_n"][0]); W = {}
    nd_ = 0
    for i in range(2):
        for j in range(4):
            for n in range(N):
                v = float(o["w_in_n"][0, i, j, n]); b = float(o["bal_in_n"][0, i, j, n]) - (X[i, n] if j == 1 else 0.0)
                if v > 0 and v >= b - 0.01:
                    W[(i, j, n)] = (max(0.0, v - 0.05), v); nd_ += 1
                else:
                    W[(i, j, n)] = v
    with grid.cpu_lock("dev e7 diag2"):
        r = e7.owl_solve(rs, a, X.copy(), W, o["med_n"][0], 0.0, None)
    print(cid, w, "drained pins", nd_, r["status"], r.get("g0", 0) - rs.target if "g0" in r else None, r.get("w_pinned_back"))
