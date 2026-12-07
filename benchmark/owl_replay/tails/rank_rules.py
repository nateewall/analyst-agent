"""Part 1, between rules: the tail sets picked by S3 (replay sustainable spending) under the
rules agent's proportional rules, against the fixed-dollar rule R0 (perf/replay/replay.py,
"fallback") and against Owl's own tails (the rules agent's truth).

The rules code is a SNAPSHOT copy (rules_snapshot/, copied from replay_scope/rules/ at the time
in rules_snapshot/SNAPSHOT_TIME) so the comparison does not move while that agent edits it.

usage: CFG=today rank_rules.py   -> out/rank_rules.json
"""

import json
import os
import sys

from tcommon import HERE, OUT, PLANS, Setup, jaccard, load_truth, np, spearman, tails

sys.path.insert(0, os.path.join(HERE, "rules_snapshot"))
import rules  # noqa: E402

CASES = ["demo", "widow72_FL", "torpedo_single"]
BANKS = ["mc100", "s2002x200"]
RULES = [r for r in rules.RULES if r != "R0n"]


def xmax_option(core):
    from owlplanner import utils as u

    options = core._options()
    if "maxRothConversion" not in options:
        return float("inf")
    v = u.get_monetary_option(options, "maxRothConversion", -1)
    return float("inf") if v < 0 else float(v)


def sustain_rule(Rp, rates, rule, hi_mult=4.0, iters=12):
    lo = np.zeros(len(rates))
    hi = np.full(len(rates), hi_mult * Rp.P.need_real)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = rules.replay(Rp, rates, rule, need_real=mid)["success"]
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    return lo


res = {}
for case in CASES:
    s = Setup(case)
    plans = {"optimized": s.opt_solved.plan, "base": s.base_solved.plan}
    for bank in BANKS:
        R = s.rates(bank)
        truth = load_truth(bank, case)
        sets = {}
        for w in PLANS:
            Rp = rules.rule_params(plans[w], s.target, xmax_option(s.core))
            so = truth[f"{w}_spending"]
            bo, to = tails(so)
            for rule in RULES:
                sr = sustain_rule(Rp, R, rule)
                b, t = tails(sr)
                sets[(w, rule)] = (b, t)
                res.setdefault(case, {}).setdefault(bank, {}).setdefault(w, {})[rule] = {
                    "success": float(rules.replay(Rp, R, rule)["success"].mean()),
                    "spearman_vs_owl": round(spearman(sr, so), 4),
                    "bottom_recall_vs_owl": len(set(b) & set(bo)) / len(bo),
                    "top_recall_vs_owl": len(set(t) & set(to)) / len(to),
                }
            for rule in RULES:
                b0, t0 = sets[(w, "R0")]
                b, t = sets[(w, rule)]
                res[case][bank][w][rule]["jaccard_bottom_vs_R0"] = round(jaccard(b, b0), 3)
                res[case][bank][w][rule]["jaccard_top_vs_R0"] = round(jaccard(t, t0), 3)
        for rule in RULES:
            res[case][bank].setdefault("cross_plan", {})[rule] = {
                "jaccard_bottom": round(jaccard(sets[("base", rule)][0], sets[("optimized", rule)][0]), 3),
                "jaccard_top": round(jaccard(sets[("base", rule)][1], sets[("optimized", rule)][1]), 3)}
        print(case, bank, "done", flush=True)

with open(f"{OUT}/rank_rules.json", "w") as f:
    json.dump(res, f, indent=1)

print(f"{'rule':5s} {'spearman mean[min]':>20s} {'bot recall':>12s} {'top recall':>12s} {'J bot vs R0':>12s} {'J top vs R0':>12s} {'J base/opt bot,top min':>24s}")
for rule in RULES:
    rows = [res[c][b][w][rule] for c in CASES for b in BANKS for w in PLANS]
    cp = [res[c][b]["cross_plan"][rule] for c in CASES for b in BANKS]
    g = lambda k: (np.mean([x[k] for x in rows]), np.min([x[k] for x in rows]))
    sp, br, tr, jb, jt = g("spearman_vs_owl"), g("bottom_recall_vs_owl"), g("top_recall_vs_owl"), g("jaccard_bottom_vs_R0"), g("jaccard_top_vs_R0")
    print(f"{rule:5s} {sp[0]:.4f} [{sp[1]:.4f}] {br[0]:6.2f}[{br[1]:.2f}] {tr[0]:6.2f}[{tr[1]:.2f}] {jb[0]:6.2f}[{jb[1]:.2f}] {jt[0]:6.2f}[{jt[1]:.2f}]"
          f"   {min(x['jaccard_bottom'] for x in cp):.2f},{min(x['jaccard_top'] for x in cp):.2f}")
