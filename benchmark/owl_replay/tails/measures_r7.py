"""Part 2 under the rules agent's recommended rule R7 (replay_scope/rules/report.md): the same
tail measures as measures.py, with s_r, h_r from R7 (rules_snapshot/, identical to the rules
agent's final rules.py) and the tails picked by S3 under R7. Owl's s_o and h_o come from the rules
agent's truth (Owl as committed, every path), so no new Owl solve is needed.
usage: CFG=today measures_r7.py -> out/measures_R7.json
"""

import json
import os
import sys

from tcommon import HERE, OUT, PLANS, Setup, load_truth, np, tails

sys.path.insert(0, os.path.join(HERE, "rules_snapshot"))
import rules  # noqa: E402
from rank_rules_helpers import sustain_rule, xmax_option  # noqa: E402

RULE = sys.argv[1] if len(sys.argv) > 1 else "R7"
res = {}
for case in ["demo", "widow72_FL", "torpedo_single"]:
    s = Setup(case)
    need = s.target
    plans = {"optimized": s.opt_solved.plan, "base": s.base_solved.plan}
    for bank in ("mc100", "s2002x200"):
        R = s.rates(bank)
        t = load_truth(bank, case)
        for w in PLANS:
            Rp = rules.rule_params(plans[w], need, xmax_option(s.core))
            sr = sustain_rule(Rp, R, RULE)
            run = rules.replay(Rp, R, RULE)
            ok_r = run["success"]
            hr = np.where(ok_r, run["bequest_real"], 0.0)
            so, ho = t[f"{w}_spending"], t[f"{w}_heirs"]
            B, T = tails(sr)
            m = {
                "ES_r_pct": 100 * sr[B].mean() / need, "ES_o_pct": 100 * so[B].mean() / need,
                "REC_B_pts": 100 * (so[B] - sr[B]).mean() / need,
                "SR_B": float(np.mean(~ok_r[B] & (so[B] >= need * (1 - 1e-6)))),
                "SF_r_pts": 100 * float(np.mean(np.clip(1 - sr[B] / need, 0, None))),
                "SF_o_pts": 100 * float(np.mean(np.clip(1 - so[B] / need, 0, None))),
                "HEAD_T_pct": 100 * (sr[T].mean() / need - 1),
                "LS_T_pts": 100 * float(((so[T] - sr[T]) / need).mean()),
                "LB_T_dollars": float((ho[T] - hr[T]).mean()),
                "LB_T_share": float((ho[T] - hr[T]).sum() / ho[T].sum()),
                "GAP_all_median_pts": 100 * float(np.median((so - sr) / need)),
            }
            m["AVOID_B"] = 1 - m["SF_o_pts"] / m["SF_r_pts"] if m["SF_r_pts"] > 0 else None
            res[f"{case}/{bank}/{w}"] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()}
            print(case, bank, w, res[f"{case}/{bank}/{w}"], flush=True)
with open(f"{OUT}/measures_{RULE}.json", "w") as f:
    json.dump(res, f, indent=1)
