"""Diagnose the two E3 misses (SR-2_r3@S2 base, SR-2_r3@S2-60 base): at Owl's own flows, with Owl's loop values
(e3_meanpath.owl_loop), each tax part against Owl's stored value, year by year. No solve; cached setups."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc
import numpy as np
import replay_base as rb
import e3_meanpath as e3

for cid, w in [(a, b) for a, b in (x.split() for x in sys.argv[1:])]:
    r = mc.rs(cid)
    a = r.plan_arrays[w]
    P = r.R[w].P
    N = P.N
    psi, fix, rows = e3.owl_flows(r, w)
    print(cid, w, a["convergence"], "gap", a.get("gap"), "n_d", a["n_d"])
    tot = 0.0
    with e3.owl_loop(P, psi, fix):
        for n in range(N):
            T, magi, parts = e3._taxes_at_owl_flows(r, w, n, rb.year_taxes)
            fed, ltcg, niit, pen, st, med = (float(np.ravel(v)[0]) for v in parts[:6])
            d = {"fed": fed - a["T_n"][n], "ltcg": ltcg - a["U_n"][n], "niit": niit - a["J_n"][n],
                 "state": st - a["st_T_n"][n], "med": med - a["M_n"][n], "magi": float(magi[0]) - a["MAGI_n"][n]}
            big = {k: round(v, 2) for k, v in d.items() if abs(v) > 1.0}
            if big:
                print("  n", n, big, "pen", round(pen, 2))
            if n < a["n_d"]:
                tot += d["fed"] + d["ltcg"] + d["niit"] + d["state"] + d["med"] + pen
    print("  sum of tax differences before n_d (nominal):", round(tot, 2))


def bonus_check(cid, w):
    """Year 1-2: Owl's deduction sigmaBar_n (with the senior bonus from its loop) against the exact deduction at
    Owl's own MAGI (sigma_unit g + the bonus phased out at MAGI); the fed difference it implies."""
    from owlplanner import tax_federal as tx
    r = mc.rs(cid)
    a = r.plan_arrays[w]
    P = r.R[w].P
    for n in (0, 1, 2, 3):
        g = P.gamma_plan[n]
        magi = a["MAGI_n"][n]
        bonus = P.bonus_count[n] * max(0.0, tx.SENIOR_BONUS - tx.SENIOR_BONUS_PHASEOUT_RATE * max(0.0, magi - P.bonus_thr[n]))
        sig = P.sigma_unit[n] * g + bonus
        print(f"  {cid} {w} n={n} bonus_count {P.bonus_count[n]} MAGI {magi:,.2f} thr {P.bonus_thr[n]:,.0f} exact sigma {sig:,.2f}"
              f" Owl sigmaBar {a['sigmaBar_n'][n]:,.2f} diff {a['sigmaBar_n'][n]-sig:,.2f}; G_n {a['G_n'][n]:,.2f} e_n {a['e_n'][n]:,.2f}")


if __name__ == "__main__":
    for x in sys.argv[1:]:
        bonus_check(*x.split())
