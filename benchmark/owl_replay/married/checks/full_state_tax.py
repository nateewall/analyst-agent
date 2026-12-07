"""(full grid) State income tax on the mean path: Owl's married state tax against the replay's, year by year.

Cases: every ok case of the full grid (manifest entries with grid_step "full") whose plan carries a state income tax
(P.has_state; the specs IV-5 and SR-5 draw NY, MN, CA, NJ, OR; every other spec draws FL, NV, TX, TN or WA), both
plans, under every arm that solved (M1, the single version, S2, S2-60, S1).

For each plan: V0 (primary settings) on the plan's own rates (the mean path, the cached setup; no solve), then the
replay's taxes of each year recomputed at the replay's own flows (rb.year_taxes with the path's gamma, the realised
fak and cgr as replay_v builds them, the year's start balance, withdrawals, conversion and deposit, and the replay's
own MAGI two years back). The recomputed total must equal the replay's recorded tax (tax_n) within $0.01 a year
(fidelity); its state part is then the replay's state tax. Owl's is st_T_n of the solved plan (net of the personal
credit). Two runs, as E3: plain (the exact formulas) and owl_loop (Owl's loop values of taxable SS, LTCG and NIIT in
the years where Owl's accepted iterate is off its own exact formula; e3_meanpath.owl_loop).

Gate (stated before the run): fidelity within $0.01 in every year; in the owl_loop run, lifetime state tax within
0.5% of Owl's, and every year whose state tax differs from Owl's by more than $1 is a year where the replay's flows
differ from Owl's (pre-tax withdrawal, conversion, taxable withdrawal or deposit off by more than $1): a flow
difference, which E3 bounds, not a state-tax formula difference (check E4's state item compares the formula at Owl's
own flows, within $1). The plain run is reported.

usage: full_state_tax.py        Output: checks/out/full_state_tax.json
"""

import sys

import mcommon as mc
import numpy as np
import replay_base as rb
import rules

import e3_meanpath as e3

V0 = rules.VARIANTS["V0"]
FID_BAR = 0.01
YEAR_BAR = 1.0
LIFE_BAR_PCT = 0.5
FLOW_BAR = 1.0


def recompute(R, rates, o):
    """Each year's taxes at the replay's own flows: (total (N,), state (N,), magi (N,))."""
    P = R.P
    N = P.N
    tau = rates[:, :N, :]
    gamma = o["gamma"]
    fak = np.einsum("kn,pnk->pn", P.alpha[0, 1:, :], np.maximum(0.0, tau[:, :, 1:]))
    cgr = np.maximum(0.0, np.roll(tau[:, :, 0], 1, axis=1) - P.mu)
    T, st, magi = np.zeros(N), np.zeros(N), np.zeros(N)
    for n in range(N):
        g = gamma[:, n]
        magi2 = np.array([magi[n - 2] if n >= 2 else 0.0])
        t, m, parts = rb.year_taxes(P, n, g, gamma, None, fak[:, n], cgr[:, n], o["bal_n"][:, 0, n],
                                    o["w_n"][:, 0, n], o["w_n"][:, 1, n], o["x_n"][:, n], o["d_n"][:, n], magi2)
        T[n], magi[n], st[n] = float(np.ravel(t)[0]), float(np.ravel(m)[0]), float(np.ravel(parts[4])[0])
    return T, st, magi


def one_run(r, w, R, mean):
    a = r.plan_arrays[w]
    N = R.P.N
    o = rules.replay_v(R, mean, V0, rules.PRIMARY, detail=True)
    T, st, _ = recompute(R, mean, o)
    fid = float(np.max(np.abs(T - o["tax_n"][0])))
    st_owl = np.asarray(a["st_T_n"][:N], float)
    d = st - st_owl
    wo = a["w_ijn"][:, :, :N].sum(0)
    flow = np.maximum.reduce([np.abs(o["w_n"][0, 1] - wo[1]), np.abs(o["x_n"][0] - a["x_in"][:, :N].sum(0)),
                              np.abs(o["w_n"][0, 0] - wo[0]), np.abs(o["d_n"][0] - a["d_in"][:, :N].sum(0))])
    over = np.flatnonzero(np.abs(d) > YEAR_BAR)
    unexplained = [int(n) for n in over if flow[n] <= FLOW_BAR]
    life_pct = 100 * (st.sum() / st_owl.sum() - 1) if st_owl.sum() > 0 else 0.0
    return {
        "funded": bool(o["success"][0]),
        "fidelity_max_abs": mc.r2(fid, 6),
        "state_tax_replay_total_nominal": mc.r2(st.sum()), "state_tax_owl_total_nominal": mc.r2(st_owl.sum()),
        "lifetime_diff_pct": mc.r2(life_pct, 5),
        "max_abs_year_diff": mc.r2(np.abs(d).max(), 4), "max_diff_year": int(np.argmax(np.abs(d))),
        "years_with_state_tax_owl": int(np.sum(st_owl > 0.5)),
        "years_over_1": {int(n): {"diff": mc.r2(d[n]), "flow_gap_max": mc.r2(flow[n])} for n in over},
        "years_over_1_without_flow_gap": unexplained,
        "pass": bool(fid <= FID_BAR and abs(life_pct) <= LIFE_BAR_PCT and not unexplained),
    }


