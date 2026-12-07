"""Grid-wide, light: for V0/V6/V7, main + three stress replays (counters on, as the grid), every ok case x plan x
11 scenarios on the given bank. Per path-year: a failing year (cash < need (1 - 2e-5)) whose top-up stopped short of
Emax is a FALSE failure if paying every room in full (w_base + rooms; order-free at Emax) would have passed.
Also: in how many path-years does pre-tax money inside hsa_cap_topup's 'after' decide the blocked amount (V6/V7)."""
import copy
import json
import multiprocessing as mp
import sys
import time
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/audit")
from acommon import B, cases, np, rules, setup, write  # noqa

np.seterr(all="ignore")
ORIG = rules.rule_variant
STAT = {}
EPS = rules.EPS


def hooked(Y, s, V, track=False):
    w, x, info = ORIG(Y, s, V, track)
    if not track:
        return w, x, info
    a = STAT.setdefault(V.name, {"py": 0, "fail_years": 0, "short_unexhausted_fail": 0, "false_fail": 0,
                                 "max_gain_at_Emax": 0.0, "min_gap_over_gain": float("inf"), "max_room_left": 0.0,
                                 "hsa_blk_py": 0, "hsa_blk_py_pretax_decides": 0, "hsa_blk_usd_pretax_excess_real": 0.0})
    need = Y.need
    a["py"] += len(need)
    Yc = copy.copy(Y)
    c = Yc.cash(w, x, 0.0)[0]
    fail = c < need * (1 - rules.PRIMARY.tol)
    a["fail_years"] += int(fail.sum())
    E, rooms = info["E"], info["rooms"]
    Emax = rooms.sum(axis=1)
    m = fail & (E < Emax - 1e-6)
    if m.any():
        w_base = w - info["take"]
        cf = Yc.cash(w_base + rooms, x, 0.0)[0]
        a["short_unexhausted_fail"] += int(m.sum())
        a["false_fail"] += int(np.sum(m & (cf >= need * (1 - rules.PRIMARY.tol))))
        gain = (cf - c)[m]
        gap = (need - c)[m]
        a["max_gain_at_Emax"] = max(a["max_gain_at_Emax"], float(gain.max()))
        a["min_gap_over_gain"] = min(a["min_gap_over_gain"], float((gap / np.maximum(gain, 1e-12)).min()))
        a["max_room_left"] = max(a["max_room_left"], float((Emax - E)[m].max()))
    if info["cap3"] is not None and V.name in ("V6", "V7"):
        take = info["take"]
        gapc = np.maximum(0.0, need - c)
        pre_after = take[:, 1] if V.name == "V6" else info["e5"][:, 4]
        extra = info["room3_extra"]
        blk = np.minimum(extra, take[:, 2] + pre_after + gapc)
        blk_wo = np.minimum(extra, take[:, 2] + gapc)
        a["hsa_blk_py"] += int(np.sum(blk > EPS))
        dec = (blk > EPS) & (blk - blk_wo > 0.01)
        a["hsa_blk_py_pretax_decides"] += int(dec.sum())
        a["hsa_blk_usd_pretax_excess_real"] += float(np.sum(np.where(dec, (blk - blk_wo) / Y.g, 0.0)))
    return w, x, info


rules.rule_variant = hooked
SCEN11 = ["base", "stress_early", "stress_inflation", "stress_healthcare", "lower_returns", "higher_inflation",
          "higher_volatility", "resampled_history", "social_security_cut", "tax_cuts_expire_early", "faster_healthcare_costs"]
BANK = sys.argv[1] if len(sys.argv) > 1 else "mc100"
VARS = sys.argv[2].split(",") if len(sys.argv) > 2 else ["V0", "V6", "V7"]


def work(cid):
    STAT.clear()
    rs = setup(cid)
    for sc in SCEN11:
        rates, R, _ = cases.scenario_inputs(rs, sc, BANK)
        k, subset, early, infl = rules.stress_sets(rates)
        for plan in ("optimized", "base"):
            Rp = R[plan]
            N = Rp.P.N
            for vn in VARS:
                V = rules.VARIANTS[vn]
                rules.replay_v(Rp, rates, V, rules.PRIMARY, C=rules.Counters(len(rates), N))
                rules.replay_v(rules.with_medical_shock(Rp, rules.HEALTHCARE_SHOCK), subset, V, rules.PRIMARY, C=rules.Counters(k, N))
                rules.replay_v(Rp, early, V, rules.PRIMARY, C=rules.Counters(k, N))
                rules.replay_v(Rp, infl, V, rules.PRIMARY, C=rules.Counters(k, N))
    return cid, copy.deepcopy(STAT)


if __name__ == "__main__":
    t0 = time.perf_counter()
    man = json.load(open(f"{B}/cases/manifest.json"))
    ids = [e["id"] for e in man["cases"] if e["status"] == "ok"]
    with mp.get_context("fork").Pool(4) as pool:
        res = pool.map(work, ids, chunksize=1)
    tot = {}
    for cid, st in res:
        for vn, a in st.items():
            t = tot.setdefault(vn, {})
            for k, v in a.items():
                if k.startswith("max"):
                    t[k] = max(t.get(k, 0.0), v)
                elif k.startswith("min"):
                    t[k] = min(t.get(k, float("inf")), v)
                else:
                    t[k] = t.get(k, 0) + v
    out = {"bank": BANK, "variants": VARS, "cases": len(ids), "totals": tot,
           "false_fail_cells": [[cid, vn, a["false_fail"]] for cid, st in res for vn, a in st.items() if a["false_fail"]],
           "wall_s": round(time.perf_counter() - t0, 1)}
    print(json.dumps(out, indent=1, default=float))
    print(write(f"a6_grid_fill_{BANK}.json", out))
