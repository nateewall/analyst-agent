import sys, time, dataclasses
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon  # pins the date
import numpy as np
np.seterr(all="ignore")
import cases, cases2, rules, rules2
cid = sys.argv[1]; npaths = int(sys.argv[2]); variants = sys.argv[3].split(",")
rs, R2, _ = cases2.tier2_from_tier1_cache(cid)
rates, R1, _ = cases.scenario_inputs(rs, "base", "mc100")
rs2 = dataclasses.replace(rs, R=R2)
rates2, R2s, _ = cases.scenario_inputs(rs2, "base", "mc100")
assert np.array_equal(rates, rates2)
rates = rates[:npaths]
for w in ("optimized", "base"):
    for v in variants:
        V1 = rules.VARIANTS[v]; V2 = rules2.VARIANTS2[v]
        if V1.optimized_only and w != "optimized": continue
        t = time.perf_counter()
        a = rules.replay_v(R1[w], rates, V1, rules.PRIMARY, detail=True)
        t1 = time.perf_counter() - t; t = time.perf_counter()
        b = rules2.replay_v2(R2s[w], rates, V2, rules2.PRIMARY, detail=True)
        t2 = time.perf_counter() - t
        out = {}
        for k in ("spend_real", "x_n", "w_n", "d_n", "bal_n", "tax_n"):
            out[k] = float(np.max(np.abs(a[k] - b[k])))
        p2 = float(np.abs(b["bal_in_n"][:, 1]).max())
        print(cid, w, v, {k: f"{x:.3g}" for k, x in out.items()}, "succ==", np.array_equal(a["success"], b["success"]),
              "heirs", f"{np.max(np.abs(a['bequest_real']-b['bequest_real'])):.3g}", "p2max", p2, f"t1 {t1:.1f}s t2 {t2:.1f}s")
