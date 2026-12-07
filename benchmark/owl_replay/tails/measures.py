"""Part 2: what a tail re-solve tells the advisor. Reads out/tail_<cfg>_<bank>_<case>[_<shock>].npz.

usage: measures.py [cfg] [shock]   -> out/measures_<cfg>[_<shock>].json and a printed table

Notation, per path i (all money in today's dollars; `need` = the case's spending need, the
first-year amount of the plan's spending profile):
  s_r(i)   replay sustainable spending: highest first-year spending the fixed schedule plus
           fallback rule funds in every year (12-step bisection on [0, 4 need])
  s_o(i)   Owl's hindsight re-plan: maxSpending on the path, conversions pinned as the
           simulator pins them, withdrawals re-planned knowing the whole path
  h_r(i)   replay net to heirs at the need: terminal after-tax real wealth if the rule funds
           every year, else 0 (the figure's definition)
  h_o(i)   Owl maxBequest at the need if Owl funds the path (s_o >= need), else 0
  B, T     bottom and top 10% of paths by s_r (k = round(0.1 n) each)
Bottom tail (risk: what re-planning could recover):
  ES_r     = mean_B s_r / need       the rule's tail-mean sustainable spending (an expected-
                                      shortfall-style CVaR at 10%, in % of the need)
  ES_o     = mean_B s_o / need       the same with hindsight re-planning
  REC_B    = ES_o - ES_r             spending recovered by re-planning, points of the need
  SR_B     = #{i in B: rule fails, Owl funds} / k     success recovered
  SF_r     = mean_B max(0, 1 - s_r/need)   the rule's tail shortfall (points of the need)
  SF_o     = mean_B max(0, 1 - s_o/need)   irreducible tail shortfall (even with hindsight)
  AVOID_B  = 1 - SF_o / SF_r         share of the rule's tail shortfall re-planning avoids
Top tail (cost: what the rule leaves on the table):
  HEAD_T   = mean_T s_r / need - 1   the rule's own spending headroom above the need
  LS_T     = mean_T (s_o - s_r) / need     extra spending re-planning finds, points of the need
  LB_T     = mean_T (h_o - h_r)            extra bequest at the need re-planning finds, dollars
  LB_T%    = sum_T (h_o - h_r) / sum_T h_o share of Owl's tail bequest the rule leaves behind
Context (all paths, only where the rules agent's Owl truth covers the bank):
  GAP_mid  = median over the middle 80% of (s_o - s_r)/need  the hindsight premium off the tails
"""

import json
import os
import sys

from tcommon import OUT, PLANS, load_truth, np

CFG = sys.argv[1] if len(sys.argv) > 1 else "today"
SHOCK = sys.argv[2] if len(sys.argv) > 2 else "none"
CASES = ["demo", "widow72_FL", "torpedo_single"]
BANKS = ["mc100", "s2002x200", "s1001x1000"]


def measures(a, w, need, truth=None):
    B, T = a[f"{w}_bottom"], a[f"{w}_top"]
    sr, so = a[f"{w}_s_r"], a[f"{w}_s_o"]
    ok_r = a[f"{w}_replay_success"]
    hr = np.where(ok_r, a[f"{w}_W_r"], 0.0)
    ho = a[f"{w}_heirs_o"]
    m = {}
    m["ES_r_pct"] = 100 * sr[B].mean() / need
    m["ES_o_pct"] = 100 * so[B].mean() / need
    m["REC_B_pts"] = m["ES_o_pct"] - m["ES_r_pct"]
    m["REC_B_dollars"] = float((so[B] - sr[B]).mean())
    m["SR_B"] = float(np.mean((~ok_r[B]) & (so[B] >= need * (1 - 1e-6))))
    m["rule_fails_in_B"] = float(np.mean(~ok_r[B]))
    m["SF_r_pts"] = 100 * float(np.mean(np.clip(1 - sr[B] / need, 0, None)))
    m["SF_o_pts"] = 100 * float(np.mean(np.clip(1 - so[B] / need, 0, None)))
    m["AVOID_B"] = 1 - m["SF_o_pts"] / m["SF_r_pts"] if m["SF_r_pts"] > 0 else None
    m["worst_path_s_r_pct"] = 100 * float(sr[B].min() / need)
    m["worst_path_s_o_pct"] = 100 * float(so[B].min() / need)
    m["HEAD_T_pct"] = 100 * (sr[T].mean() / need - 1)
    m["LS_T_pts"] = 100 * float(((so[T] - sr[T]) / need).mean())
    m["LS_T_dollars"] = float((so[T] - sr[T]).mean())
    m["LB_T_dollars"] = float((ho[T] - hr[T]).mean())
    m["LB_T_share"] = float((ho[T] - hr[T]).sum() / ho[T].sum()) if ho[T].sum() > 0 else None
    m["h_r_T_mean"] = float(hr[T].mean())
    m["h_o_T_mean"] = float(ho[T].mean())
    m["top_rule_funded"] = float(ok_r[T].mean())
    if truth is not None:
        so_all = truth[f"{w}_spending"]
        mid = np.setdiff1d(np.arange(len(sr)), np.union1d(B, T))
        m["GAP_mid_pts"] = 100 * float(np.median((so_all[mid] - sr[mid]) / need))
        m["GAP_all_median_pts"] = 100 * float(np.median((so_all - sr) / need))
        tail_idx = np.union1d(B, T)
        m["check_max_abs_vs_truth"] = float(np.max(np.abs(so[tail_idx] - so_all[tail_idx])))
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()}


res = {}
for case in CASES:
    for bank in BANKS:
        tag = f"{CFG}_{bank}_{case}" + ("" if SHOCK == "none" else f"_{SHOCK}")
        path = f"{OUT}/tail_{tag}.npz"
        if not os.path.exists(path):
            continue
        a = dict(np.load(path))
        need = json.load(open(f"{OUT}/tail_{tag}.json"))["runs"][0]["target"]
        truth = load_truth(bank, case) if SHOCK == "none" else None
        row = {w: measures(a, w, need, truth) for w in PLANS}
        row["jaccard_bottom"] = len(set(a["base_bottom"]) & set(a["optimized_bottom"])) / len(set(a["base_bottom"]) | set(a["optimized_bottom"]))
        row["jaccard_top"] = len(set(a["base_top"]) & set(a["optimized_top"])) / len(set(a["base_top"]) | set(a["optimized_top"]))
        res.setdefault(case, {})[bank] = row

name = f"{OUT}/measures_{CFG}" + ("" if SHOCK == "none" else f"_{SHOCK}") + ".json"
with open(name, "w") as f:
    json.dump(res, f, indent=1)

cols = ["ES_r_pct", "ES_o_pct", "REC_B_pts", "SR_B", "SF_r_pts", "SF_o_pts", "AVOID_B", "HEAD_T_pct", "LS_T_pts", "LB_T_dollars", "LB_T_share", "GAP_mid_pts"]
print(f"CFG={CFG} shock={SHOCK}")
print(f"{'case':15s} {'bank':10s} {'plan':9s} " + " ".join(f"{c:>12s}" for c in cols))
for case, banks in res.items():
    for bank, row in banks.items():
        for w in PLANS:
            m = row[w]
            print(f"{case:15s} {bank:10s} {w:9s} " + " ".join(
                f"{m.get(c):12.4g}" if isinstance(m.get(c), (int, float)) else f"{'-':>12s}" for c in cols))
