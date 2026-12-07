"""Check (c): Owl pinned to V0's decisions on its mean path, for the HSA cases (and demo as a control).

1. Full pin: every conversion and every withdrawal V0 made on Owl's mean path (all four accounts,
   HSA included) is pinned in Owl; Owl solves maxSpending on the mean rates, so only spending and
   the deposits to taxable are left to it. If the replay's taxes, Medicare premiums and HSA cap
   match Owl's, Owl lands at the need. Solved twice: bequest floor 0, and floor = 99.9% of the
   replay's heirs (the floor removes a known Owl degeneracy on base plans: with no weight on the
   bequest, Owl can book an early surplus as extra tax).
2. Cap boundary: only the year-n HSA withdrawal is pinned, at the replay's HSA cap + delta, every
   other decision free. Owl's _add_hsa_medical_cap row must refuse +delta and accept -delta, for
   delta = $50 and $1. Years: year 0 (both cases; before Medicare for demo_hsa_early) and year 1
   (on Medicare); Medicare premiums there depend only on MAGI before the plan, so the cap does not
   move with the free decisions.

Owl's loop starts every solve with Medicare premiums M_n = 0 (plan.py _computeNLstuff with x=None)
and its walk-back only acts after the first iteration, so its first LP caps HSA withdrawals at
other_medical_n alone. A pinned HSA withdrawal above that in a Medicare year makes the first LP
infeasible and Owl stops: the "unseeded" rows. The "seeded" rows start Owl's loop from the replay's
own Medicare premiums on the mean path (_computeNLstuff patched in this process only: x=None
then M_n = seed); Owl's loop still recomputes M_n from its own MAGI after every iteration, so the
answer is Owl's. Nothing in the repository or the Owl package is modified.

usage: owl_pinned_hsa.py [case,case,...]      Output: checks/out/owl_pinned_hsa.json
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from cases import Setup, np, rule_params_for  # noqa: E402
import rules  # noqa: E402
from owlplanner import Plan  # noqa: E402
from owlplanner import rates as owl_rates  # noqa: E402

_orig_wl = Plan._add_withdrawal_limits


def _wl(self):
    _orig_wl(self)
    pins = getattr(self, "_pin_w", None)
    if pins is not None:
        for (j, n), v in pins.items():
            self.B.setRange(self.vm["w"].idx(0, j, n), float(v), float(v))


Plan._add_withdrawal_limits = _wl
_orig_nl = Plan._computeNLstuff


def _nl(self, x, includeMedicare, fixedPsi=None):
    _orig_nl(self, x, includeMedicare, fixedPsi=fixedPsi)
    seed = getattr(self, "_seed_M_n", None)
    if x is None and seed is not None:
        self.M_n = np.array(seed, float).copy()


Plan._computeNLstuff = _nl
V0 = rules.VARIANTS["V0"]


def owl_solve(s, x=None, wpins=None, bequest=0.0, seed=None):
    core = s.core
    plan = s.core.build(s.scenario)
    n = int(plan.N_n)
    tau = np.ascontiguousarray(s.mean_rates()[0][:n].T)
    plan.tau_kn = tau
    plan.gamma_n = owl_rates.gen_gamma_n(tau)
    plan._adjustedParameters = False
    plan.caseStatus = "modified"
    plan.objective = "maxSpending"
    if x is not None:
        plan.myRothX_in[0, :n] = x
        plan.rothXfixed_in[0, :n] = True
    plan._pin_w = wpins
    plan._seed_M_n = seed
    opts = core._spending_options()
    opts["bequest"] = bequest / core.case.unit
    try:
        plan.solve("maxSpending", core._options(**opts))
    except Exception as error:  # noqa: BLE001
        return {"status": f"error: {error}"}
    st = str(plan.caseStatus)
    if st != "solved":
        return {"status": st, "convergence": str(getattr(plan, "convergenceType", ""))}
    return {"status": st, "convergence": str(getattr(plan, "convergenceType", "")), "g0": float(plan.g_n[0]),
            "bequest": float(plan.bequest), "hsa_w": plan.w_ijn[0, 3, :n].copy()}


def run(case):
    s = Setup(case)
    out = {"target": s.target}
    for w in ("optimized", "base"):
        R = rule_params_for(s, w)
        N = R.P.N
        r = rules.replay_v(R, s.mean_rates(), V0, rules.PRIMARY, detail=True)
        x, wd = r["x_n"][0], r["w_n"][0]
        heirs = float(r["bequest_real"][0])
        pins = {(j, n): wd[j, n] for j in range(4) for n in range(N)}
        seed = r["med_n"][0]
        row = {"replay_success": bool(r["success"][0]), "replay_heirs": round(heirs, 2),
               "replay_hsa_total": round(float(wd[3].sum()), 2)}
        for tag, floor, sd in (("unseeded_floor0", 0.0, None), ("seeded_floor0", 0.0, seed),
                               ("seeded_floor_heirs", 0.999 * heirs, seed)):
            o = owl_solve(s, copy.deepcopy(x), pins, floor, sd)
            row[tag] = {"status": o["status"], "convergence": o.get("convergence"),
                        "owl_g0_minus_need": None if "g0" not in o else round(o["g0"] - s.target, 2),
                        "owl_bequest": None if "bequest" not in o else round(o["bequest"], 2),
                        "heirs_diff_pct": None if "bequest" not in o else round(100 * (heirs / o["bequest"] - 1), 3)}
        out[w] = row
        print(case, w, row, flush=True)
    if s.plan("optimized")[1].beta_ij[0, 3] > 0:
        R = rule_params_for(s, "optimized")
        r = rules.replay_v(R, s.mean_rates(), V0, rules.PRIMARY, detail=True)
        cap = r["hsa_room_n"][0]
        seed = r["med_n"][0]
        bnd = {}
        for n in (0, 1):
            bnd[n] = {"replay_cap": round(float(cap[n]), 4), "medicare_year": bool(R.P.med_frac[n] > 0)}
            for tag, sd in (("unseeded", None), ("seeded", seed)):
                for d in (-50.0, -1.0, 1.0, 50.0):
                    o = owl_solve(s, None, {(3, n): cap[n] + d}, 0.0, sd)
                    bnd[n][f"{tag}_{d:+.0f}"] = o["status"]
            print(case, "boundary year", n, bnd[n], flush=True)
        out["cap_boundary"] = bnd
        out["cap_boundary_ok_seeded"] = all(
            b["seeded_+1"] != "solved" and b["seeded_+50"] != "solved" and b["seeded_-1"] == "solved"
            and b["seeded_-50"] == "solved" for b in bnd.values())
    return out


if __name__ == "__main__":
    cases = sys.argv[1].split(",") if len(sys.argv) > 1 else ["demo_hsa_early", "demo_hsa_medicare", "demo"]
    path = f"{HERE}/out/owl_pinned_hsa.json"
    res = json.load(open(path)) if os.path.exists(path) else {}
    for c in cases:
        res[c] = run(c)
    json.dump(res, open(path, "w"), indent=1, default=float)
