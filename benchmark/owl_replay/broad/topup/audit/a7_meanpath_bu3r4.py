"""BU-3_r4 on Owl's mean path: V7 vs V6. Years with a top-up and L > 0 (where V7 can differ from V6)."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/audit")
from acommon import cases, np, rules, setup, write  # noqa

ORIG = rules.rule_variant
REC = []


def hooked(Y, s, V, track=False):
    w, x, info = ORIG(Y, s, V, track)
    if track:
        REC.append({"v": V.name, "n": Y.n, "E": float(info["E"][0]), "L": float(info["L"][0]), "r1": float(info["rooms"][0, 1]),
                    "take": info["take"][0].round(2).tolist()})
    return w, x, info


rules.rule_variant = hooked
out = {}
rs = setup("BU-3_r4")
_, R, _ = cases.scenario_inputs(rs, "base", "mc100")
for plan in ("optimized", "base"):
    Rp = R[plan]
    mean = Rp.tau_exp[None, :, :].copy()
    res = {}
    for vn in ("V6", "V7"):
        REC.clear()
        r = rules.replay_v(Rp, mean, rules.VARIANTS[vn], rules.PRIMARY, C=rules.Counters(1, Rp.P.N), detail=True)
        res[vn] = {"heirs": float(r["bequest_real"][0]),
                   "topup_years_L_pos": [t for t in REC if t["E"] > 1 and t["L"] > 1e-6]}
    out[plan] = res
    print(plan, res["V6"]["heirs"], res["V7"]["heirs"], res["V7"]["topup_years_L_pos"][:5], flush=True)
print(write("a7_meanpath_bu3r4.json", out))
