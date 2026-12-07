"""Check E7 (married/design.md E): Owl pinned to V0's decisions on its mean path, generalised to two people
(the single check (c), broad/rules/checks/owl_pinned_hsa.py, with w[i, j, n] and myRothX_in[i]).

Cells: the 8 M1 plans (IV-1 r0-r7) x 2 plans, and S2 on 4 records (r0, r2, r5, r7) x 2 plans.
For each: V0 on the plan's own rates (the mean path, the cached setup), then Owl rebuilt from the same
document (rs.core.build at the BASE scenario, the date pinned) on those rates (tau_kn from the plan,
gamma_n = owlplanner.rates.gen_gamma_n, _adjustedParameters False, caseStatus "modified"), every conversion
and every withdrawal V0 made pinned on the holder of the year (h(n): p1 before n_d, i_s from n_d):
- the non-holder's flow is pinned at its own plan value when that is at most $10 (the S2 pre-tax token: Owl
  converts p2's $1 in year 0 on the optimized plan; on the base plan p2 keeps it and draws its RMD, cents a
  year, pinned within 2 cents of Owl's stored value, which is rounded to cents), else at 0;
- the holder gets V0's household flow less the non-holder's pin, so the household totals are V0's.
Only spending and the deposits to taxable are left to Owl. Owl's loop is seeded with V0's own Medicare
premiums (as the single check: _computeNLstuff patched in this process only; Owl recomputes M_n from its own
MAGI after every pass). Owl solves maxSpending twice: bequest floor 0, and floor 99.9% of V0's heirs (the
floor removes Owl's known base-plan degeneracy: with no weight on the bequest it can spend a surplus as tax).
Three solves: (1) loop, bequest floor 0; (2) loop, floor 99.9% of V0's heirs; (3) exact: as (2), with
Owl's exact tax families (withSSTaxability, withLTCG, withNIIT, withSeniorBonus = "optimize": taxable SS, the
LTCG brackets, NIIT and the senior bonus inside the LP, by branch and bound; Medicare stays in the seeded loop).
In loop mode Owl's accepted iterate can be off its own exact formulas at its own flows (the cycle exits of
its self-consistent loop; check E3 measures this on the plans), so a loop solve carries Owl's residual as
well as any replay error; the exact solve carries only the replay's.
Pass: Owl's first-year spending within $25 of the need on the exact solve (singles, loop mode: -$21.12 to
+$23.56), with no conversions before year 0 in the document; the loop solves are reported.
Also reported: myRothX_in before year 0 (the records' past conversions; zero is what the replay's
roth_x_past assumes).
(audit round 1) --probe: the probe setups instead (cases/manifest_probe.json; state income tax, Social
Security and Medicare in year 0, an SR record), both plans each. Output e7_owl_pinned_probe.json.
Under the CPU lock, 4 worker processes. Output: checks/out/e7_owl_pinned.json (e7_owl_pinned_probe.json)
(full grid) --full: every ok M1 record of the full grid (both plans; the task asks for at least 2 per spec), S2 on every
ok BU-4 record and S2 on the first two ok records (by draw) of every other spec. Output full_e7_owl_pinned.json.
usage: python e7_owl_pinned.py [--workers 4] [--probe | --full]
"""

import copy
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import mcommon as mc
import numpy as np

import grid
import grid_married as gm
import rules

V0 = rules.VARIANTS["V0"]
BAR = 25.0
TOKEN = 10.0
S2_RECORDS = ("IV-1_r0", "IV-1_r2", "IV-1_r5", "IV-1_r7")


def _patch_owl():
    from owlplanner import Plan

    if getattr(Plan, "_e7_patched", False):
        return
    orig_wl = Plan._add_withdrawal_limits
    orig_nl = Plan._computeNLstuff

    def _wl(self):
        orig_wl(self)
        pins = getattr(self, "_pin_w", None)
        if pins is not None:
            for (i, j, n), v in pins.items():
                lo, hi = (v, v) if not isinstance(v, tuple) else v
                self.B.setRange(self.vm["w"].idx(i, j, n), float(lo), float(hi))

    def _nl(self, x, includeMedicare, *a, **k):
        orig_nl(self, x, includeMedicare, *a, **k)
        seed = getattr(self, "_seed_M_n", None)
        if x is None and seed is not None:
            self.M_n = np.array(seed, float).copy()

    Plan._add_withdrawal_limits = _wl
    Plan._computeNLstuff = _nl
    Plan._e7_patched = True


def _mid(v):
    return 0.5 * (v[0] + v[1]) if isinstance(v, tuple) else v


