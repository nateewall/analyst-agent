"""The 8 pinned-check exceptions (widow72_FL and modest_single base: Owl g0 above the need, bequest
8% below the replay's heirs) were explained as an LP degeneracy. Test: same full pinning on the mean
path, but maxSpending with a bequest floor at the replay's heirs (x 0.998). If Owl still reaches the
need, the replay's heirs are attainable by Owl for the same decisions, i.e. no replay tax error.
usage: vpinned_floor.py <case,case> <rule,rule>"""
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
res = {}
for case in sys.argv[1].split(","):
    s = VSetup(case); core = s.core; T = s.target
    mean = s.opt_solved.plan.tau_kn[:, : int(s.opt_solved.plan.N_n)].T[None, :, :].copy()
    for rule in sys.argv[2].split(","):
        for which in ("base", "optimized"):
            R = rparams(s, which)
            r = rules.replay(R, mean, rule, detail=True)
            heirs = float(r["bequest_real"][0])
            row = {"replay_heirs": round(heirs)}
            for label, floor in (("nofloor", 0.0), ("floor", heirs * 0.998)):
                plan = core.build(s.scenario); N = int(plan.N_n)
                tau = np.ascontiguousarray(mean[0][:N].T)
                plan.tau_kn = tau; plan.gamma_n = owl_rates.gen_gamma_n(tau)
                plan._adjustedParameters = False; plan.caseStatus = "modified"; plan.objective = "maxSpending"
                plan.myRothX_in[0, :N] = copy.deepcopy(r["x_n"][0]); plan.rothXfixed_in[0, :N] = True
                plan._pin_w = copy.deepcopy(r["w_n"][0])
                plan.solve("maxSpending", core._options(**{**core._spending_options(), "bequest": floor / core.case.unit}))
                row[label] = ({"g0_minus_need": round(float(plan.g_n[0]) - T, 1), "owl_bequest": round(float(plan.bequest)),
                               "conv": str(getattr(plan, "convergenceType", ""))} if plan.caseStatus == "solved" else str(plan.caseStatus))
            res[f"{case}/{rule}/{which}"] = row
            print(case, rule, which, row, flush=True)
json.dump(res, open(f"{OUT}/vpinned_floor.json", "w"), indent=1)
