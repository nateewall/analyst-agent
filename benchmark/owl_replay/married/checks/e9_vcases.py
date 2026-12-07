"""Check E9 (married/design.md E): Tier 2 (rules/rules2.py) on the vcases couples.

Setups: the Tier 2 setup cache (cases2.load_run_setup2; no solve). Six couples (couple_doc, tests_couple, couple50,
big_ira_couple, modest_couple, age_gap_couple) and their spouse-reversed versions (<case>@rev, solved by Owl on
their own). pension_couple is refused (a pension) and has no cell.

1. Mean path (E3's bars, checks/e3_meanpath.py): V0 on each plan's own rates (the cached tau_kn), both plans, all
   12 setups. Bars: the need funded every year; conversions within $20 a year and 0.01% in total; heirs within
   0.55% of Owl's plan; the household balance at the start of n_d within 0.01% of Owl's survivor balance
   b_ijn[i_s, :, n_d] (Owl's deceased row empty at n_d); one death_transfer, in year n_d - 1, when Owl's deceased
   still holds money at the start of n_d - 1 (none when Owl's plan has emptied those accounts earlier, as on
   four of the six optimized plans: the replay then moves cents, under the $1 event floor). As in E3, two runs:
   plain (the exact formulas, rules2.year_taxes2) and owl_loop (year_taxes2 with Owl's own loop values where its
   accepted iterate is off the exact formula at its own flows: taxable SS Psi_n SS_n, LTCG U_n and NIIT J_n; a
   check-local patch, nothing on disk changes). Gate: owl_loop meets every bar; every plain miss starts at or
   after a loop-residual year; counters on and off give the same replay. Reported per person: the conversion
   gap per year and the balance gap against Owl's per-person rows (Tier 2 replays each spouse's own shares).
2. roth_early_blocked on mc100, base scenario, V0, both plans (couple_doc, age_gap_couple and their reversed
   versions): path-years, paths, dollars, and the binding part; at the need and at 1.3 x the need.
3. Spouse-order test: each couple against its reversed version on mc100, base scenario: V0 and VM3 on both plans,
   VM2 (and VM2r) on the optimized plan. A path agrees when success is the same and heirs differ by at most the band.
   Two bands (Tier 2 audit round 1): 1e-3 x max(heirs, need), the gate's band, an analysis choice (heirs of $1M+
   against a $90k need); and 1e-3 x need, the tie band of design D.2 and E8, reported next to it. Pass: at least 99%
   of paths agree, every couple, plan and variant (pass under each band reported). The plans themselves are
   compared too (bequest, per-person conversions and withdrawals mirrored).
   What the test can show (Tier 2 audit round 1): Owl's reversed solves come back as mirror images of the originals
   (per-person conversions mirrored to the cent on 4 of 6 optimized plans, within $6.31 on all; the base plans
   exactly), every couple's eta is 0.5 and rules2 is symmetric in the person index (pro rata splits; VM3's order
   from birth dates). So the test covers code symmetry and Owl's withdrawal split (up to $1,325 a year apart) only,
   not robustness to a different conversion split; checks/e9_split_probe.py probes that.
Under the CPU lock. Output: checks/out/e9_vcases.json
"""

import inspect
import time

import mcommon as mc
import numpy as np

import grid
import cases
import cases2
import rules2

np.seterr(all="ignore")
V0 = rules2.VARIANTS2["V0"]
CONV_YEAR_BAR = 20.0
CONV_TOTAL_BAR_PCT = 0.01
HEIRS_BAR_PCT = 0.55
ND_BAL_BAR_PCT = 0.01
RESID_MIN = 1.0
AGREE_MIN = 0.99
TIE = 1e-3
COUPLES = cases2.TIER2_CASES
BLOCK_CASES = ("couple_doc", "age_gap_couple")

_ORIG = rules2.year_taxes2


