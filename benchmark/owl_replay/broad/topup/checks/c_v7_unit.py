"""Check (c): V7 unit checks, per path-year, with detail and tracking on, on 17 cells (IV-4, BU-3, BU-5_r0,
BU-5_r6, vcases with conversions, stress scenarios, one 1,000-path cell).

A hook around rules.rule_variant records each V7 year and, from the same start-of-year state (the same Year
object), also runs V0's year and V7's year on a copy whose realised yields are perturbed. The hook only reads;
the hooked replay is compared with a plain V7 replay (no hook, no counters) to show it changed nothing.
Assertions, per path-year:
 (i)   cash: a year whose top-up is not exhausted pays the need within the fill tolerance (Year.tol);
       every failing year has the top-up exhausted. "Exhausted" is E >= Emax - 1e-6, or a room left (Emax - E)
       smaller than the gap (need - cash), which no withdrawal could close: the shared fill (Year.fill, unchanged
       from V0) can stop a few cents short of Emax on a failing year when its 16 iterations run out. Those
       near-exhausted years are counted for V7 and for V0 on the same cells. Also reports the top-up overshoot.
 (ii)  Roth is drawn only when taxable room, slot A and the capped HSA room are used up (exactly).
 (iii) slot B (pre-tax above the cap) is drawn only when Roth and the capped HSA room (and taxable, A) are used up.
 (iv)  where L >= r1, V7's (w, x) equal V0's from the same start-of-year state, bit for bit.
 (v)   no NaN; no account drawn below zero (before the end-of-year clamp); the RMD is met.
 (vi)  L, slot A, slot B and the step-3 decisions are bit-identical when the realised taxable yield (every year)
       and the year-0 capital-gain rate are perturbed (L comes from step 3's start-of-year view); the top-up's E
       does move (it pays the year's actual bill).
Also checks the slot construction (A = min(L, r1), B = r1 - A, the other slots = the account rooms) and that
w - w_base maps back from the five slot takes.
Writes out/c_v7_unit.json. usage: flock <lock> python c_v7_unit.py
"""
import sys
import time

sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/checks")
from tchk_common import cases, np, rules, setup, write_json  # noqa: E402

V0, V7 = rules.VARIANTS["V0"], rules.VARIANTS["V7"]
ORIG = rules.rule_variant
STATE = {"rec": None, "rng": None}
CELLS = [
    ("IV-4_r0", "optimized", "base", "mc100"), ("IV-4_r3", "optimized", "stress_early", "mc100"),
    ("IV-4_r5", "base", "higher_volatility", "mc100"),
    ("BU-3_r0", "optimized", "base", "mc100"), ("BU-3_r2", "base", "stress_inflation", "mc100"),
    ("BU-5_r0", "optimized", "base", "mc100"), ("BU-5_r0", "optimized", "stress_healthcare", "mc100"),
    ("BU-5_r6", "optimized", "base", "mc100"), ("BU-5_r6", "base", "stress_early", "mc100"),
    ("demo", "optimized", "base", "mc100"), ("demo", "optimized", "stress_early", "mc100"),
    ("torpedo_single", "optimized", "stress_inflation", "mc100"),
    ("widow72_FL", "optimized", "social_security_cut", "mc100"),
    ("BU-1_r0", "optimized", "tax_cuts_expire_early", "mc100"), ("BU-2_r0", "base", "lower_returns", "mc100"),
    ("late_claim_62_70", "optimized", "stress_healthcare", "mc100"),
    ("BU-5_r6", "optimized", "base", "s1001x1000"),
]
EPS = rules.EPS


def hooked(Y, s, V, track=False):
    w, x, info = ORIG(Y, s, V, track)
    rec = STATE["rec"]
    if "v0count" in STATE and V.name == "V0" and track:  # V0's near-exhausted short years, for comparison
        c0 = Y.cash(w, x, 0.0)[0]
        left_room = info["rooms"].sum(axis=1) - info["E"]
        tol = np.broadcast_to(Y.tol, Y.need.shape)
        STATE["v0count"] += int(np.sum((left_room > 1e-6) & (c0 < Y.need - tol) & (left_room < Y.need - c0 - tol)))
        return w, x, info
    if rec is None or V.name != "V7":
        return w, x, info
    n = Y.n
    wv0, xv0, _ = ORIG(Y, s, V0, False)  # (iv) V0 from the same start-of-year state
    rng = STATE["rng"]
    fak2 = Y.fak * rng.uniform(0.2, 3.0, Y.fak.shape) + rng.uniform(0.0, 0.03, Y.fak.shape)
    cgr2 = Y.cgr + rng.uniform(0.0, 0.3, Y.cgr.shape) if n == 0 else Y.cgr
    Y2 = rules.Year(Y.R, n, Y.g, Y.gamma, fak2, cgr2, Y.b, Y.need, Y.magi2)
    Y2.tol = Y.tol
    _, _, info2 = ORIG(Y2, s, V, True)  # (vi)
    c0 = Y.cash(w, x, 0.0)[0]
    rec.append({"n": n, "b": Y.b.copy(), "need": Y.need.copy(), "tol": np.broadcast_to(Y.tol, Y.need.shape).copy(),
                "rho": float(Y.P.rho[n]), "w": w.copy(), "x": x.copy(), "wv0": wv0, "xv0": xv0, "c0": c0,
                "E": info["E"], "take": info["take"], "rooms": info["rooms"], "L": info["L"], "slots": info["slots"],
                "e5": info["e5"], "cut": info["cut"], "wcut": info["wcut"],
                "L2": info2["L"], "slots2": info2["slots"], "rooms2": info2["rooms"], "E2": info2["E"],
                "cut2": info2["cut"], "wcut2": info2["wcut"]})
    return w, x, info


