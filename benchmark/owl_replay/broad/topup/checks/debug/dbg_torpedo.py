"""Debug: the one (i) violation in c_v7_unit (torpedo_single optimized stress_inflation mc100)."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/checks")
from tchk_common import cases, np, rules, setup
ORIG = rules.rule_variant
REC = []
def hook(Y, s, V, track=False):
    w, x, info = ORIG(Y, s, V, track)
    if track:
        c0 = Y.cash(w, x, 0.0)[0]
        REC.append((V.name, Y.n, Y.need.copy(), np.broadcast_to(Y.tol, Y.need.shape).copy(), c0, info["E"], info["rooms"].sum(axis=1), info.get("slots"), info.get("e5"), info["rooms"], info["L"]))
    return w, x, info
rules.rule_variant = hook
rs = setup("torpedo_single")
rates, R, _ = cases.scenario_inputs(rs, "stress_inflation", "mc100")
for vn in ("V7", "V0", "V6"):
    REC.clear()
    C = rules.Counters(len(rates), R["optimized"].P.N)
    out = rules.replay_v(R["optimized"], rates, rules.VARIANTS[vn], rules.PRIMARY, C=C, detail=True)
    for (_, n, need, tol, c0, E, Emax, sl, e5, rooms, L) in REC:
        bad = (E < Emax - 1e-6) & (c0 < need - tol)
        for p in np.flatnonzero(bad):
            print(vn, "year", n, "path", p, "need", need[p], "c0", c0[p], "short", need[p] - c0[p], "tol", tol[p],
                  "E", E[p], "Emax", Emax[p], "Emax-E", Emax[p] - E[p], "rooms", rooms[p], "L", L[p],
                  "slots", None if sl is None else sl[p], "e5", None if e5 is None else e5[p],
                  "success", out["success"][p], "first_fail", out["first_fail"][p], "min_ratio", out["min_ratio"][p])
