"""Part 1: how to pick the tails. Candidate ranking statistics against Owl's own per-path
ranking (the rules agent's truth: Owl's hindsight maxSpending per path, CFG=today), and the
stability of the selected sets across plans.

usage: CFG=today rank.py   -> out/rank.json, out/rank_<bank>_<case>.npz (per-path statistics)
"""

import json
import time

from tcommon import OUT, PLANS, Setup, jaccard, load_truth, np, spearman, stats, sustainable, tails

CASES = ["demo", "widow72_FL", "torpedo_single"]
BANKS = ["mc100", "s2002x200", "s1001x1000"]
STATS = ["S1_wealth", "S2_worst_ratio", "S2b_short", "S3_sustain", "S7_hybrid", "S4_ret10", "S5_ret_all", "S6_pv_ratio"]


def hybrid(st, sr):
    """S7: bottom by sustainable spending (failing paths only, what the cheap bisection already
    computes for the figures), top by terminal wealth (free from the success replay).
    Funded paths rank above failing ones."""
    return np.where(st["success"], 1e9 + st["wealth_real"], sr)


res = {}
for case in CASES:
    s = Setup(case)
    need = s.target
    for bank in BANKS:
        R = s.rates(bank)
        truth = load_truth(bank, case)
        arrays, sets = {}, {}
        for w in PLANS:
            P = s.P[w]
            t = time.perf_counter()
            st = stats(P, R)
            t_stats = time.perf_counter() - t
            t = time.perf_counter()
            sr = sustainable(P, R, hi_mult=4.0, iters=16)
            t_sr = time.perf_counter() - t
            st["S3_sustain"] = sr
            st["S7_hybrid"] = hybrid(st, sr)
            for k in STATS + ["success", "wealth_real", "short_years", "worst_ratio", "first_fail"]:
                arrays[f"{w}_{k}"] = st[k]
            row = {"replay_success": float(st["success"].mean()), "timing_s": {"stats_all_but_S3": round(t_stats, 3), "S3_bisection16": round(t_sr, 3)}}
            if truth is not None:
                so = truth[f"{w}_spending"]
                heirs = truth[f"{w}_heirs"]
                bo, to = tails(so)
                _, th = tails(heirs)
                row["owl_success"] = float(truth[f"{w}_success"].mean())
                row["owl_bottom_mean_spend_pct_need"] = float(so[bo].mean() / need * 100)
                row["owl_top_mean_spend_pct_need"] = float(so[to].mean() / need * 100)
            for name in STATS:
                v = st[name]
                b, tp = tails(v)
                sets[(w, name)] = (b, tp)
                m = {}
                if truth is not None:
                    m["spearman_vs_owl_spending"] = round(spearman(v, so), 4)
                    m["bottom_recall"] = round(len(set(b) & set(bo)) / len(bo), 3)
                    m["top_recall"] = round(len(set(tp) & set(to)) / len(to), 3)
                    m["top_recall_vs_owl_heirs"] = round(len(set(tp) & set(th)) / len(th), 3)
                    # how far the selected set's Owl tail mean is from Owl's own tail mean (pct of need)
                    m["bottom_mean_gap_pct_need"] = round(float((so[b].mean() - so[bo].mean()) / need * 100), 3)
                    m["top_mean_gap_pct_need"] = round(float((so[to].mean() - so[tp].mean()) / need * 100), 3)
                    m["top_heirs_capture"] = round(float(heirs[tp].mean() / heirs[th].mean()), 4)
                    m["bottom_owl_funded"] = int(truth[f"{w}_success"][b].sum())
                m["bottom_replay_funded"] = int(st["success"][b].sum())
                row[name] = m
            res.setdefault(case, {}).setdefault(bank, {})[w] = row
        # stability across plans, and between statistics (vs S3)
        stab = {}
        for name in STATS:
            bb, tb = sets[("base", name)]
            bo_, to_ = sets[("optimized", name)]
            stab[name] = {"jaccard_bottom_base_vs_opt": round(jaccard(bb, bo_), 3), "jaccard_top_base_vs_opt": round(jaccard(tb, to_), 3),
                          "jaccard_bottom_vs_S3_opt": round(jaccard(bo_, sets[("optimized", "S3_sustain")][0]), 3),
                          "jaccard_top_vs_S3_opt": round(jaccard(to_, sets[("optimized", "S3_sustain")][1]), 3)}
        if truth is not None:
            for w2 in ("base", "optimized"):
                pass
            bo_b, to_b = tails(truth["base_spending"])
            bo_o, to_o = tails(truth["optimized_spending"])
            stab["owl_truth"] = {"jaccard_bottom_base_vs_opt": round(jaccard(bo_b, bo_o), 3), "jaccard_top_base_vs_opt": round(jaccard(to_b, to_o), 3)}
        res[case][bank]["stability"] = stab
        np.savez(f"{OUT}/rank_{bank}_{case}.npz", **arrays)
        print(case, bank, "done", flush=True)

with open(f"{OUT}/rank.json", "w") as f:
    json.dump(res, f, indent=1)

# compact table
for case in CASES:
    for bank in BANKS:
        for w in PLANS:
            row = res[case][bank][w]
            print(f"\n{case} {bank} {w} replay succ {row['replay_success']:.3f} owl {row.get('owl_success')}")
            for name in STATS:
                print(f"   {name:15s} {row[name]}")
        print("  stability", res[case][bank]["stability"])
