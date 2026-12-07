"""Tracking on vs off: V6/V7 replay outputs and tax_evals identical (no hook)."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/audit")
from acommon import cases, np, rules, setup, write  # noqa
out = []
for cid, plan, scen in [("torpedo_single", "optimized", "stress_inflation"), ("BU-5_r0", "base", "stress_healthcare"),
                        ("demo_maxspend", "optimized", "lower_returns")]:
    rs = setup(cid)
    rates, R, _ = cases.scenario_inputs(rs, scen, "mc100")
    Rp = R[plan]
    for vn in ("V6", "V7"):
        V = rules.VARIANTS[vn]
        a = rules.replay_v(Rp, rates, V, rules.PRIMARY, detail=True)
        b = rules.replay_v(Rp, rates, V, rules.PRIMARY, detail=True, C=rules.Counters(len(rates), Rp.P.N))
        diff = [k for k in a if not np.array_equal(np.asarray(a[k]), np.asarray(b[k]), equal_nan=True)]
        out.append({"cell": [cid, plan, scen, vn], "keys_differ": diff, "tax_evals": [a["tax_evals"], b["tax_evals"]]})
        print(out[-1])
print(write("a8_track_identity.json", out))