rules.rule_variant = hooked


def run_cell(cid, plan, scen, bank, seed):
    rs = setup(cid)
    rates, R, _ = cases.scenario_inputs(rs, scen, bank)
    Rp = R[plan]
    N = Rp.P.N
    STATE["rec"], STATE["rng"] = [], np.random.default_rng(seed)
    C = rules.Counters(len(rates), N)
    out = rules.replay_v(Rp, rates, V7, rules.PRIMARY, detail=True, C=C)
    rec = STATE["rec"]
    STATE["rec"] = None
    plain = rules.replay_v(Rp, rates, V7, rules.PRIMARY, detail=True)  # no hook record, no counters
    undisturbed = all(np.array_equal(plain[k], out[k], equal_nan=True) for k in plain if k != "tax_evals")
    assert len(rec) == N
    S = rules.PRIMARY
    r = {"case": cid, "plan": plan, "scenario": scen, "bank": bank, "paths": len(rates), "years": N,
         "path_years": len(rates) * N, "hook_did_not_change_replay": bool(undisturbed)}
    cnt = {k: 0 for k in ("i_unexhausted_short", "i_fail_not_exhausted", "ii_roth_before_used_up",
                          "iii_slotB_before_used_up", "iv_L_ge_r1_mismatch", "v_nan", "v_negative", "v_rmd_unmet",
                          "vi_L_moved", "vi_slots_moved", "vi_step3_moved", "slot_build", "slot_map",
                          "detail_mismatch")}
    info = {"py_L_ge_r1": 0, "py_L_lt_r1": 0, "py_L_lt_r1_and_differs_from_v0": 0, "py_roth_drawn": 0,
            "py_slotB_drawn": 0, "py_failing": 0, "py_topup": 0, "py_E_moved_by_perturbation": 0,
            "max_overshoot_usd": 0.0, "max_funded_gap_usd": 0.0, "py_near_exhausted_short": 0,
            "max_room_left_near_exhausted_usd": 0.0, "v0_py_near_exhausted_short": 0}
    fail_year = (out["spend_real"] * out["gamma"][:, :N]) < 0  # placeholder shape
    for t in rec:
        n = t["n"]
        b, w, x, E, sl, e5, rooms, L = t["b"], t["w"], t["x"], t["E"], t["slots"], t["e5"], t["rooms"], t["L"]
        need, tol, c0 = t["need"], t["tol"], t["c0"]
        g = out["gamma"][:, n]
        spend = out["spend_real"][:, n] * g
        failing = spend < need * (1 - S.tol)
        fail_year[:, n] = failing
        Emax = rooms.sum(axis=1)
        left_room = Emax - E
        strict = E >= Emax - 1e-6
        near = ~strict & (left_room < need - c0 - tol)  # room left cannot close the gap
        exhausted = strict | near
        short_or_fail = (c0 < need - tol) | failing
        info["py_near_exhausted_short"] += int(np.sum(near & short_or_fail))
        if np.any(near & short_or_fail):
            info["max_room_left_near_exhausted_usd"] = max(info["max_room_left_near_exhausted_usd"],
                                                           float(left_room[near & short_or_fail].max()))
        # detail arrays agree with the hook's record
        cnt["detail_mismatch"] += int(np.sum(~(np.all(out["w_n"][:, :, n] == w, axis=1) & (out["x_n"][:, n] == x))))
        # (i)
        cnt["i_unexhausted_short"] += int(np.sum(~exhausted & (c0 < need - tol)))
        cnt["i_fail_not_exhausted"] += int(np.sum(failing & ~exhausted))
        info["py_failing"] += int(failing.sum())
        drew = E > EPS
        info["py_topup"] += int(drew.sum())
        ov = np.where(drew & ~exhausted, c0 - need, 0.0)
        info["max_overshoot_usd"] = max(info["max_overshoot_usd"], float(ov.max()))
        gap = np.where(~failing, need - np.minimum(c0, need), 0.0)
        info["max_funded_gap_usd"] = max(info["max_funded_gap_usd"], float(gap.max()))
        # slot construction and mapping
        r1 = rooms[:, 1]
        a = np.minimum(L, r1)
        build_ok = ((sl[:, 0] == rooms[:, 0]) & (sl[:, 1] == a) & (sl[:, 2] == rooms[:, 3]) & (sl[:, 3] == rooms[:, 2])
                    & (sl[:, 4] == r1 - a) & (L >= 0))
        cnt["slot_build"] += int(np.sum(~build_ok))
        mapped = np.stack([e5[:, 0], e5[:, 1] + e5[:, 4], e5[:, 3], e5[:, 2]], axis=1)
        cnt["slot_map"] += int(np.sum(np.any(np.abs(t["take"] - mapped) > 1e-6, axis=1)))
        # (ii) Roth (slot 3) drawn only when slots 0, 1, 2 are used up
        roth = e5[:, 3] > 0
        info["py_roth_drawn"] += int(roth.sum())
        used012 = (e5[:, 0] == sl[:, 0]) & (e5[:, 1] == sl[:, 1]) & (e5[:, 2] == sl[:, 2])
        cnt["ii_roth_before_used_up"] += int(np.sum(roth & ~used012))
        # (iii) slot B drawn only when Roth and capped HSA (and taxable, A) are used up
        sb = e5[:, 4] > 0
        info["py_slotB_drawn"] += int(sb.sum())
        cnt["iii_slotB_before_used_up"] += int(np.sum(sb & ~(used012 & (e5[:, 3] == sl[:, 3]))))
        # (iv)
        ge = L >= r1
        info["py_L_ge_r1"] += int(ge.sum())
        info["py_L_lt_r1"] += int((~ge).sum())
        same = np.all(w == t["wv0"], axis=1) & (x == t["xv0"])
        cnt["iv_L_ge_r1_mismatch"] += int(np.sum(ge & ~same))
        info["py_L_lt_r1_and_differs_from_v0"] += int(np.sum(~ge & ~same))
        # (v)
        cnt["v_nan"] += int(np.sum(~np.isfinite(w).all(axis=1) | ~np.isfinite(x) | ~np.isfinite(c0)))
        left = b - w
        left[:, 1] -= x
        cnt["v_negative"] += int(np.sum(np.any(left < -1e-6, axis=1) | np.any(w < -1e-9, axis=1) | (x < -1e-9)))
        rmd = np.minimum(t["rho"] * b[:, 1], b[:, 1])
        cnt["v_rmd_unmet"] += int(np.sum(w[:, 1] < rmd - 1e-6))
        # (vi)
        cnt["vi_L_moved"] += int(np.sum(t["L2"] != L))
        cnt["vi_slots_moved"] += int(np.sum(np.any(t["slots2"] != sl, axis=1)))
        cnt["vi_step3_moved"] += int(np.sum(np.any(t["rooms2"] != rooms, axis=1) | (t["cut2"] != t["cut"])
                                           | (t["wcut2"] != t["wcut"])))
        info["py_E_moved_by_perturbation"] += int(np.sum(t["E2"] != E))
    cnt["v_nan"] += int(np.sum(~np.isfinite(out["bal_n"])) + np.sum(~np.isfinite(out["spend_real"])))
    cnt["v_negative"] += int(np.sum(out["bal_n"] < 0))
    # the failing years the replay reports agree with first_fail
    ff = np.where(fail_year.any(axis=1), fail_year.argmax(axis=1), -1)
    r["first_fail_consistent"] = bool(np.array_equal(ff, out["first_fail"]))
    STATE["v0count"] = 0
    rules.replay_v(Rp, rates, V0, rules.PRIMARY, C=rules.Counters(len(rates), N))
    info["v0_py_near_exhausted_short"] = STATE.pop("v0count")
    r["violations"] = cnt
    r["info"] = info
    r["success_rate"] = float(out["success"].mean())
    r["ok"] = bool(undisturbed and r["first_fail_consistent"] and all(v == 0 for v in cnt.values()))
    return r


def main():
    t0 = time.perf_counter()
    rows = [run_cell(*c, seed=1000 + i) for i, c in enumerate(CELLS)]
    for r in rows:
        print(r["case"], r["plan"], r["scenario"], r["bank"], "ok" if r["ok"] else "FAIL",
              {k: v for k, v in r["violations"].items() if v}, r["info"]["py_L_ge_r1"], r["info"]["py_slotB_drawn"],
              flush=True)
    tot_v = {k: sum(r["violations"][k] for r in rows) for k in rows[0]["violations"]}
    tot_i = {k: (max if k.startswith("max") else sum)(r["info"][k] for r in rows) for k in rows[0]["info"]}
    res = {"ok": all(r["ok"] for r in rows), "cells": len(rows), "path_years": sum(r["path_years"] for r in rows),
           "violations_total": tot_v, "info_total": tot_i, "rows": rows, "wall_s": round(time.perf_counter() - t0, 1)}
    print(write_json("c_v7_unit.json", res))
    print({k: res[k] for k in ("ok", "cells", "path_years", "violations_total", "info_total")})


if __name__ == "__main__":
    main()
