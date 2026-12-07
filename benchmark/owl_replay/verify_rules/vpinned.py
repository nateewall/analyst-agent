"""Off the mean path: does the replay's tax arithmetic hold for R7's (and R1's) own decisions on
real market paths? For chosen paths that the rule funds, pin every conversion and withdrawal the
rule made in Owl (deposits and spending left to Owl), solve maxSpending (no bequest floor) on that
path's rates, and compare Owl's first-year spending with the need and Owl's bequest with the
replay's heirs. Same pinning mechanism as rules/owl_pinned.py (monkeypatch in this process only).
usage: vpinned.py <case> <bank> <rule> [npaths]"""
import copy, json, sys
from vsetup import OUT, VSetup, np, rparams
import rules
from owlplanner import Plan
from owlplanner import rates as owl_rates

_orig = Plan._add_withdrawal_limits
def _wl(self):
    _orig(self)
    pins = getattr(self, "_pin_w", None)
    if pins is not None:
        for j in range(self.N_j):
            for n in range(self.N_n):
                self.B.setRange(self.vm["w"].idx(0, j, n), float(pins[j, n]), float(pins[j, n]))
Plan._add_withdrawal_limits = _wl

case, bank, rule = sys.argv[1], sys.argv[2], sys.argv[3]
npaths = int(sys.argv[4]) if len(sys.argv) > 4 else 6
s = VSetup(case); core = s.core; T = s.target
rates = s.rates(bank)
res = {}
for which in ("optimized", "base"):
    R = rparams(s, which)
    full = rules.replay(R, rates, rule)
    ok = full["success"]; beq = full["bequest_real"]
    idx = np.flatnonzero(ok)
    order = idx[np.argsort(beq[idx])]
    # spread over the funded paths: lowest heirs (near the boundary) to highest (IRMAA tiers)
    pick = sorted(set(order[np.linspace(0, len(order) - 1, npaths).round().astype(int)].tolist()))
    res[which] = []
    for p in pick:
        r = rules.replay(R, rates[p:p + 1], rule, detail=True)
        x, w = r["x_n"][0], r["w_n"][0]
        plan = core.build(s.scenario)
        N = int(plan.N_n)
        tau = np.ascontiguousarray(rates[p][:N].T)
        plan.tau_kn = tau; plan.gamma_n = owl_rates.gen_gamma_n(tau)
        plan._adjustedParameters = False; plan.caseStatus = "modified"; plan.objective = "maxSpending"
        plan.myRothX_in[0, :N] = copy.deepcopy(x); plan.rothXfixed_in[0, :N] = True
        plan._pin_w = copy.deepcopy(w)
        plan.solve("maxSpending", core._options(**core._spending_options()))
        if plan.caseStatus != "solved":
            row = {"path": p, "owl": str(plan.caseStatus)}
        else:
            # per-year tax comparison: Owl's total tax+premium rows vs the replay's
            owl_tax = None
            try:
                owl_tax = (plan.T_n + plan.U_n + plan.J_n + plan.m_n + plan.P_n)[:N] if hasattr(plan, "P_n") else None
            except Exception:
                owl_tax = None
            row = {"path": p, "g0_minus_need": round(float(plan.g_n[0]) - T, 1),
                   "replay_heirs": round(float(r["bequest_real"][0])), "owl_heirs": round(float(plan.bequest)),
                   "heirs_diff_pct": round(100 * (float(r["bequest_real"][0]) / max(float(plan.bequest), 1.0) - 1), 3),
                   "conv_total": round(float(x.sum())), "owl": str(getattr(plan, "convergenceType", ""))}
        res[which].append(row)
        print(case, bank, rule, which, row, flush=True)
json.dump(res, open(f"{OUT}/vpinned_{rule}_{bank}_{case}.json", "w"), indent=1)
