"""Overlap of hsa_cap_shares and hsa_cap_topup in the same path-year; and the effect of year-0 cgr look-ahead."""
import os, sys
S="/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
os.environ["ANALYST_AGENT_ENGINES"]="owl"
sys.path.insert(0, f"{S}/replay_scope/broad/rules")
import numpy as np
import cases, rules
class RecC(rules.Counters):
    def __init__(self, Pn, N):
        super().__init__(Pn, N); self.m = {}; self.u = {}
    def add(self, name, n, mask, usd_real=None):
        m = np.asarray(mask, bool)
        self.m[(name, n)] = m.copy()
        self.u[(name, n)] = np.where(m, usd_real, 0.0) if usd_real is not None else None
        super().add(name, n, mask, usd_real)
V0 = rules.VARIANTS["V0"]
tot = {"shares": 0.0, "topup": 0.0, "both_py": 0, "shares_py": 0, "topup_py": 0, "overlap_usd": 0.0}
for cid in sys.argv[1:]:
    rs = cases.load_run_setup(cid)
    for sc in ("base", "resampled_history"):
        rates, R, _ = cases.scenario_inputs(rs, sc, "mc100")
        for plan in ("optimized", "base"):
            Rp = R[plan]; N = Rp.P.N
            C = RecC(len(rates), N)
            rules.replay_v(Rp, rates, V0, rules.PRIMARY, C=C)
            for n in range(N):
                a = C.m.get(("hsa_cap_shares", n)); b = C.m.get(("hsa_cap_topup", n))
                if a is None or b is None: continue
                both = a & b
                tot["both_py"] += int(both.sum()); tot["shares_py"] += int(a.sum()); tot["topup_py"] += int(b.sum())
                ua, ub = C.u[("hsa_cap_shares", n)], C.u[("hsa_cap_topup", n)]
                tot["shares"] += float(ua.sum()); tot["topup"] += float(ub.sum())
                tot["overlap_usd"] += float(np.minimum(ua, ub)[both].sum())
print(tot)