def main(argv):
    es = mc.entries()
    rows = []
    for cid in mc.full_ok_ids():
        r = mc.rs(cid)
        for w in ("optimized", "base"):
            R = r.R[w]
            P = R.P
            if not P.has_state:
                continue
            a = r.plan_arrays[w]
            N = P.N
            mean = a["tau_kn"][:, :N].T[None].copy()
            plain = one_run(r, w, R, mean)
            psi, fix, _ = e3.owl_flows(r, w)
            with e3.owl_loop(P, psi, fix):
                loop = one_run(r, w, R, mean)
            e = es[cid]
            row = {"case": cid, "plan": w, "arm": e["arm"], "state": e["record"]["state"],
                   "spec": e["source"], "plain": plain, "owl_loop": loop, "pass": loop["pass"]}
            rows.append(row)
            print(f"{cid:18s} {w:9s} {row['state']} {'PASS' if row['pass'] else 'FAIL'} plain life "
                  f"{plain['lifetime_diff_pct']:+.4f}% max {plain['max_abs_year_diff']:.2f} | loop life "
                  f"{loop['lifetime_diff_pct']:+.4f}% max {loop['max_abs_year_diff']:.2f} fid {loop['fidelity_max_abs']}"
                  f" unexplained {loop['years_over_1_without_flow_gap']}", flush=True)
    no_state = [c for c in mc.full_ok_ids() if not any(mc.rs(c).R[w].P.has_state for w in ("optimized", "base"))]
    zero_ok = all(float(np.abs(mc.rs(c).plan_arrays[w]["st_T_n"]).max()) == 0.0 for c in no_state
                  for w in ("optimized", "base"))
    by = {}
    for row in rows:
        k = f"{row['spec']} {row['arm']}"
        by.setdefault(k, [0, 0])
        by[k][0] += 1
        by[k][1] += bool(row["pass"])
    summ = {
        "plans_with_state_tax": len(rows), "pass": sum(r["pass"] for r in rows),
        "states": sorted({r["state"] for r in rows}),
        "pass_by_spec_arm": {k: f"{v[1]}/{v[0]}" for k, v in sorted(by.items())},
        "fidelity_max_abs_all": max((r["owl_loop"]["fidelity_max_abs"] for r in rows), default=None),
        "owl_loop_lifetime_diff_pct_range": [min((r["owl_loop"]["lifetime_diff_pct"] for r in rows), default=None),
                                             max((r["owl_loop"]["lifetime_diff_pct"] for r in rows), default=None)],
        "owl_loop_max_abs_year_diff_all": max((r["owl_loop"]["max_abs_year_diff"] for r in rows), default=None),
        "plain_lifetime_diff_pct_range": [min((r["plain"]["lifetime_diff_pct"] for r in rows), default=None),
                                          max((r["plain"]["lifetime_diff_pct"] for r in rows), default=None)],
        "plain_max_abs_year_diff_all": max((r["plain"]["max_abs_year_diff"] for r in rows), default=None),
        "cases_without_state_tax": len(no_state), "their_owl_state_tax_all_zero": zero_ok,
    }
    ok = bool(rows) and summ["pass"] == len(rows) and zero_ok
    out = {"check": "full grid: state income tax on the mean path (Owl's married state tax against the replay's)",
           "date_pin": mc.DATE_PIN, "ok": ok,
           "bars": {"fidelity_usd": FID_BAR, "year_usd": YEAR_BAR, "lifetime_pct": LIFE_BAR_PCT, "flow_usd": FLOW_BAR},
           "gate": "fidelity within $0.01; owl_loop run: lifetime within 0.5%, every year over $1 has a flow gap over $1",
           "summary": summ, "failing": [f"{r['case']} {r['plan']}" for r in rows if not r["pass"]], "rows": rows}
    print(summ, "ok:", ok, "->", mc.jdump(out, "full_state_tax.json"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
