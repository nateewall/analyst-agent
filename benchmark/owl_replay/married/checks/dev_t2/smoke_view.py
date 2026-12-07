import sys, time, dataclasses
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon  # pins the date
import numpy as np
import cases, cases2, rules2, replay_base as rb
for cid in sys.argv[1:]:
    t = time.perf_counter()
    rs, R2, P1 = cases2.tier2_from_tier1_cache(cid)
    for w in ("optimized", "base"):
        Pc = rs.R[w].P
        bad = []
        for f in dataclasses.fields(Pc):
            a, b = getattr(Pc, f.name), getattr(P1[w], f.name)
            if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
                same = np.asarray(a).shape == np.asarray(b).shape and np.array_equal(np.asarray(a), np.asarray(b))
            else:
                same = a == b
            if not same:
                bad.append(f.name)
        print(cid, w, "tier1 params from view vs cached: differ in", bad, f"{time.perf_counter()-t:.1f}s")
        R = R2[w]
        print("  R2 alpha contiguous", R.P.alpha.flags["C_CONTIGUOUS"], R.P.alpha.shape, "fx", R.fx.shape, "xmax", R.xmax,
              "fx0==tier1", np.array_equal(R.fx[0], rs.R[w].fx), "fw0==tier1", np.array_equal(R.fw[0], rs.R[w].fw),
              "head==", np.array_equal(R.head, rs.R[w].head), "tier==", np.array_equal(R.irmaa_plan_tier, rs.R[w].irmaa_plan_tier),
              "O==", np.array_equal(R.O_plan, rs.R[w].O_plan), "tau==", np.array_equal(R.tau_exp, rs.R[w].tau_exp))
