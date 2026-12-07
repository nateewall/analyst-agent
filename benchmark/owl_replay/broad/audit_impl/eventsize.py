"""Size distribution of income-cap and top-up events: Owl's mean path and the mc100 base paths."""
import os, sys, json
S="/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c"+"/scratchpad"
os.environ["ANALYST_AGENT_ENGINES"]="owl"
sys.path.insert(0, f"{S}/replay_scope/broad/rules")
import numpy as np
import cases, rules
MEANS = np.array([0.060, 0.040, 0.033, 0.028])
class RecC(rules.Counters):
    def __init__(self, Pn, N):
        super().__init__(Pn, N); self.vals = {}
    def add(self, name, n, mask, usd_real=None):
        m = np.asarray(mask, bool)
        if usd_real is not None and m.any():
            self.vals.setdefault(name, []).extend(np.asarray(np.broadcast_to(usd_real, m.shape))[m].tolist())
        super().add(name, n, mask, usd_real)
V0 = rules.VARIANTS["V0"]
agg = {}
for cid in sys.argv[1:]:
    rs = cases.load_run_setup(cid)
    rates, R, _ = cases.scenario_inputs(rs, "base", "mc100")
    for plan in ("optimized", "base"):
        Rp = R[plan]; N = Rp.P.N
        for label, rr in (("mean", np.tile(MEANS, (1, N, 1))), ("mc100", rates)):
            C = RecC(len(rr), N)
            rules.replay_v(Rp, rr, V0, rules.PRIMARY, C=C)
            for ev in ("income_cap_binding", "topup_any", "topup_taxable", "rmd_over_cap", "cap_cut_then_topup_pretax", "plan_edge_taxable", "deposit"):
                v = np.array(C.vals.get(ev, []))
                agg.setdefault((label, ev), []).extend(v.tolist())
                if label == "mean" and len(v):
                    print(f"{cid} {plan} mean-path {ev}: n={len(v)} median ${np.median(v):.2f} max ${v.max():.2f}")
for (label, ev), v in sorted(agg.items()):
    v = np.array(v)
    if not len(v): continue
    print(f"{label:6s} {ev:26s} n={len(v):6d}  <$10: {100*np.mean(v<10):5.1f}%  <$100: {100*np.mean(v<100):5.1f}%  <$1000: {100*np.mean(v<1000):5.1f}%  median ${np.median(v):,.0f}")