def _patched():
    src = inspect.getsource(_ORIG)
    line = "    O = non_ss + taxable_ss\n"
    assert src.count(line) == 1
    src = src.replace(line, "    taxable_ss = _PSI_HOOK(n, ss, taxable_ss)\n" + line)
    for start, hook in (("    ltcg = ", "    ltcg = _LTCG_HOOK(n, g, ltcg)\n"), ("    niit = ", "    niit = _NIIT_HOOK(n, g, niit)\n")):
        assert src.count(start) == 1
        i = src.index(start)
        j = src.index("\n", i) + 1
        src = src[:j] + hook + src[j:]
    ns = dict(rules2.__dict__)
    exec(compile(src, "<e9 owl_loop year_taxes2>", "exec"), ns)  # noqa: S102  (check-local)
    for k in ("_PSI_HOOK", "_LTCG_HOOK", "_NIIT_HOOK"):
        ns[k] = lambda n, a, t: t
    return ns


_NS = _patched()


class owl_loop:
    """While active, rules2.year_taxes2 charges Owl's loop values (E3's owl_loop for Tier 2)."""

    def __init__(self, P, psi, fix):
        self.P, self.psi, self.fix = P, psi, fix

    def __enter__(self):
        gp = self.P.gamma_plan
        psi, U, J = self.psi, self.fix["U"], self.fix["J"]
        _NS["_PSI_HOOK"] = lambda n, ss, t: np.where(ss > 0, psi[n] * ss, t)
        _NS["_LTCG_HOOK"] = lambda n, g, t: U[n] * g / gp[n] if n in U else t
        _NS["_NIIT_HOOK"] = lambda n, g, t: J[n] * g / gp[n] if n in J else t
        rules2.year_taxes2 = _NS["year_taxes2"]

    def __exit__(self, *a):
        rules2.year_taxes2 = _ORIG


def _taxes_at_owl_flows(a, P, n, fn):
    N = P.N
    I = int(P.I)
    tau = a["tau_kn"][:, :N].T
    gam = P.gamma_plan
    fak = np.array([[float(P.alpha[i, 0, 1:, n] @ np.maximum(0, tau[n, 1:])) for i in range(I)]])
    cgr = max(0.0, (tau[n - 1, 0] if n > 0 else tau[N - 1, 0]) - P.mu)
    w = a["w_ijn"][:, :, n]
    magi2 = np.array([a["MAGI_n"][n - 2] if n >= 2 else 0.0])
    return fn(P, n, np.array([gam[n]]), gam[None, :], fak, np.array([cgr]), a["b_ijn"][:, 0, n][None, :],
              w[:, 0][None, :], w[:, 1][None, :], a["x_in"][:, n][None, :], a["d_in"][:, n][None, :], magi2)


def owl_flows(a, P):
    """E3's owl_flows with year_taxes2 at Owl's own per-person flows."""
    N = P.N
    gam = P.gamma_plan
    psi = np.zeros(N)
    rows = []
    for n in range(N):
        T, magi, parts = _taxes_at_owl_flows(a, P, n, _ORIG)
        O_ws = float(magi[0] - parts[6][0])
        tss_ws = float(parts[7][0])
        O_owl = float(a["G_n"][n] + a["e_n"][n])
        ss = float(P.zeta[n] * gam[n])
        psi[n] = (tss_ws + (O_owl - O_ws)) / ss if ss > 0 else 0.0
        if abs(O_owl - O_ws) > RESID_MIN:
            rows.append({"n": n, "kind": "psi", "owl_minus_exact": mc.r2(O_owl - O_ws), "ss": mc.r2(ss),
                         "conversion_owl": mc.r2(a["x_in"][:, n].sum())})
    fix = {"U": {}, "J": {}}
    with owl_loop(P, psi, fix):
        for n in range(N):
            T, magi, parts = _taxes_at_owl_flows(a, P, n, rules2.year_taxes2)
            for kind, key, v in (("ltcg", "U", parts[1]), ("niit", "J", parts[2]), ("medicare", "M", parts[5])):
                d = float(a[f"{key}_n"][n] - np.ravel(v)[0])
                if abs(d) > RESID_MIN:
                    rows.append({"n": n, "kind": kind, "owl_minus_exact": mc.r2(d)})
                    if key in fix:
                        fix[key][n] = float(a[f"{key}_n"][n])
    rows.sort(key=lambda t: (t["n"], t["kind"]))
    return psi, fix, rows


