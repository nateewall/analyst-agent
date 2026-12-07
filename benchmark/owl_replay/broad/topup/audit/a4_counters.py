"""Independent recomputation of the four new counters and of hsa_cap_topup for V0/V6/V7 from _record's inputs,
compared with what Counters.add received (path-years, $ real) per call."""
import copy
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/audit")
from acommon import cases, np, rules, setup, write  # noqa

np.seterr(all="ignore")
ORIG = rules._record
EPS, TOL = rules.EPS, rules.TOL
NEW = ("topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left", "topup_raised_income_over_cap", "hsa_cap_topup")
AGG = {}


def snap(C):
    return {k: (C.ev[k]["py"], C.ev[k]["usd"]) for k in NEW}


def O_of(Y, w, x):
    Yc = copy.copy(Y)
    with Yc.start_of_year_view():
        T, magi, parts = Yc.taxes(w, x, 0.0)
    return magi - parts[6]


def hooked(C, Y, V, s, g, w, x, d, spend, need, fail, info):
    before = snap(C)
    ORIG(C, Y, V, s, g, w, x, d, spend, need, fail, info)
    after = snap(C)
    a = AGG.setdefault(V.name, {"py": 0})
    a["py"] += len(g)
    real = 1.0 / g
    take = info["take"]
    w_base = w - take
    L, rooms = info["L"], info["rooms"]
    ref = {}
    in_room = np.minimum(take[:, 1], L)
    over = take[:, 1] - in_room
    if V.name == "V7":
        e5 = info["e5"]
        a["in_room_vs_slotA_maxdiff"] = max(a.get("in_room_vs_slotA_maxdiff", 0), float(np.max(np.abs(in_room - e5[:, 1]))))
        a["over_vs_slotB_maxdiff"] = max(a.get("over_vs_slotB_maxdiff", 0), float(np.max(np.abs(over - e5[:, 4]))))
        # Roth drawn while pre-tax left <=> Roth drawn and slot B not used up
        alt = (take[:, 2] > EPS) & ((info["slots"][:, 4] - e5[:, 4]) > EPS)
        a["roth_left_mask_vs_slotB_left"] = a.get("roth_left_mask_vs_slotB_left", 0) + int(np.sum(alt != ((take[:, 2] > EPS) & ((rooms[:, 1] - take[:, 1]) > EPS))))
    ref["topup_pretax_in_room"] = (in_room > EPS, in_room * real)
    ref["topup_pretax_over_cap"] = (over > EPS, over * real)
    pl = rooms[:, 1] - take[:, 1]
    ref["roth_while_pretax_left"] = ((take[:, 2] > EPS) & (pl > EPS), take[:, 2] * real)
    o_cut, o_end = O_of(Y, w_base, x), O_of(Y, w, x)
    exc = o_end - np.maximum(Y.R.O_plan[Y.n] * s, o_cut)
    ref["topup_raised_income_over_cap"] = (exc > TOL, exc * real)
    a["income_excess_vs_info_maxdiff"] = max(a.get("income_excess_vs_info_maxdiff", 0), float(np.max(np.abs(exc - info["income_excess"]))))
    gap = np.maximum(0.0, need - spend)
    if info["cap3"] is not None:
        extra = info["room3_extra"]
        roth = take[:, 2]
        pre = take[:, 1]
        if V.name == "V0":
            aft = roth
        elif V.name == "V6":
            aft = roth + pre
        else:
            aft = roth + info["e5"][:, 4]
        blk = np.minimum(extra, aft + gap)
        ref["hsa_cap_topup"] = (blk > EPS, blk * real)
        blk_roth_only = np.minimum(extra, roth + gap)
        a["hsa_blk_usd"] = a.get("hsa_blk_usd", 0) + float(np.sum(np.where(blk > EPS, blk * real, 0)))
        a["hsa_blk_usd_roth_gap_only"] = a.get("hsa_blk_usd_roth_gap_only", 0) + float(np.sum(np.where(blk_roth_only > EPS, blk_roth_only * real, 0)))
        a["hsa_blk_py"] = a.get("hsa_blk_py", 0) + int(np.sum(blk > EPS))
        a["hsa_blk_py_pretax_part_binding"] = a.get("hsa_blk_py_pretax_part_binding", 0) + int(np.sum((blk > EPS) & (roth + gap < extra) & (aft > roth)))
    else:
        ref["hsa_cap_topup"] = (np.zeros(len(g), bool), np.zeros(len(g)))
    for k in NEW:
        m, usd = ref[k]
        dpy = after[k][0] - before[k][0]
        dusd = after[k][1] - before[k][1]
        a[f"{k}_py"] = a.get(f"{k}_py", 0) + int(m.sum())
        a[f"{k}_py_mismatch"] = a.get(f"{k}_py_mismatch", 0) + abs(int(m.sum()) - dpy)
        u = float(np.sum(np.where(m, usd, 0.0)))
        a[f"{k}_usd"] = a.get(f"{k}_usd", 0.0) + u
        a[f"{k}_usd_absdiff"] = a.get(f"{k}_usd_absdiff", 0.0) + abs(u - dusd)


rules._record = hooked
CELLS = [("BU-5_r0", "optimized", "stress_healthcare", "mc100"), ("BU-1_r0", "optimized", "faster_healthcare_costs", "mc100"),
         ("IV-4_r5", "base", "higher_volatility", "mc100"), ("BU-2_r2", "optimized", "base", "mc100"),
         ("BU-3_r6", "base", "lower_returns", "mc100"), ("demo", "optimized", "base", "mc100"),
         ("torpedo_single", "optimized", "stress_inflation", "mc100"), ("widow72_FL", "base", "social_security_cut", "mc100")]
for cid, plan, scen, bank in CELLS:
    rs = setup(cid)
    rates, R, _ = cases.scenario_inputs(rs, scen, bank)
    Rp = R[plan]
    k, subset, early, infl = rules.stress_sets(rates)
    for vn in ("V0", "V6", "V7"):
        V = rules.VARIANTS[vn]
        rules.replay_v(Rp, rates, V, rules.PRIMARY, C=rules.Counters(len(rates), Rp.P.N))
        rules.replay_v(rules.with_medical_shock(Rp, rules.HEALTHCARE_SHOCK), subset, V, rules.PRIMARY, C=rules.Counters(k, Rp.P.N))
    print(cid, flush=True)
for k, v in AGG.items():
    print(k, v)
print(write("a4_counters.json", AGG))
