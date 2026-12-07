"""Is median heirs really unfixable cheaply? Substitute Owl's heirs on a window of +-k ranks around the
median rank of the rule's heirs (chosen from the rule alone), on top of the 2% band. R7, the rules agent's
14 cells (its truth). Cost: 2k maxBequest solves."""
import json
from vsetup import OUT, RULES_OUT, VSetup, np, rparams
import rules
CASES = ["demo", "widow72_FL", "modest_single", "torpedo_single", "late_claim_62_70", "other_inc_single", "demo_ns58"]
res = {}
for c in CASES:
    s = VSetup(c); T = s.target
    for b in ("mc100", "s2002x200"):
        t = np.load(f"{RULES_OUT}/truth_{b}_{c}.npz"); rates = s.rates(b); n = len(rates)
        for w in ("optimized", "base"):
            R = rparams(s, w); fig, pp = rules.figures(R, rates, "R7", per_path=True)
            ok, g, h = pp["success"], pp["spending"], pp["heirs"]
            o_ok, o_h = t[f"{w}_success"], t[f"{w}_heirs"]
            owl = float(np.median(o_h))
            if owl < 20000:
                continue
            band = ~ok & (g >= 0.98 * T)
            hb = np.where(band, o_h, h)
            row = {"owl_med": round(owl), "band": round(100 * (np.median(hb) / owl - 1), 2)}
            order = np.argsort(hb, kind="stable")  # rank on the rule(+band) heirs: no Owl answer outside the band is used
            mid = (n - 1) / 2
            for k in (1, 2, 3, 5):
                win = np.zeros(n, bool); win[order[max(0, int(np.floor(mid)) - k + 1): int(np.ceil(mid)) + k]] = True
                hh = np.where(win, o_h, hb)
                row[f"win{k}"] = round(100 * (np.median(hh) / owl - 1), 2); row[f"win{k}_n"] = int((win & ~band).sum())
            res[f"{c}/{b}/{w}"] = row; print(c, b, w, row, flush=True)
for key in ("band", "win1", "win2", "win3", "win5"):
    a = np.array([v[key] for v in res.values()])
    print(f"{key}: median {np.median(a):+.2f}, mean abs {np.mean(np.abs(a)):.2f}, worst abs {np.max(np.abs(a)):.2f}, cells {len(a)}" +
          (f", extra solves per cell max {max(v[key + '_n'] for v in res.values())}" if key != "band" else ""))
json.dump(res, open(f"{OUT}/vmed.json", "w"), indent=1)