def pins_for(a, R, o):
    """Per person conversions (I, N) and withdrawal pins {(i, j, n): v} from V0's household flows."""
    P = R.P
    N = P.N
    I = int(a["N_i"])
    hold = np.zeros(N, int) if P.holder is None else np.asarray(P.holder, int)
    hz = [int(h) for h in a["horizons"]]
    x_rep, w_rep = o["x_n"][0], o["w_n"][0]
    X = np.zeros((I, N))
    W = {}
    for n in range(N):
        h = int(hold[n])
        for i in range(I):
            if i == h or n >= hz[i]:
                continue
            xo = float(a["x_in"][i, n])
            X[i, n] = xo if abs(xo) <= TOKEN else 0.0
            for j in range(4):
                wo = float(a["w_ijn"][i, j, n])
                # Owl stores its solution in cents: the token's RMD withdrawal (cents a year) is pinned
                # within 2 cents of the stored value, so its RMD row (w >= rho b) stays feasible
                W[(i, j, n)] = (0.0 if wo == 0.0 else (max(0.0, wo - 0.02), wo + 0.02)) if abs(wo) <= TOKEN else 0.0
        X[h, n] = x_rep[n] - sum(X[i, n] for i in range(I) if i != h)
        for j in range(4):
            W[(h, j, n)] = w_rep[j, n] - sum(_mid(W.get((i, j, n), 0.0)) for i in range(I) if i != h)
    neg = min([_mid(v) for v in W.values()] + [X.min()])
    return X, W, neg


EXACT = {"withSSTaxability": "optimize", "withLTCG": "optimize", "withNIIT": "optimize",
         "withSeniorBonus": "optimize"}


def owl_solve(rs, a, X, W, seed, bequest, extra=None):
    from analyst_agent.counterfactual import BASE
    from analyst_agent.engines.owl import market
    from owlplanner import rates as owl_rates

    core = rs.core
    plan = core.build(market.owl_library().resolve(BASE))
    n = int(plan.N_n)
    past = np.array(plan.myRothX_in[:, -5:], float).copy()
    tau = np.ascontiguousarray(a["tau_kn"][:, :n])
    plan.tau_kn = tau
    plan.gamma_n = owl_rates.gen_gamma_n(tau)
    plan._adjustedParameters = False
    plan.caseStatus = "modified"
    plan.objective = "maxSpending"
    for i in range(X.shape[0]):
        plan.myRothX_in[i, :n] = X[i]
        plan.rothXfixed_in[i, :n] = True
    plan._pin_w = W
    plan._seed_M_n = seed
    opts = core._spending_options()
    opts["bequest"] = bequest / core.case.unit
    opts.update(extra or {})
    t = time.perf_counter()
    try:
        plan.solve("maxSpending", core._options(**opts))
    except Exception as error:  # noqa: BLE001
        return {"status": f"error: {type(error).__name__}: {error}"[:300], "past_conversions": past.tolist()}
    st = str(plan.caseStatus)
    out = {"status": st, "convergence": str(getattr(plan, "convergenceType", "")), "solve_s": round(time.perf_counter() - t, 1),
           "past_conversions": past.tolist(), "method": str(getattr(plan, "breakpointMethodUsed", ""))}
    if st == "solved":
        out.update(g0=float(plan.g_n[0]), bequest=float(plan.bequest),
                   x_pinned_back=float(np.max(np.abs(plan.x_in[:, :n] - X))),
                   w_pinned_back=float(max([abs(plan.w_ijn[i, j, k] - _mid(v)) for (i, j, k), v in W.items()] or [0.0])))
    return out


def run(job):
    cid, w = job
    grid.pin_date(mc.cases)
    _patch_owl()
    rs = mc.rs(cid)
    a = rs.plan_arrays[w]
    R = rs.R[w]
    N = R.P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    o = rules.replay_v(R, mean, V0, rules.PRIMARY, detail=True)
    heirs = float(o["bequest_real"][0])
    X, W, neg = pins_for(a, R, o)
    hold = np.zeros(N, int) if R.P.holder is None else np.asarray(R.P.holder, int)
    seed = o["med_n"][0]
    row = {"case": cid, "plan": w, "arm": rs.meta.get("arm"), "need": rs.target,
           "replay_success": bool(o["success"][0]), "replay_heirs": mc.r2(heirs),
           "owl_plan_heirs": mc.r2(a["bequest"]), "most_negative_pin": mc.r2(neg, 4),
           "nonholder_pins_nonzero": int(sum(1 for (i, j, n), v in W.items() if _mid(v) != 0.0 and i != hold[n])
                                         + sum(1 for n in range(N) for i in range(X.shape[0])
                                               if i != hold[n] and X[i, n] != 0.0))}
    for tag, floor, extra in (("floor0", 0.0, None), ("floor_heirs", 0.999 * heirs, None),
                              ("exact_floor_heirs", 0.999 * heirs, EXACT)):
        r = owl_solve(rs, a, copy.deepcopy(X), W, seed, floor, extra)
        row[tag] = {k: v for k, v in r.items() if k not in ("g0", "bequest")}
        if "g0" in r:
            row[tag]["owl_g0_minus_need"] = mc.r2(r["g0"] - rs.target)
            row[tag]["owl_bequest"] = mc.r2(r["bequest"])
            row[tag]["heirs_diff_pct"] = mc.r2(100 * (heirs / r["bequest"] - 1), 4) if r["bequest"] else None
    g = row["exact_floor_heirs"].get("owl_g0_minus_need")
    row["past_conversions_zero"] = not np.any(row["floor0"].get("past_conversions", [[0]]))
    row["pass"] = bool(g is not None and abs(g) <= BAR and row["past_conversions_zero"])
    row["loop_pass"] = bool(row["floor_heirs"].get("owl_g0_minus_need") is not None
                            and abs(row["floor_heirs"]["owl_g0_minus_need"]) <= BAR)
    return row


