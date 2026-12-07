"""Two follow-ups, no Owl path solves (only each case's 3 setup solves).

(a) Where the replay and Owl disagree on success: per case, bank and plan, the paths Owl funds
    and the replay does not ("flips"), their s_r / need and their rank percentile by s_r, and
    the narrowest band below the need, [need (1 - x), need), that holds every flip, with the
    number of paths in it (what a "boundary band" re-solve would cost). Truth: the rules
    agent's Owl per-path spending (CFG=today). s_r from out/rank_<bank>_<case>.npz (16 steps).
(b) Cheaper tail ranking than the 12-step bisection on every path (part 5 step E), timed at
    1,000 paths: bottom 10% from the failing-path bisection the figures already run (10 steps
    on [0, need]); top 10% from a 10-step bisection on [need, 4 need] over only the 2k funded
    paths with the highest replay terminal wealth (free from the success replay). Sets
    compared with the 12-step full ranking.
usage: CFG=today extra.py   -> out/extra.json
"""

import json
import time

from tcommon import OUT, PLANS, Setup, load_truth, np, rp, sustainable, tails

CASES = ["demo", "widow72_FL", "torpedo_single"]
res = {"flips": {}, "cheap_rank": {}}

for case in CASES:
    s = Setup(case)
    need = s.target
    for bank in ("mc100", "s2002x200"):
        truth = load_truth(bank, case)
        a = np.load(f"{OUT}/rank_{bank}_{case}.npz")
        for w in PLANS:
            sr = a[f"{w}_S3_sustain"]
            ok_r = a[f"{w}_success"]
            ok_o = truth[f"{w}_success"]
            flips = np.flatnonzero(ok_o & ~ok_r)
            rev = np.flatnonzero(~ok_o & ok_r)
            pct = np.argsort(np.argsort(sr)) / (len(sr) - 1)
            x = float(np.max(1 - sr[flips] / need)) if len(flips) else 0.0
            band = np.flatnonzero((sr < need) & (sr >= need * (1 - x))) if len(flips) else np.array([], int)
            res["flips"][f"{case}/{bank}/{w}"] = {
                "n_paths": int(len(sr)), "owl_only_funded": int(len(flips)), "replay_only_funded": int(len(rev)),
                "flip_s_r_over_need": [round(float(v), 4) for v in sr[flips] / need],
                "flip_rank_percentile": [round(float(v), 3) for v in pct[flips]],
                "band_x": round(x, 4), "paths_in_band": int(len(band)),
                "band_paths_share": round(len(band) / len(sr), 3)}
    # (b) cheaper ranking at 1,000 paths
    R = s.rates("s1001x1000")
    for w in PLANS:
        P = s.P[w]
        t = time.perf_counter()
        full = sustainable(P, R, hi_mult=4.0, iters=12)
        t_full = time.perf_counter() - t
        b_full, t_top_full = tails(full)
        k = len(b_full)
        t = time.perf_counter()
        run = rp.replay(P, R, mode="fallback")
        ok = run["success"]
        t_succ = time.perf_counter() - t
        # bottom: failing-path bisection, 10 steps on [0, need] (what the figures already run)
        t = time.perf_counter()
        fail = np.flatnonzero(~ok)
        lo, hi = np.zeros(len(fail)), np.full(len(fail), need)
        for _ in range(10):
            mid = 0.5 * (lo + hi)
            g = rp.replay(P, R[fail], need_real=mid)["success"]
            lo, hi = np.where(g, mid, lo), np.where(g, hi, mid)
        t_bottom = time.perf_counter() - t
        bottom = np.sort(fail[np.argsort(lo, kind="stable")[:k]])
        # top: 2k funded paths with the highest terminal wealth, 10 steps on [need, 4 need]
        t = time.perf_counter()
        wealth = np.where(ok, run["bequest_real"], -np.inf)
        cand = np.argsort(wealth)[-2 * k:]
        lo, hi = np.full(len(cand), need), np.full(len(cand), 4 * need)
        for _ in range(10):
            mid = 0.5 * (lo + hi)
            g = rp.replay(P, R[cand], need_real=mid)["success"]
            lo, hi = np.where(g, mid, lo), np.where(g, hi, mid)
        t_top = time.perf_counter() - t
        top = np.sort(cand[np.argsort(lo, kind="stable")[-k:]])
        res["cheap_rank"][f"{case}/{w}"] = {
            "full12_s": round(t_full, 3), "success_replay_s": round(t_succ, 3),
            "bottom_failing10_s (already in the figures)": round(t_bottom, 3), "top_prefilter10_s": round(t_top, 3),
            "extra_cost_beyond_figures_s": round(t_top, 3),
            "bottom_same_as_full": int(len(set(bottom) & set(b_full))), "top_same_as_full": int(len(set(top) & set(t_top_full))), "k": int(k)}
    print(case, "done", flush=True)

with open(f"{OUT}/extra.json", "w") as f:
    json.dump(res, f, indent=1)
print(json.dumps(res, indent=1))
