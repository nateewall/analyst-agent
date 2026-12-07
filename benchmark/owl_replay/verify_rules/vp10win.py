"""p10 sustainable spending: a +-k rank window around the p10 rank of the rule(+2% band) spending, Owl
maxSpending substituted there, against the bottom ceil(10%)+2 tail. R7. usage: vp10win.py <case:bank:src,...>"""
import json, sys
from vsetup import OUT, RULES_OUT, VSetup, np, rparams
import rules
res = {}; setups = {}
for item in sys.argv[1].split(","):
    c, b, src = item.split(":")
    s = setups.get(c) or setups.setdefault(c, VSetup(c)); T = s.target
    t = np.load(f"{(RULES_OUT if src == 'rules' else OUT)}/truth_{b}_{c}.npz"); rates = s.rates(b); n = len(rates)
    for w in ("optimized", "base"):
        R = rparams(s, w); fig, pp = rules.figures(R, rates, "R7", per_path=True)
        ok, g = pp["success"], pp["spending"]; o_g = t[f"{w}_spending"]
        band = ~ok & (g >= 0.98 * T); gb = np.where(band, o_g, g)
        owl = np.quantile(o_g, 0.1); pos = 0.1 * (n - 1); order = np.argsort(gb, kind="stable")
        row = {"band": round(100 * (np.quantile(gb, 0.1) / owl - 1), 2)}
        nb = int(np.ceil(0.1 * n)) + 2; tail = np.zeros(n, bool); tail[order[:nb]] = True
        row["tail"] = round(100 * (np.quantile(np.where(tail, o_g, gb), 0.1) / owl - 1), 2); row["tail_n"] = int((tail & ~band).sum())
        for k in (3, 5):
            win = np.zeros(n, bool); win[order[max(0, int(np.floor(pos)) - k + 1): int(np.ceil(pos)) + k]] = True
            row[f"win{k}"] = round(100 * (np.quantile(np.where(win, o_g, gb), 0.1) / owl - 1), 2)
        res[f"{c}/{b}/{w}"] = row
for key in ("band", "tail", "win3", "win5"):
    a = np.array([v[key] for v in res.values()])
    print(f"{key}: mean {np.mean(a):+.2f}, mean abs {np.mean(np.abs(a)):.2f}, worst {a[np.argmax(np.abs(a))]:+.2f}, cells {len(a)}")
json.dump(res, open(f"{OUT}/vp10win_{len(res)}.json", "w"), indent=1)
