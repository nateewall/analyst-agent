"""Why does the top-10% re-solve barely move p90 heirs? np.quantile(.., 0.9) on n paths reads ranks
floor(0.9(n-1)) and +1 from the bottom, i.e. the 11th and 10th from the top (n=100); the rule's top
ceil(10%) set covers only the 10th. Compare p90 heirs error (R7) with the top set at ceil(10%) and at
ceil(10%)+2, and the overlap of the rule's and Owl's top sets."""
import json
from vsetup import OUT, RULES_OUT, VSetup, np, rparams
import rules
CASES = ["demo", "widow72_FL", "modest_single", "torpedo_single", "late_claim_62_70", "other_inc_single", "demo_ns58"]
res = {}
for c in CASES:
    s = VSetup(c)
    for b in ("mc100", "s2002x200"):
        t = np.load(f"{RULES_OUT}/truth_{b}_{c}.npz"); rates = s.rates(b); n = len(rates)
        for w in ("optimized", "base"):
            R = rparams(s, w); r = rules.replay(R, rates, "R7")
            h = np.where(r["success"], r["bequest_real"], 0.0); oh = t[f"{w}_heirs"]
            owl = np.quantile(oh, 0.9); row = {"owl_p90": round(float(owl))}
            for extra in (0, 2):
                m = int(np.ceil(0.1 * n)) + extra
                top = np.zeros(n, bool); top[np.argsort(-h, kind="stable")[:m]] = True
                row[f"top{m}"] = round(100 * (np.quantile(np.where(top, oh, h), 0.9) / owl - 1), 2)
            row["rule_alone"] = round(100 * (np.quantile(h, 0.9) / owl - 1), 2)
            m = int(np.ceil(0.1 * n))
            row["top_overlap"] = len(set(np.argsort(-h)[:m]) & set(np.argsort(-oh)[:m])) / m
            res[f"{c}/{b}/{w}"] = row; print(c, b, w, row, flush=True)
a = np.array([[v["rule_alone"], v[f"top{10 if k.split('/')[1]=='mc100' else 20}"], v[f"top{12 if k.split('/')[1]=='mc100' else 22}"]] for k, v in res.items()])
print("p90 heirs err median: rule alone %.2f, top 10%% %.2f, top 10%%+2 %.2f; worst abs %.2f %.2f %.2f" % (*np.median(a, 0), *np.max(np.abs(a), 0)))
print("top overlap min", min(v["top_overlap"] for v in res.values()), "mean", np.mean([v["top_overlap"] for v in res.values()]))
json.dump(res, open(f"{OUT}/vp90.json", "w"), indent=1)
