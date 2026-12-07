"""Off-mean-path pinned check with and without a bequest floor at the replay's heirs (x 0.998), on given paths.
usage: vpinned2.py <case> <bank> <rule> <which> <p,p,...>"""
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
case, bank, rule, which = sys.argv[1:5]
paths = [int(p) for p in sys.argv[5].split(",")]
s = VSetup(case); core = s.core; T = s.target
rates = s.rates(bank); R = rparams(s, which)
res = {}
for p in paths:
    r = rules.replay(R, rates[p:p + 1], rule, detail=True)
    heirs = float(r["bequest_real"][0]); row = {"replay_heirs": round(heirs)}
    for label, floor in (("nofloor", 0.0), ("floor", heirs * 0.998)):
        plan = core.build(s.scenario); N = int(plan.N_n)
        tau = np.ascontiguousarray(rates[p][:N].T)
        plan.tau_kn = tau; plan.gamma_n = owl_rates.gen_gamma_n(tau)
        plan._adjustedParameters = False; plan.caseStatus = "modified"; plan.objective = "maxSpending"
        plan.myRothX_in[0, :N] = copy.deepcopy(r["x_n"][0]); plan.rothXfixed_in[0, :N] = True
        plan._pin_w = copy.deepcopy(r["w_n"][0])
        plan.solve("maxSpending", core._options(**{**core._spending_options(), "bequest": floor / core.case.unit}))
        row[label] = ({"g0_minus_need": round(float(plan.g_n[0]) - T, 1), "owl_bequest": round(float(plan.bequest)),
                       "conv": str(getattr(plan, "convergenceType", ""))} if plan.caseStatus == "solved" else str(plan.caseStatus))
    res[p] = row; print(case, bank, rule, which, p, row, flush=True)
json.dump(res, open(f"{OUT}/vpinned2_{rule}_{which}_{bank}_{case}.json", "w"), indent=1)