def metrics(a, R, o, C):
    P = R.P
    N = P.N
    I = int(P.I)
    x_rule, x_owl = o["x_n"][0], a["x_in"][:, :N].sum(0)
    w_rule, w_owl = o["w_n"][0], a["w_ijn"][:, :, :N].sum(0)
    d_rule, d_owl = o["d_n"][0], a["d_in"][:, :N].sum(0)
    b_rule, b_owl = o["bal_n"][0].sum(0), a["b_ijn"].sum(axis=(0, 1))
    heirs_rule, heirs_owl = float(o["bequest_real"][0]), float(a["bequest"])
    cx = float(x_owl.sum())
    xerr = np.abs(x_rule - x_owl)
    berr = np.abs(b_rule - b_owl) / np.maximum(b_owl, 1.0) * 100
    first = [n for n in range(N) if xerr[n] > CONV_YEAR_BAR or berr[n] > ND_BAL_BAR_PCT]
    xp_err = np.abs(o["x_in_n"][0] - a["x_in"][:, :N])
    bp_rule = o["bal_in_n"][0].sum(1)  # (I, N+1)
    bp_owl = a["b_ijn"].sum(1)
    bp_err = np.abs(bp_rule - bp_owl) / np.maximum(b_owl[None, :], 1.0) * 100
    m = {
        "success_at_need": bool(o["success"][0]),
        "min_spend_ratio": float(o["min_ratio"][0]),
        "conv_total_rule": mc.r2(x_rule.sum()),
        "conv_total_owl": mc.r2(cx),
        "conv_total_err_pct": mc.r2(100 * (x_rule.sum() / cx - 1), 5) if cx > 0 else 0.0,
        "conv_max_abs_year_err": mc.r2(xerr.max(), 4),
        "conv_max_err_year": int(np.argmax(xerr)),
        "withdrawal_max_abs_year_err": {acc: mc.r2(np.max(np.abs(w_rule[j] - w_owl[j]))) for j, acc in
                                        enumerate(rules2.ACCT)},
        "deposit_max_abs_year_err": mc.r2(np.max(np.abs(d_rule - d_owl))),
        "heirs_rule": mc.r2(heirs_rule),
        "heirs_owl_plan": mc.r2(heirs_owl),
        "heirs_err_pct": mc.r2(100 * (heirs_rule / heirs_owl - 1), 4),
        "first_divergence_year": first[0] if first else None,
        "per_person": {
            "conv_max_abs_year_err": [mc.r2(xp_err[i].max(), 4) for i in range(I)],
            "conv_total_rule": [mc.r2(o["x_in_n"][0, i].sum()) for i in range(I)],
            "conv_total_owl": [mc.r2(a["x_in"][i, :N].sum()) for i in range(I)],
            "balance_max_err_pct_of_household": [mc.r2(bp_err[i].max(), 5) for i in range(I)],
        },
    }
    gates = {"funded": m["success_at_need"],
             "conv_year": m["conv_max_abs_year_err"] <= CONV_YEAR_BAR,
             "conv_total": abs(m["conv_total_err_pct"]) <= CONV_TOTAL_BAR_PCT,
             "heirs": abs(m["heirs_err_pct"]) <= HEIRS_BAR_PCT}
    nd, i_s, i_d = int(P.n_d), int(P.i_s), int(P.i_d)
    if nd < N:
        bal = o["bal_n"][0, :, nd]
        owl_s = a["b_ijn"][i_s, :, nd]
        e = C.ev["death_transfer"]
        m["survivor"] = {
            "n_d": nd, "i_s": i_s, "i_d": i_d,
            "household_balance_at_nd": mc.r2(bal.sum()), "owl_survivor_balance_at_nd": mc.r2(owl_s.sum()),
            "balance_err_pct": mc.r2(100 * (bal.sum() / owl_s.sum() - 1), 5),
            "by_account_err": [mc.r2(v) for v in bal - owl_s],
            "owl_deceased_row_at_nd": mc.r2(a["b_ijn"][i_d, :, nd].sum()),
            "replay_deceased_at_nd": mc.r2(o["bal_in_n"][0, i_d, :, nd].sum()),
            "moved_at_nd": mc.r2(o["moved_at_nd"][0].sum()),
            "death_transfer_events": int(e["py"]),
            "death_transfer_year": int(np.flatnonzero(e["by_year"])[0]) if e["py"] else None,
        }
        s = m["survivor"]
        held = float(a["b_ijn"][i_d, :, nd - 1].sum())
        s["owl_deceased_start_of_nd_minus_1"] = mc.r2(held)
        gates["nd_balance"] = abs(s["balance_err_pct"]) <= ND_BAL_BAR_PCT and s["owl_deceased_row_at_nd"] == 0.0
        # one transfer in n_d - 1 when the plan's deceased still holds money that year; none when Owl's plan has
        # already emptied the deceased's accounts (the replay then moves cents of rounding, under the $1 EPS)
        gates["one_death_transfer"] = ((s["death_transfer_events"] == 1 and s["death_transfer_year"] == nd - 1)
                                       if held > rules2.EPS else
                                       (s["death_transfer_events"] == 0 and s["moved_at_nd"] < rules2.EPS))
    m["gates"] = gates
    m["pass"] = all(gates.values())
    return m


