"""Independent reference for V7's step 4 (and the fills of V0/V6), per path-year, from the same start-of-year state.
For every year of the hooked replays:
 - steps 1-3 of V7 equal V0's (x, w_base);
 - L recomputed from my own call to pretax_to_target under the start-of-year view;
 - slots rebuilt from the spec; the rule's take must equal my cumulative-clip fill at the rule's E;
 - an exact 70-step bisection of cash(E) = need on [0, Emax] gives the exact year verdict; the rule's year verdict
   (cash < need (1 - 2e-5)) is compared with it (false failures from the fill);
 - V7 == V0 bitwise where L >= r1; V7 == V6 bitwise where L == 0;
 - cash is non-decreasing in E across the slot boundaries (grid incl. boundaries +-1 cent).
"""
import copy
import sys
import time
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/audit")
from acommon import cases, np, rules, setup, write  # noqa

np.seterr(all="ignore")
ORIG = rules.rule_variant
VS = {k: rules.VARIANTS[k] for k in ("V0", "V6", "V7")}
SUCC_TOL = rules.PRIMARY.tol
STATS = {}
ST = {"on": False, "cat": None}


def cum_fill(E, slots):
    cum = np.concatenate([np.zeros((len(E), 1)), np.cumsum(slots, axis=1)[:, :-1]], axis=1)
    return np.clip(E[:, None] - cum, 0.0, slots)


def stat(key):
    return STATS.setdefault(key, {})


def add(d, k, v):
    d[k] = d.get(k, 0) + int(v)


def mx(d, k, v):
    v = float(v)
    if np.isfinite(v):
        d[k] = max(d.get(k, -np.inf), v)


