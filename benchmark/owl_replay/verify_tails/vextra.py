"""Verifier follow-ups. usage: vextra.py -> out/vextra.json
(a) Can the bottom-tail re-solve give Owl's own p10 sustainable spending? Re-solving the bottom k+1
    paths by replay s_r (one more than the tail) reproduces np.quantile(s_o, 0.10) exactly when that
    set holds Owl's own k+1 lowest paths. Checked on the 12 truth cells and the verifier's new cells.
(b) High-success cases: does the failing-path bisection still cover the bottom 10%?
"""

import json

from vsetup import OUT, TAILS_OUT, TRUTH, Case, k_tails, my_sustainable, np, rp

res = {"p10": {}, "high_success": {}}
cells = [(c, b, f"{TRUTH}/truth_{b}_{c}.npz", f"{TAILS_OUT}/rank_{b}_{c}.npz") for c in ("demo", "widow72_FL", "torpedo_single") for b in ("mc100", "s2002x200")]
need = {"demo": 52000.0, "widow72_FL": 60000.0, "torpedo_single": 60000.0}
for case, bank, tp, rpth in cells:
    t, a = np.load(tp), np.load(rpth)
    for w in ("base", "optimized"):
        so, sr = t[f"{w}_spending"], a[f"{w}_S3_sustain"]
        n = len(so)
        k = int(round(0.1 * n))
        sel = np.argsort(sr, kind="stable")[: k + 1]
        est = np.quantile(np.concatenate([so[sel], np.full(n - k - 1, np.inf)]), 0.10)
        res["p10"][f"{case}/{bank}/{w}"] = {"owl_p10": float(np.quantile(so, 0.10)), "from_bottom_k+1": float(est),
                                             "replay_p10": float(np.quantile(sr, 0.10)),
                                             "replay_p10_err_pct": float(100 * (np.quantile(sr, 0.10) / np.quantile(so, 0.10) - 1))}
for name in ("demo_ns42", "demo_ns46", "modest_single"):
    c = Case(name)
    for bank in ("mc100", "s1001x1000"):
        R = c.rates(bank)
        for w in ("base", "optimized"):
            ok = rp.replay(c.P[w], R)["success"]
            k = int(round(0.1 * len(R)))
            res["high_success"][f"{name}/{bank}/{w}"] = {"replay_success": float(ok.mean()), "failing": int((~ok).sum()), "k": k}
            print(name, bank, w, res["high_success"][f"{name}/{bank}/{w}"], flush=True)
for k_, v in res["p10"].items():
    print(k_, v)
with open(f"{OUT}/vextra.json", "w") as f:
    json.dump(res, f, indent=1)
