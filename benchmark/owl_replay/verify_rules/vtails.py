"""For the advisor's 'formally evaluate the top and bottom 10%' use: does the rule (R7, R1) pick the
same tail paths Owl would? Overlap of the rule's bottom 10% by sustainable spending with Owl's
bottom 10% by maxSpending, and of the rule's top 10% by heirs with Owl's top 10% by heirs.
usage: vtails.py <case:bank:src,...>  (src rules|verify)"""
import json, sys
from vsetup import OUT, RULES_OUT, VSetup, np, rparams
import rules
res = {}
setups = {}
for item in sys.argv[1].split(","):
    case, bank, src = item.split(":")
    s = setups.get(case) or setups.setdefault(case, VSetup(case))
    truth = np.load(f"{(RULES_OUT if src == 'rules' else OUT)}/truth_{bank}_{case}.npz")
    rates = s.rates(bank); n = len(rates); m = int(np.ceil(0.1 * n))
    for rule in ("R7", "R1"):
        for which in ("optimized", "base"):
            R = rparams(s, which)
            ok = rules.replay(R, rates, rule)["success"]
            # full sustainable spending for every path (16-step bisection on [0, 2 x need]) so the ranking is not capped at the need
            lo, hi = np.zeros(n), np.full(n, 2 * s.target)
            for _ in range(16):
                mid = 0.5 * (lo + hi); r = rules.replay(R, rates, rule, need_real=mid)["success"]
                lo, hi = np.where(r, mid, lo), np.where(r, hi, mid)
            heirs = np.where(ok, rules.replay(R, rates, rule)["bequest_real"], 0.0)
            og, oh = truth[f"{which}_spending"], truth[f"{which}_heirs"]
            bot_r, bot_o = set(np.argsort(lo, kind="stable")[:m]), set(np.argsort(og, kind="stable")[:m])
            top_r, top_o = set(np.argsort(-heirs, kind="stable")[:m]), set(np.argsort(-oh, kind="stable")[:m])
            # spearman rank correlation of sustainable spending over all paths
            rk = lambda a: np.argsort(np.argsort(a, kind="stable"), kind="stable")
            rho = float(np.corrcoef(rk(lo), rk(og))[0, 1])
            d = {"bottom_overlap": len(bot_r & bot_o) / m, "top_heirs_overlap": len(top_r & top_o) / m, "spearman_spending": round(rho, 3),
                 "p10_full_bisect_err_pct": round(100 * (np.quantile(lo, 0.1) / np.quantile(og, 0.1) - 1), 2)}
            res[f"{case}/{bank}/{rule}/{which}"] = d
            print(case, bank, rule, which, d, flush=True)
json.dump(res, open(f"{OUT}/vtails.json", "w"), indent=1)