def hooked(Y, s, V, track=False):
    if not ST["on"] or V.name not in VS:
        return ORIG(Y, s, V, track)
    Yc = copy.copy(Y)
    w, x, info = ORIG(Y, s, V, track)
    n, b, need = Y.n, Y.b, Y.need
    tol = np.broadcast_to(Y.tol, need.shape)
    # V0's own step 1-3 + top-up on a copy, with tracking (gives w_base, x, rooms)
    Y0 = copy.copy(Yc)
    w0, x0, i0 = ORIG(Y0, s, VS["V0"], True)
    w_base = w0 - i0["take"]
    rooms = i0["rooms"]
    Emax = rooms.sum(axis=1)
    d = stat(V.name)
    add(d, "py", len(need))
    add(d, "x_differs_from_V0", np.sum(x != x0))
    E_rule = (w - w_base).sum(axis=1)
    take = w - w_base
    add(d, "neg_take", np.sum(np.any(take < -1e-6, axis=1)))
    add(d, "take_over_room", np.sum(np.any(take > rooms + 1e-6, axis=1)))
    if V.name == "V7":
        # my L: P1 from pretax_to_target under the start-of-year view, w after the RMD floor
        Yp = copy.copy(Yc)
        wf = i0["w_share"].copy()
        wf[:, 1] = i0["w1_floor"]
        rmd = np.minimum(Y.P.rho[n] * b[:, 1], b[:, 1])
        with Yp.start_of_year_view():
            P1 = Yp.pretax_to_target(wf, Y.R.O_plan[n] * s, rmd, b[:, 1])
        L = np.maximum(0.0, np.maximum(P1, rmd) - (w_base[:, 1] + x0))
        r1 = rooms[:, 1]
        A = np.minimum(L, r1)
        slots = np.stack([rooms[:, 0], A, rooms[:, 3], rooms[:, 2], r1 - A], axis=1)
        if track:
            mx(d, "L_absdiff_vs_info", np.max(np.abs(info["L"] - L)) if len(L) else 0)
        t5 = cum_fill(E_rule, slots)
        mapped = np.stack([t5[:, 0], t5[:, 1] + t5[:, 4], t5[:, 3], t5[:, 2]], axis=1)
        dev = np.max(np.abs(mapped - take), axis=1)
        add(d, "composition_mismatch_gt_1e-6", np.sum(dev > 1e-6))
        mx(d, "composition_max_absdiff", dev.max())
        ge = L >= r1
        add(d, "py_L_ge_r1", ge.sum())
        add(d, "L_ge_r1_not_bitwise_V0", np.sum(ge & ~(np.all(w == w0, axis=1) & (x == x0))))
        w6, x6, _ = ORIG(copy.copy(Yc), s, VS["V6"], False)
        z = L == 0
        add(d, "py_L_eq_0", z.sum())
        add(d, "L_eq_0_not_bitwise_V6", np.sum(z & ~(np.all(w == w6, axis=1) & (x == x6))))
        # edge categories
        f0 = i0["f0"]
        cats = {"rmd_over_cap": (rmd > 1) & (f0 > rules.TOL), "no_hsa": b[:, 3] <= 0, "year0": np.full(len(L), n == 0),
                "last_year": np.full(len(L), n == Y.P.N - 1), "zero_conv": x0 == 0,
                "plan_edge_pretax": np.full(len(L), Y.R.b_plan[1, n] <= 1.0) & (b[:, 1] > 1),
                "pretax_empty": b[:, 1] <= 1, "slotB_drawn": t5[:, 4] > 1e-6, "slotA_partial": (t5[:, 1] > 1e-6) & (t5[:, 1] < A - 1e-6)}
        for k, m in cats.items():
            add(d, f"cat_{k}", m.sum())
            add(d, f"cat_{k}_with_topup", np.sum(m & (E_rule > 1)))
        # rmd over cap => L == 0
        add(d, "rmd_over_cap_but_L_pos", np.sum(cats["rmd_over_cap"] & (L > 1e-6)))
        order_slots = slots
        alloc_ref = lambda E: (w_base + (lambda t: np.stack([t[:, 0], t[:, 1] + t[:, 4], t[:, 3], t[:, 2]], axis=1))(cum_fill(E, order_slots)))
    else:
        order = V.order
        sl = rooms[:, list(order)]

        def alloc_ref(E):
            t = cum_fill(E, sl)
            out = np.zeros_like(rooms)
            for k, j in enumerate(order):
                out[:, j] = t[:, k]
            return w_base + out
        order_slots = sl
    Yr = copy.copy(Yc)
    cash = lambda E: Yr.cash(alloc_ref(E), x0, 0.0)[0]
    c_rule = Yr.cash(w, x, 0.0)[0]
    # exact bisection
    lo, hi = np.zeros_like(Emax), Emax.copy()
    c_hi = cash(hi)
    c_lo = cash(lo)
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        cm = cash(mid)
        okm = cm >= need
        hi = np.where(okm, mid, hi)
        lo = np.where(okm, lo, mid)
    E_ref = np.where(c_lo >= need, 0.0, np.where(c_hi < need, Emax, hi))
    c_ref = np.where(c_lo >= need, c_lo, np.where(c_hi < need, c_hi, cash(hi)))
    fail_rule = c_rule < need * (1 - SUCC_TOL)
    fail_ref = c_ref < need * (1 - SUCC_TOL)
    add(d, "py_topup", np.sum(E_rule > 1))
    add(d, "fail_rule", fail_rule.sum())
    add(d, "fail_ref", fail_ref.sum())
    add(d, "false_fail_by_fill", np.sum(fail_rule & ~fail_ref))
    add(d, "false_pass_by_fill", np.sum(~fail_rule & fail_ref))
    short_unexh = (c_rule < need - tol) & (E_rule < Emax - 1e-6)
    add(d, "short_unexhausted", short_unexh.sum())
    if short_unexh.any():
        mx(d, "short_unexhausted_max_room_left", (Emax - E_rule)[short_unexh].max())
        mx(d, "short_unexhausted_max_cash_gain_at_Emax", (c_hi - c_rule)[short_unexh].max())
        ratio = (need - c_rule)[short_unexh] / np.maximum(1e-12, (c_hi - c_rule)[short_unexh])
        d["short_unexhausted_min_gap_over_gain"] = min(d.get("short_unexhausted_min_gap_over_gain", np.inf), float(ratio.min()))
    both = fail_rule & fail_ref
    if both.any():
        mx(d, "failing_year_cash_understated_max", (c_ref - c_rule)[both].max())
    funded = ~fail_rule
    if funded.any():
        mx(d, "funded_overshoot_max", (c_rule - need)[funded & (E_rule > 1)].max() if np.any(funded & (E_rule > 1)) else 0)
        mx(d, "funded_under_need_max", (need - c_rule)[funded].max())
    # monotonicity of cash in E across slot boundaries (V7 only, topped-up path-years)
    if V.name == "V7":
        m = E_rule > 1
        if m.any():
            cs = np.cumsum(order_slots, axis=1)
            pts = [cs[:, k] + dd for k in range(order_slots.shape[1]) for dd in (-0.01, 0.0, 0.01)]
            pts += [Emax * f for f in np.linspace(0, 1, 15)]
            G = np.clip(np.stack(pts, axis=1), 0.0, Emax[:, None])
            G.sort(axis=1)
            C = np.stack([cash(G[:, k]) for k in range(G.shape[1])], axis=1)
            dc = np.diff(C, axis=1)[m]
            add(d, "monotone_violations", np.sum(dc < -1e-7))
            mx(d, "monotone_worst_drop", -dc.min())
            dE = np.diff(G, axis=1)[m]
            sl_ = np.where(dE > 0.5, dc / np.where(dE > 0.5, dE, 1), np.nan)
            mx(d, "max_cash_slope", np.nanmax(sl_) if np.isfinite(sl_).any() else 0)
            d["min_cash_slope"] = min(d.get("min_cash_slope", np.inf), float(np.nanmin(sl_)) if np.isfinite(sl_).any() else np.inf)
    return w, x, info