def replay(R, mean):
    o = rules2.replay_v2(R, mean, V0, detail=True)
    C = rules2.Counters2(1, R.P.N)
    o2 = rules2.replay_v2(R, mean, V0, C=C)
    same = bool(np.array_equal(o["bequest_real"], o2["bequest_real"]) and np.array_equal(o["success"], o2["success"]))
    return o, C, same


def mean_path(cid, w):
    rs = cases2.load_run_setup2(cid)
    a = rs.plan_arrays[w]
    R = rs.R[w]
    N = R.P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    psi, fix, resid = owl_flows(a, R.P)
    o, C, same = replay(R, mean)
    plain = metrics(a, R, o, C)
    plain["counters_on_off_identical"] = same
    plain["events_on_mean_path"] = {k: {"path_years": v["path_years"], "usd_real": v["usd_real"]}
                                    for k, v in C.summary(V0)["events"].items() if v["path_years"]}
    with owl_loop(R.P, psi, fix):
        o2, C2, _ = replay(R, mean)
    aligned = metrics(a, R, o2, C2)
    first_resid = resid[0]["n"] if resid else None
    explained = plain["pass"] or (first_resid is not None and plain["first_divergence_year"] is not None
                                  and plain["first_divergence_year"] >= first_resid)
    row = {"convergence": a.get("convergence"), "plain": plain, "owl_loop": aligned, "loop_residual_years": resid,
           "first_loop_residual_year": first_resid, "plain_miss_explained_by_owl_loop": bool(explained)}
    row["conversion_gap_by_year"] = {int(n): mc.r2(o["x_n"][0, n] - a["x_in"][:, n].sum()) for n in range(N)
                                     if abs(o["x_n"][0, n] - a["x_in"][:, n].sum()) > 1.0}
    row["pass"] = bool(aligned["pass"] and explained and same)
    return row


def blocked_counts(cid, w, mult):
    rs = cases2.load_run_setup2(cid)
    rates, R, _ = cases.scenario_inputs(rs, "base", grid.BANK_SMALL)
    R = R[w]
    C = rules2.Counters2(len(rates), R.P.N)
    o = rules2.replay_v2(R, rates, V0, need_real=mult * R.P.need_real, C=C)
    ev = C.summary(V0)["events"]
    out = {"success": float(o["success"].mean())}
    for k in ("roth_early_blocked", "roth_early_blocked_binding"):
        out[k] = {"path_years": ev[k]["path_years"], "paths": ev[k]["paths"], "usd_real": ev[k]["usd_real"],
                  "years": [int(n) for n in np.flatnonzero(ev[k]["by_year"])]}
    out["blocked_years_by_person"] = {f"p{i + 1}": [n for n in range(R.P.N) if i in rules2.roth_blocked_persons(R.P, n)]
                                      for i in range(2)}
    out["roth_start_by_person"] = R.P.b0[:, 2].tolist()
    return out


