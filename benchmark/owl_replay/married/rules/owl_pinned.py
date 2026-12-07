"""Does the replay's tax arithmetic hold for each rule's own decisions? On Owl's mean-rate path,
pin every conversion and withdrawal the rule made in Owl (only spending and the deposits to
taxable are left to Owl), solve maxSpending with no bequest floor, and compare: Owl's
first-year spending with the need (equal if Owl's taxes match the replay's in every year), and
Owl's bequest with the replay's heirs.
(A first version pinned only tax-deferred/Roth/HSA withdrawals and solved maxBequest at the
need; Owl's loop then mostly stopped on an unsolvable iterate: out/pinned_bequest_<case>.json.)

usage: owl_pinned.py <case,case,...>      Output: out/pinned_<case>.json
"""

import copy
import json
import sys

from cases import OUT, Setup, np, rule_params_for
import rules
from owlplanner import Plan
from owlplanner import rates as owl_rates

_orig_wl = Plan._add_withdrawal_limits


def _wl(self):
    _orig_wl(self)
    pins = getattr(self, "_pin_w", None)
    if pins is not None:
        for j in range(self.N_j):
            for n in range(self.N_n):
                v = float(pins[j, n])
                self.B.setRange(self.vm["w"].idx(0, j, n), v, v)


Plan._add_withdrawal_limits = _wl


def owl_bequest(s, x, w):
    core = s.core
    plan = s.core.build(s.scenario)
    n = int(plan.N_n)
    tau = np.ascontiguousarray(s.mean_rates()[0][:n].T)
    plan.tau_kn = tau
    plan.gamma_n = owl_rates.gen_gamma_n(tau)
    plan._adjustedParameters = False
    plan.caseStatus = "modified"
    plan.objective = "maxSpending"
    plan.myRothX_in[0, :n] = x
    plan.rothXfixed_in[0, :n] = True
    plan._pin_w = w
    plan.solve("maxSpending", core._options(**core._spending_options()))
    if plan.caseStatus != "solved":
        return None, None, str(plan.caseStatus)
    return float(plan.g_n[0]), float(plan.bequest), str(getattr(plan, "convergenceType", ""))


def run(case):
    s = Setup(case)
    out = {}
    for which in ("optimized", "base"):
        R = rule_params_for(s, which)
        out[which] = {}
        for rule in rules.RULES:
            r = rules.replay(R, s.mean_rates(), rule, detail=True)
            x, w = r["x_n"][0], r["w_n"][0]
            g0, beq, conv = owl_bequest(s, copy.deepcopy(x), copy.deepcopy(w))
            rep = float(r["bequest_real"][0])
            out[which][rule] = {"owl_g0_minus_need": None if g0 is None else round(g0 - s.target, 1),
                                "replay_heirs": round(rep), "owl_heirs_pinned": None if beq is None else round(beq),
                                "heirs_diff_pct": None if beq is None else round(100 * (rep / beq - 1), 3), "owl": conv}
            print(case, which, rule, out[which][rule], flush=True)
    with open(f"{OUT}/pinned_{case}.json", "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    for c in sys.argv[1].split(","):
        run(c)
