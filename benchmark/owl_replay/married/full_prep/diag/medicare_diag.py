"""Diagnose E4 Medicare misses on the BU-4 single versions (no solve; cached setups)."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc
import numpy as np
import replay_base as rb
import rules
from owlplanner import tax_federal as tx

CASES = [("BU-4_r0@single", "optimized", [18, 22]), ("BU-4_r1@single", "optimized", [28]),
         ("BU-4_r1@single", "base", [24, 25, 26]), ("BU-4_r2@single", "optimized", [25])]
for cid, w, years in CASES:
    r = mc.rs(cid)
    a = r.plan_arrays[w]
    P = r.R[w].P
    N = P.N
    gp = P.gamma_plan
    mean = a["tau_kn"][:, :N].T[None].copy()
    o = rules.replay_v(r.R[w], mean, rules.VARIANTS["V0"], rules.PRIMARY, detail=True)
    # replay MAGI: recompute along the mean path
    import full_state_tax as fst
    T, st, magi_rep = fst.recompute(r.R[w], mean, o)
    print(cid, w, "convergence", a.get("convergence"), "nfrozen", P.nfrozen, "status", P.med_status[:3])
    for n in years:
        br = tx.irmaaBrackets[P.med_status[n]]
        lower = np.array(br[1:-1]) * gp[n]
        top = br[-1] * (gp[n] / gp[P.nfrozen] if (P.nfrozen >= 0 and n > P.nfrozen) else 1.0) if P.nfrozen >= 0 else br[-1] * gp[n]
        thr = list(lower) + [top]
        mo, mr = a["MAGI_n"][n - 2], magi_rep[n - 2]
        def tier(m):
            t = int(np.sum(m > lower)); return t + int(t == len(br) - 2 and m >= top)
        med_owl_magi = float(rb.medicare(P, n, np.array([gp[n]]), gp[None, :], np.array([mo]))[0])
        med_rep = o["med_n"][0, n]
        print(f"  n={n} Owl M_n {a['M_n'][n]:.2f} | premium at Owl MAGI {med_owl_magi:.2f} (tier {tier(mo)}) | replay premium {med_rep:.2f} (tier {tier(mr)})")
        print(f"     Owl MAGI[n-2] {mo:,.2f}  replay MAGI[n-2] {mr:,.2f}  diff {mr-mo:,.2f}; thresholds {[round(t) for t in thr]}")
        near = min(thr, key=lambda t: abs(t - mo)); print(f"     nearest threshold {near:,.2f}: Owl MAGI - thr = {mo-near:,.2f}; replay - thr = {mr-near:,.2f}")
