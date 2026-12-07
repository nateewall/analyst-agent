"""V0 (primary settings, HSA cap) on Owl's mean path for every ok case, both plans, from the setup cache."""
import os, sys, json
S="/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
os.environ["ANALYST_AGENT_ENGINES"]="owl"
sys.path.insert(0, f"{S}/replay_scope/broad/rules")
import numpy as np
import cases, rules
check_tau = "--check" in sys.argv
MEANS = np.array([0.060, 0.040, 0.033, 0.028])
m = json.load(open(f"{S}/replay_scope/broad/cases/manifest.json"))
ids = [e["id"] for e in m["cases"] if e["status"] == "ok"]
if check_tau:
    s = cases.Setup("BU-1_r0")
    print("tau_kn unique per class:", [np.unique(np.round(s.opt_solved.plan.tau_kn[k], 6)) for k in range(4)])
    sys.exit()
V0 = rules.VARIANTS["V0"]
rows = []
for cid in ids:
    rs = cases.load_run_setup(cid)
    for plan in ("optimized", "base"):
        R = rs.R[plan]; N = R.P.N
        mean = np.tile(MEANS, (1, N, 1))
        r = rules.replay_v(R, mean, V0, rules.PRIMARY, detail=True)
        C = rules.Counters(1, N); rules.replay_v(R, mean, V0, rules.PRIMARY, C=C)
        ev = {k: v["path_years"] for k, v in C.summary(V0)["events"].items() if v["path_years"] and k not in ("deposit",)}
        mr = float(r["min_ratio"][0])
        rows.append((cid, plan, bool(r["success"][0]), mr, float(r["bequest_real"][0]), rs.plan_info[plan]["bequest_real"], ev))
for row in rows:
    cid, plan, ok, mr, beq, owl, ev = row
    flag = "" if ok else "  <-- FAILS at V0 tolerance"
    print(f"{cid:18s} {plan:9s} success={ok} min_ratio={mr:.7f} heirs_err={100*(beq/owl-1):+.3f}% events={ev}{flag}")
print("fails:", sum(not r[2] for r in rows), "of", len(rows))