rules.rule_variant = hooked
def main():
    global STATS
    CELLS = [("demo", "optimized", "base", "mc100"), ("demo_maxspend", "base", "lower_returns", "mc100"),
             ("torpedo_single", "optimized", "stress_inflation", "mc100"),
             ("torpedo_maxspend", "optimized", "higher_volatility", "mc100"),
             ("widow72_FL", "optimized", "social_security_cut", "mc100"), ("late_claim_62_70", "base", "stress_early", "mc100"),
             ("IV-4_r4", "optimized", "stress_healthcare", "mc100"), ("BU-1_r0", "optimized", "faster_healthcare_costs", "mc100"),
             ("BU-5_r3", "base", "lower_returns", "mc100"), ("BU-2_r2", "optimized", "tax_cuts_expire_early", "mc100"),
             ("other_inc_single", "optimized", "higher_inflation", "mc100"),
             ("BU-5_r4", "optimized", "base", "s1001x1000"), ("demo_ns58", "optimized", "resampled_history", "s1001x1000"),
             ("BU-3_r4", "base", "stress_inflation", "s1001x1000")]
    t0 = time.perf_counter()
    for cid, plan, scen, bank in CELLS:
        rs = setup(cid)
        rates, R, _ = cases.scenario_inputs(rs, scen, bank)
        Rp = R[plan]
        k, subset, early, infl = rules.stress_sets(rates)
        for vn in ("V0", "V6", "V7"):
            V = VS[vn]
            ST["on"] = True
            C = rules.Counters(len(rates), Rp.P.N)
            main = rules.replay_v(Rp, rates, V, rules.PRIMARY, C=C)
            rules.replay_v(rules.with_medical_shock(Rp, rules.HEALTHCARE_SHOCK), subset, V, rules.PRIMARY,
                           C=rules.Counters(len(subset), Rp.P.N))
            ST["on"] = False
            # the hook must not change anything: compare with a stored cell's per-path success / min ratio
            import json
            st = json.load(open(f"/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/raw/replay/{cid}/{plan}__{scen}__{bank}__{vn}.json"))
            same = (np.array_equal(main["success"].astype(int), np.array(st["per_path"]["success"])) and
                    np.array_equal(np.round(main["min_ratio"], 6), np.array(st["per_path"]["min_spend_ratio"])))
            add(stat(vn), "cells_hooked_equal_stored", same)
            add(stat(vn), "cells", 1)
        print(cid, plan, scen, bank, round(time.perf_counter() - t0), {k: {kk: vv for kk, vv in v.items() if kk in ("py", "false_fail_by_fill", "short_unexhausted", "composition_mismatch_gt_1e-6", "monotone_violations", "L_ge_r1_not_bitwise_V0", "L_eq_0_not_bitwise_V6", "cells_hooked_equal_stored")} for k, v in STATS.items()}, flush=True)
    print(write("a2_reference.json", {"cells": CELLS, "stats": STATS, "wall_s": time.perf_counter() - t0}))
    for k, v in STATS.items():
        print(k, v)


if __name__ == "__main__":
    main()
