"""(a) Where the RULE's own L >= r1, V7 == V0 bitwise (from the same state). (b) No lookahead: perturb every rate
of years >= n0 (realised yields of year n0 and all later years, incl. the year-0 cgr that np.roll takes from the
last year) and check that L, slots, x, w_base and rooms at every year <= n0 are unchanged, and that the whole
trajectory before n0 is unchanged."""
import copy
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/audit")
from acommon import cases, np, rules, setup, write  # noqa

np.seterr(all="ignore")
ORIG = rules.rule_variant
V0, V7 = rules.VARIANTS["V0"], rules.VARIANTS["V7"]
REC = {"on": False, "rows": [], "cmp": {"ge": 0, "ge_diff": 0, "ge_diff_examples": []}}


def hooked(Y, s, V, track=False):
    if V.name != "V7" or not REC["on"]:
        return ORIG(Y, s, V, track)
    Yc = copy.copy(Y)
    w, x, info = ORIG(Y, s, V, True)
    w0, x0, i0 = ORIG(copy.copy(Yc), s, V0, False)
    ge = info["L"] >= info["rooms"][:, 1]
    REC["cmp"]["ge"] += int(ge.sum())
    bad = ge & ~(np.all(w == w0, axis=1) & (x == x0))
    REC["cmp"]["ge_diff"] += int(bad.sum())
    REC["rows"].append({"n": Y.n, "L": info["L"].copy(), "slots": info["slots"].copy(), "x": x.copy(),
                        "w_base": (w - info["take"]).copy(), "rooms": info["rooms"].copy(), "w": w.copy(), "b": Y.b.copy()})
    return w, x, info


rules.rule_variant = hooked
res = []
rng = np.random.default_rng(7)
for cid, plan, scen, bank in [("demo", "optimized", "base", "mc100"), ("torpedo_single", "base", "stress_inflation", "mc100"),
                              ("BU-5_r0", "optimized", "stress_healthcare", "mc100"), ("IV-4_r6", "optimized", "lower_returns", "mc100"),
                              ("widow72_FL", "optimized", "social_security_cut", "mc100")]:
    rs = setup(cid)
    rates, R, _ = cases.scenario_inputs(rs, scen, bank)
    Rp = R[plan]
    N = Rp.P.N
    REC["on"], REC["rows"] = True, []
    rules.replay_v(Rp, rates, V7, rules.PRIMARY, C=rules.Counters(len(rates), N))
    base_rows = REC["rows"]
    for n0 in (0, 1, N // 2, N - 1):
        r2 = rates.copy()
        r2[:, n0:, :] = r2[:, n0:, :] + rng.normal(0, 0.08, r2[:, n0:, :].shape)
        if n0 >= 1:  # keep the last year's stock return: year 0's REALISED cgr reads it (np.roll, V0's convention)
            r2[:, N - 1, 0] = rates[:, N - 1, 0]
        REC["rows"] = []
        rules.replay_v(Rp, r2, V7, rules.PRIMARY, C=rules.Counters(len(rates), N))
        moved = {"L": 0, "slots": 0, "x": 0, "w_base": 0, "rooms": 0, "w_before_n0": 0, "b_upto_n0": 0}
        for a, bb in zip(base_rows, REC["rows"]):
            if a["n"] > n0:
                break
            moved["L"] += int(np.sum(a["L"] != bb["L"]))
            moved["slots"] += int(np.sum(np.any(a["slots"] != bb["slots"], axis=1)))
            moved["x"] += int(np.sum(a["x"] != bb["x"]))
            moved["w_base"] += int(np.sum(np.any(a["w_base"] != bb["w_base"], axis=1)))
            moved["rooms"] += int(np.sum(np.any(a["rooms"] != bb["rooms"], axis=1)))
            moved["b_upto_n0"] += int(np.sum(np.any(a["b"] != bb["b"], axis=1)))
            if a["n"] < n0:
                moved["w_before_n0"] += int(np.sum(np.any(a["w"] != bb["w"], axis=1)))
        # sanity: something does move at n0 (w) or after
        later = sum(int(np.sum(np.any(a["w"] != bb["w"], axis=1))) for a, bb in zip(base_rows, REC["rows"]) if a["n"] >= n0)
        res.append({"cell": [cid, plan, scen, bank], "n0": n0, "moved_at_or_before_n0": moved, "w_moved_from_n0_on": later})
        print(res[-1], flush=True)
    REC["on"] = False
out = {"perturbation": res, "L_ge_r1_vs_V0": REC["cmp"],
       "ok": all(all(v == 0 for v in r["moved_at_or_before_n0"].values()) for r in res) and REC["cmp"]["ge_diff"] == 0}
print(REC["cmp"], out["ok"])
print(write("a3_lookahead.json", out))