def spouse_order(cid):
    a_rs, b_rs = cases2.load_run_setup2(cid), cases2.load_run_setup2(cid + cases2.REV)
    ra, Ra, _ = cases.scenario_inputs(a_rs, "base", grid.BANK_SMALL)
    rb_, Rb, _ = cases.scenario_inputs(b_rs, "base", grid.BANK_SMALL)
    assert np.array_equal(ra, rb_), "the same paths"
    out = {}
    for w in ("optimized", "base"):
        pa, pb = a_rs.plan_arrays[w], b_rs.plan_arrays[w]
        N = int(pa["N_n"])
        plan = {"bequest_case": float(pa["bequest"]), "bequest_rev": float(pb["bequest"]),
                "bequest_rel_diff": float(abs(pa["bequest"] - pb["bequest"]) / max(abs(pa["bequest"]), 1.0)),
                "conv_by_person_case": [float(v) for v in np.asarray(pa["x_in"])[:, :N].sum(1)],
                "conv_by_person_rev_mirrored": [float(v) for v in np.asarray(pb["x_in"])[::-1, :N].sum(1)],
                "conv_mirror_max_year_diff": float(np.abs(np.asarray(pa["x_in"])[:, :N]
                                                          - np.asarray(pb["x_in"])[::-1, :N]).max()),
                "withdrawal_mirror_max_year_diff": float(np.abs(np.asarray(pa["w_ijn"])[:, :, :N]
                                                                - np.asarray(pb["w_ijn"])[::-1, :, :N]).max())}
        out[f"{w} plan"] = plan
        for v in ("V0", "VM3", "VM2", "VM2r"):
            V = rules2.VARIANTS2[v]
            if V.optimized_only and w != "optimized":
                continue
            oa = rules2.replay_v2(Ra[w], ra, V)
            ob = rules2.replay_v2(Rb[w], ra, V)
            need = float(Ra[w].P.need_real)
            ha, hb = oa["bequest_real"], ob["bequest_real"]
            tol = TIE * np.maximum(np.maximum(np.abs(ha), np.abs(hb)), need)
            same = oa["success"] == ob["success"]
            agree = same & (np.abs(ha - hb) <= tol)
            agree_need = same & (np.abs(ha - hb) <= TIE * need)
            out[f"{w} {v}"] = {"agree_share": float(agree.mean()), "agree_share_need_band": float(agree_need.mean()),
                               "success_case": float(oa["success"].mean()),
                               "success_rev": float(ob["success"].mean()),
                               "success_disagree": int(np.sum(oa["success"] != ob["success"])),
                               "heirs_max_abs_diff": float(np.max(np.abs(ha - hb))),
                               "heirs_max_rel_diff": float(np.max(np.abs(ha - hb) / np.maximum(np.maximum(np.abs(ha), np.abs(hb)), need))),
                               "heirs_median_case": float(np.median(ha)), "heirs_median_rev": float(np.median(hb)),
                               "pass": bool(agree.mean() >= AGREE_MIN),
                               "pass_need_band": bool(agree_need.mean() >= AGREE_MIN)}
    return out


