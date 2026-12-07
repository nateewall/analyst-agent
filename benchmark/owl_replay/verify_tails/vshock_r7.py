"""Verifier: replay-only checks of part 4 (shocked replays, demo mc100) and of the R7 tail measures.
No Owl path solves. usage: vshock_r7.py -> out/vshock_r7.json"""

import dataclasses
import json
import os
import sys

from vsetup import OUT, SCR, TRUTH, Case, k_tails, market, my_sustainable, np, rp
from analyst_agent.engines.owl.core import EARLY_SHOCK, EARLY_YEARS

sys.path.insert(0, os.path.join(SCR, "replay_scope", "rules"))  # the rules agent's final code (read only)
import rules  # noqa: E402

res = {"shocks": {}, "R7": {}}
c = Case("demo")
lib = market.owl_library()
for shock in ("social_security_cut", "early_drop", "higher_inflation"):
    scen = c.scenario if shock == "early_drop" else lib.resolve(shock)
    R = market.paths(scen, c.bank("mc100"), c.core.horizon())
    if shock == "early_drop":
        R = R.copy()
        R[:, :EARLY_YEARS, 0] += EARLY_SHOCK
    row = {}
    for w in ("base", "optimized"):
        P = c.P[w]
        if shock == "social_security_cut":
            P = dataclasses.replace(P, zeta=c.core.build(scen).zeta_in[0, : P.N].copy())
        sr = my_sustainable(P, R, hi_mult=4.0, iters=20)
        ok = rp.replay(P, R)["success"]
        B, T = k_tails(sr)
        row[w] = {"success": float(ok.mean()), "p10": float(np.quantile(sr, 0.10)),
                  "ES_r": float(100 * sr[B].mean() / c.need), "HEAD_T": float(100 * (sr[T].mean() / c.need - 1))}
    res["shocks"][shock] = row
    print(shock, row, flush=True)


def xmax_option(core):
    from owlplanner import utils as u

    options = core._options()
    if "maxRothConversion" not in options:
        return float("inf")
    v = u.get_monetary_option(options, "maxRothConversion", -1)
    return float("inf") if v < 0 else float(v)


for case in ("demo", "torpedo_single"):
    cc = c if case == "demo" else Case(case)
    for bank in ("mc100", "s2002x200"):
        R = cc.rates(bank)
        t = dict(np.load(f"{TRUTH}/truth_{bank}_{case}.npz"))
        for w in ("base", "optimized"):
            Rp = rules.rule_params(cc.plan[w], cc.need, xmax_option(cc.core))
            lo, hi = np.zeros(len(R)), np.full(len(R), 4 * cc.need)
            for _ in range(20):
                mid = 0.5 * (lo + hi)
                ok = rules.replay(Rp, R, "R7", need_real=mid)["success"]
                lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
            sr = lo
            run = rules.replay(Rp, R, "R7")
            ok_r = run["success"]
            hr = np.where(ok_r, run["bequest_real"], 0.0)
            so, ho = t[f"{w}_spending"], t[f"{w}_heirs"]
            B, T = k_tails(sr)
            Bo, To = k_tails(so)
            m = {"ES_r": 100 * sr[B].mean() / cc.need, "REC_B": 100 * (so[B] - sr[B]).mean() / cc.need,
                 "LS_T": 100 * ((so[T] - sr[T]) / cc.need).mean(),
                 "LB_T_share": (ho[T] - hr[T]).sum() / ho[T].sum(),
                 "recall": [len(set(B) & set(Bo)) / len(Bo), len(set(T) & set(To)) / len(To)],
                 "success_R7": float(ok_r.mean())}
            res["R7"][f"{case}/{bank}/{w}"] = {k: (float(v) if not isinstance(v, list) else v) for k, v in m.items()}
            print(case, bank, w, res["R7"][f"{case}/{bank}/{w}"], flush=True)
with open(f"{OUT}/vshock_r7.json", "w") as f:
    json.dump(res, f, indent=1)