def main(argv):
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
    probe, sfx = mc.probe_flag(argv)
    full = mc.mode_of(argv) == "full"  # (full grid)
    if full:
        import catalog_married as cm

        ok = set(mc.full_ok_ids())
        m1 = [c for c in mc.full_ok_ids(("M1",))]
        s2 = [c for c in mc.full_ok_ids(("S2",)) if c.startswith(cm.FULL_S2_SPEC + "_")]
        for spec in cm.FULL_SPECS:
            if spec != cm.FULL_S2_SPEC:
                s2 += [c for c in (gm.arm(r, "S2") for r in m1 if r.startswith(spec + "_")) if c in ok][:2]
        jobs = [(c, w) for c in m1 + s2 for w in ("optimized", "base")]
    elif probe:
        jobs = [(c, w) for c in mc.probe_ok_ids() for w in ("optimized", "base")]
    else:
        jobs = [(r, w) for r in gm.PILOT_RECORDS for w in ("optimized", "base")]
        jobs += [(gm.arm(r, "S2"), w) for r in S2_RECORDS for w in ("optimized", "base")]
    t0 = time.perf_counter()
    res = {}
    with grid.cpu_lock("married E7 owl pinned"):
        with ProcessPoolExecutor(workers) as ex:
            for row in ex.map(run, jobs):
                res[f"{row['case']} {row['plan']}"] = row
                f0, f1 = row["floor0"], row["floor_heirs"]
                f2 = row["exact_floor_heirs"]
                print(row["case"], row["plan"], "PASS" if row["pass"] else "FAIL", "floor0", f0.get("status"),
                      f0.get("owl_g0_minus_need"), f0.get("heirs_diff_pct"), "| floor", f1.get("status"),
                      f1.get("owl_g0_minus_need"), f1.get("heirs_diff_pct"), f1.get("convergence"), "| exact",
                      f2.get("status"), f2.get("owl_g0_minus_need"), f2.get("heirs_diff_pct"), f2.get("convergence"),
                      f2.get("solve_s"), flush=True)
    rows = list(res.values())
    g1 = [r["floor_heirs"].get("owl_g0_minus_need") for r in rows]
    g0 = [r["floor0"].get("owl_g0_minus_need") for r in rows]
    g2 = [r["exact_floor_heirs"].get("owl_g0_minus_need") for r in rows]
    summ = {"cells": len(rows), "pass": sum(r["pass"] for r in rows),
            "floor_heirs_g0_minus_need_range": [min(v for v in g1 if v is not None), max(v for v in g1 if v is not None)]
            if any(v is not None for v in g1) else None,
            "floor0_g0_minus_need_range": [min(v for v in g0 if v is not None), max(v for v in g0 if v is not None)]
            if any(v is not None for v in g0) else None,
            "exact_floor_heirs_g0_minus_need_range": [min(v for v in g2 if v is not None),
                                                      max(v for v in g2 if v is not None)]
            if any(v is not None for v in g2) else None,
            "loop_floor_heirs_within_bar": sum(r["loop_pass"] for r in rows),
            "not_solved": [f"{k} {t}" for k, r in res.items() for t in ("floor0", "floor_heirs", "exact_floor_heirs")
                           if r[t].get("status") != "solved"],
            "past_conversions_all_zero": all(r["past_conversions_zero"] for r in rows),
            "wall_s": round(time.perf_counter() - t0, 1)}
    ok = summ["pass"] == summ["cells"]
    out = {"check": "E7", "probe": probe, "full_grid": full, "ok": ok, "bar_usd": BAR, "date_pin": mc.DATE_PIN,
           "summary": summ, "failing": [k for k, r in res.items() if not r["pass"]], "cells": res}
    if full:  # (full grid) cells per spec and arm
        by = {}
        for r in rows:
            k = f"{r['case'].split('_r')[0]} {r['arm']}"
            by.setdefault(k, [0, 0])
            by[k][0] += 1
            by[k][1] += bool(r["pass"])
        out["pass_by_spec_arm"] = {k: f"{v[1]}/{v[0]}" for k, v in sorted(by.items())}
    print(summ, "ok:", ok, "->", mc.jdump(out, mc.out_name("e7_owl_pinned", argv)), flush=True)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main(sys.argv[1:])
