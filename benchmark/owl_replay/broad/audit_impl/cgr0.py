"""Year-0 capital-gain rate: the path's LAST-year stock return (np.roll) vs the mean."""
import os, sys
S="/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
os.environ["ANALYST_AGENT_ENGINES"]="owl"
sys.path.insert(0, f"{S}/replay_scope/broad/rules")
import numpy as np
import cases, rules
orig_init = rules.Year.__init__
def init_mean(self, R, n, g, gamma, fak, cgr, b, need, magi2):
    if n == 0:
        cgr = np.full_like(cgr, max(0.0, 0.06 - R.P.mu))
    orig_init(self, R, n, g, gamma, fak, cgr, b, need, magi2)
V0 = rules.VARIANTS["V0"]
for cid in sys.argv[1:]:
    rs = cases.load_run_setup(cid)
    rates, R, _ = cases.scenario_inputs(rs, "base", "mc100")
    for plan in ("optimized", "base"):
        Rp = R[plan]
        rules.Year.__init__ = orig_init
        a = rules.replay_v(Rp, rates, V0, rules.PRIMARY, detail=True)
        rules.Year.__init__ = init_mean
        b = rules.replay_v(Rp, rates, V0, rules.PRIMARY, detail=True)
        rules.Year.__init__ = orig_init
        dt = (a["tax_n"][:, 0] - b["tax_n"][:, 0])
        print(f"{cid} {plan}: year-0 tax diff (realised last-year cgr minus mean) min {dt.min():.0f} max {dt.max():.0f}; success flips {int((a['success']!=b['success']).sum())}; median heirs {np.median(a['bequest_real']):.0f} vs {np.median(b['bequest_real']):.0f}")
