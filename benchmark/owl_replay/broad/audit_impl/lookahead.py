"""Experiment: the income cap evaluated with the year's MEAN taxable yield and capital-gain rate
(start-of-year information) instead of the path's realised ones. Tax settlement unchanged."""
import os, sys
S="/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
os.environ["ANALYST_AGENT_ENGINES"]="owl"
sys.path.insert(0, f"{S}/replay_scope/broad/rules")
import numpy as np
import cases, rules
from analyst_agent.engines.owl import market
MEANS = np.array([0.060, 0.040, 0.033, 0.028])
orig_ptt = rules.Year.pretax_to_target
def ptt_mean(self, w, target, lo_p1, hi_p1):
    P, n = self.P, self.n
    fak0, cgr0 = self.fak, self.cgr
    self.fak = np.full_like(fak0, float(P.alpha[0, 1:, n] @ np.maximum(0.0, MEANS[1:])))
    self.cgr = np.full_like(cgr0, max(0.0, MEANS[0] - P.mu))
    try:
        return orig_ptt(self, w, target, lo_p1, hi_p1)
    finally:
        self.fak, self.cgr = fak0, cgr0
V = rules.VARIANTS["V0"]
for cid in sys.argv[1:]:
    rs = cases.load_run_setup(cid)
    rates, R, _ = cases.scenario_inputs(rs, "base", "mc100")
    for plan in ("optimized", "base"):
        Rp = R[plan]
        C1 = rules.Counters(len(rates), Rp.P.N)
        rules.Year.pretax_to_target = orig_ptt
        a = rules.replay_v(Rp, rates, V, rules.PRIMARY, C=C1)
        C2 = rules.Counters(len(rates), Rp.P.N)
        rules.Year.pretax_to_target = ptt_mean
        b = rules.replay_v(Rp, rates, V, rules.PRIMARY, C=C2)
        rules.Year.pretax_to_target = orig_ptt
        e1, e2 = C1.summary(V)["events"], C2.summary(V)["events"]
        def k(e, name): return e[name]["path_years"], e[name]["by_year"][0], e[name]["paths"]
        print(f"{cid:10s} {plan:9s} success {a['success'].mean():.2f}->{b['success'].mean():.2f} flips {int((a['success']!=b['success']).sum())} "
              f"heirs med {np.median(a['bequest_real']):.0f}->{np.median(b['bequest_real']):.0f} | cap py/yr0/paths {k(e1,'income_cap_binding')} -> {k(e2,'income_cap_binding')} "
              f"| conv_cut {k(e1,'income_cap_conv_cut')} -> {k(e2,'income_cap_conv_cut')} | rmd_over_cap {k(e1,'rmd_over_cap')} -> {k(e2,'rmd_over_cap')} | topup {k(e1,'topup_any')} -> {k(e2,'topup_any')}")