def main():
    t0 = time.perf_counter()
    res = {"mean_path": {}, "roth_early_blocked": {}, "spouse_order": {}}
    with grid.cpu_lock("married E9 Tier 2"):
        for cid in cases2.all_cases():
            for w in ("optimized", "base"):
                row = mean_path(cid, w)
                res["mean_path"][f"{cid} {w}"] = row
                p, q = row["plain"], row["owl_loop"]
                print(f"{cid:22s} {w:9s} {'PASS' if row['pass'] else 'FAIL'} plain {'ok ' if p['pass'] else 'MISS'}"
                      f" conv {p['conv_max_abs_year_err']:9.2f} heirs {p['heirs_err_pct']:8.4f}% nd "
                      f"{p.get('survivor', {}).get('balance_err_pct')} | owl_loop conv {q['conv_max_abs_year_err']:7.2f} "
                      f"heirs {q['heirs_err_pct']:8.4f}% nd {q.get('survivor', {}).get('balance_err_pct')} | "
                      f"pp conv {q['per_person']['conv_max_abs_year_err']} | resid {len(row['loop_residual_years'])} "
                      f"{row['convergence']}", flush=True)
        for cid in BLOCK_CASES + tuple(c + cases2.REV for c in BLOCK_CASES):
            for w in ("optimized", "base"):
                for mult in (1.0, 1.3):
                    res["roth_early_blocked"][f"{cid} {w} need x{mult}"] = r = blocked_counts(cid, w, mult)
                    print(cid, w, mult, "success", r["success"], "blocked", r["roth_early_blocked"]["path_years"],
                          "binding", r["roth_early_blocked_binding"]["path_years"], flush=True)
        for cid in COUPLES:
            res["spouse_order"][cid] = so = spouse_order(cid)
            for k, v in so.items():
                if "agree_share" in v:
                    print(cid, k, "agree", v["agree_share"], "succ", v["success_case"], v["success_rev"],
                          "heirs max rel", round(v["heirs_max_rel_diff"], 6), flush=True)
    mp = res["mean_path"]
    so_rows = [v for c in res["spouse_order"].values() for k, v in c.items() if "agree_share" in v]
    summ = {
        "mean_path_cells": len(mp), "mean_path_pass": sum(r["pass"] for r in mp.values()),
        "plain_meets_bars": sum(r["plain"]["pass"] for r in mp.values()),
        "owl_loop_meets_bars": sum(r["owl_loop"]["pass"] for r in mp.values()),
        "owl_loop_worst": {
            "conv_max_abs_year_err": max(r["owl_loop"]["conv_max_abs_year_err"] for r in mp.values()),
            "conv_total_err_pct_abs": max(abs(r["owl_loop"]["conv_total_err_pct"]) for r in mp.values()),
            "heirs_err_pct_abs": max(abs(r["owl_loop"]["heirs_err_pct"]) for r in mp.values()),
            "nd_balance_err_pct_abs": max(abs(r["owl_loop"]["survivor"]["balance_err_pct"]) for r in mp.values()
                                          if "survivor" in r["owl_loop"]),
            "per_person_conv_max_abs_year_err": max(max(r["owl_loop"]["per_person"]["conv_max_abs_year_err"])
                                                    for r in mp.values())},
        "plain_worst": {
            "conv_max_abs_year_err": max(r["plain"]["conv_max_abs_year_err"] for r in mp.values()),
            "heirs_err_pct_abs": max(abs(r["plain"]["heirs_err_pct"]) for r in mp.values())},
        "spouse_order_tests": len(so_rows), "spouse_order_pass": sum(v["pass"] for v in so_rows),
        "spouse_order_min_agree": min(v["agree_share"] for v in so_rows),
        "spouse_order_pass_need_band": sum(v["pass_need_band"] for v in so_rows),
        "spouse_order_min_agree_need_band": min(v["agree_share_need_band"] for v in so_rows),
        "spouse_order_conv_mirror_max_year_diff": max(d[k]["conv_mirror_max_year_diff"] for d in res["spouse_order"].values()
                                                      for k in d if k.endswith(" plan")),
        "spouse_order_withdrawal_mirror_max_year_diff": max(d[k]["withdrawal_mirror_max_year_diff"]
                                                            for d in res["spouse_order"].values() for k in d
                                                            if k.endswith(" plan")),
        "wall_s": round(time.perf_counter() - t0, 1),
    }
    ok = summ["mean_path_pass"] == summ["mean_path_cells"] and summ["spouse_order_pass"] == summ["spouse_order_tests"]
    out = {"check": "E9", "ok": ok, "date_pin": mc.DATE_PIN, "tier2_rev": rules2.TIER2_REV,
           "bars": {"conv_year_usd": CONV_YEAR_BAR, "conv_total_pct": CONV_TOTAL_BAR_PCT, "heirs_pct": HEIRS_BAR_PCT,
                    "nd_balance_pct": ND_BAL_BAR_PCT, "spouse_order_agree_min": AGREE_MIN, "tie_band": TIE,
                    "spouse_order_heirs_band": "1e-3 x max(heirs, need): an analysis choice (the gate); the design's "
                                               "tie band 1e-3 x need is reported as *_need_band"},
           "spouse_order_scope": ("code symmetry and Owl's withdrawal split only: the reversed plans mirror the "
                                  "per-person conversions, eta is 0.5 for every couple and rules2 is symmetric in "
                                  "the person index; the conversion split is probed by e9_split_probe.py"),
           "refused": {"pension_couple": cases2.REFUSED["pension_couple"]},
           "summary": summ, "failing_mean_path": [k for k, r in mp.items() if not r["pass"]],
           "failing_spouse_order": [f"{c} {k}" for c, d in res["spouse_order"].items() for k, v in d.items()
                                    if "agree_share" in v and not v["pass"]],
           "failing_spouse_order_need_band": [f"{c} {k}: {v['agree_share_need_band']:.2f}"
                                              for c, d in res["spouse_order"].items() for k, v in d.items()
                                              if "agree_share" in v and not v["pass_need_band"]],
           **res}
    print(summ, "ok:", ok, "->", mc.jdump(out, "e9_vcases.json"), flush=True)


if __name__ == "__main__":
    main()
