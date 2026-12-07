"""Rank windows on top of the 2% band, chosen from the rule(+band) result only, R7:
 heirs window  +-k ranks around the median rank of heirs  -> Owl maxBequest there
 short window  +-k ranks around the median rank of the failing paths' spending -> Owl maxSpending there
usage: vmed2.py <case:bank:src,...>"""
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
        ok, g, h = pp["success"], pp["spending"], pp["heirs"]
        o_ok, o_g, o_h = t[f"{w}_success"], t[f"{w}_spending"], t[f"{w}_heirs"]
        band = ~ok & (g >= 0.98 * T)
        okb, gb, hb = np.where(band, o_ok, ok), np.where(band, o_g, g), np.where(band, o_h, h)
        owl_h = float(np.median(o_h)); owl_fail = ~o_ok
        owl_sf = float(np.median(np.clip((T - o_g[owl_fail]) / T, 0, 1))) if owl_fail.any() else 0.0
        sf = lambda okk, gg: float(np.median(np.clip((T - gg[~okk]) / T, 0, 1))) if (~okk).any() else 0.0
        row = {"heirs_band": round(100 * (np.median(hb) / owl_h - 1), 2) if owl_h >= 20000 else None,
               "short_band_pts": round(100 * (sf(okb, gb) - owl_sf), 2)}
        order = np.argsort(hb, kind="stable"); mid = (n - 1) / 2
        fidx = np.flatnonzero(~okb); forder = fidx[np.argsort(gb[fidx], kind="stable")]; fmid = (len(fidx) - 1) / 2
        for k in (3, 5):
            win = np.zeros(n, bool); win[order[max(0, int(np.floor(mid)) - k + 1): int(np.ceil(mid)) + k]] = True
            if owl_h >= 20000:
                row[f"heirs_win{k}"] = round(100 * (np.median(np.where(win, o_h, hb)) / owl_h - 1), 2)
            fw = np.zeros(n, bool)
            if len(fidx):
                fw[forder[max(0, int(np.floor(fmid)) - k + 1): int(np.ceil(fmid)) + k]] = True
            row[f"short_win{k}_pts"] = round(100 * (sf(np.where(fw, o_ok, okb), np.where(fw, o_g, gb)) - owl_sf), 2)
        res[f"{c}/{b}/{w}"] = row; print(c, b, w, row, flush=True)
for key in ("heirs_band", "heirs_win3", "heirs_win5", "short_band_pts", "short_win3_pts", "short_win5_pts"):
    a = np.array([v[key] for v in res.values() if v.get(key) is not None])
    print(f"{key}: median {np.median(a):+.2f}, mean {np.mean(a):+.2f}, mean abs {np.mean(np.abs(a)):.2f}, worst abs {np.max(np.abs(a)):.2f}, cells {len(a)}")
json.dump(res, open(f"{OUT}/vmed2_{len(res)}.json", "w"), indent=1)
