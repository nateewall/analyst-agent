"""Tables for parts 3, 4 and 5 from out/tail_*.json, out/measures_*.json and out/latency_*.json.

usage: summarize.py   -> printed (saved as out/summary.txt by the caller)
"""

import glob
import json
import os

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def load(p):
    return json.load(open(p))


print("=== Part 3: tail check wall time (both plans; Owl maxSpending on every tail path + maxBequest on the tail paths Owl funds)")
print(f"{'cfg':6s} {'bank':11s} {'case':15s} {'reps':>4s} {'tail both s':>12s} {'[min,max]':>16s} {'solves':>8s} {'s/solve':>8s} {'base s':>7s} {'opt s':>7s} {'rank s':>7s} {'loop it':>7s}")
for p in sorted(glob.glob(f"{OUT}/tail_*.json")):
    name = os.path.basename(p)[5:-5]
    parts = name.split("_")
    cfg, bank = parts[0], parts[1]
    rest = "_".join(parts[2:])
    shock = None
    for sh in ("social_security_cut", "early_drop", "higher_inflation"):
        if rest.endswith(sh):
            shock, rest = sh, rest[: -len(sh) - 1]
    if shock:
        continue
    d = load(p)
    runs = d["runs"]
    tb = [r["tail_check_both_plans_s"] for r in runs]
    n = sum(r[w]["owl_spending_solves"] + r[w]["owl_heirs_solves"] for r in runs[:1] for w in ("base", "optimized"))
    med = float(np.median(tb))
    rank = np.median([r["base"]["replay_rank_s"] + r["optimized"]["replay_rank_s"] for r in runs])
    it = runs[0]["optimized"].get("owl_loop_iters_median")
    print(f"{cfg:6s} {bank:11s} {rest:15s} {len(runs):4d} {med:12.2f} {('[%.2f,%.2f]' % (min(tb), max(tb))):>16s} {n:8d} {med / n:8.3f} "
          f"{np.median([r['base']['tail_check_s'] for r in runs]):7.2f} {np.median([r['optimized']['tail_check_s'] for r in runs]):7.2f} {rank:7.2f} {it}")

print("\n=== Part 3: F03 against today on the same tail paths (Owl values)")
for p in sorted(glob.glob(f"{OUT}/tail_F03_*.npz")):
    q = p.replace("tail_F03_", "tail_today_")
    if not os.path.exists(q):
        continue
    a, b = np.load(p), np.load(q)
    row = []
    for w in ("base", "optimized"):
        idx = np.union1d(a[f"{w}_bottom"], a[f"{w}_top"])
        so_f, so_t = a[f"{w}_s_o"][idx], b[f"{w}_s_o"][idx]
        hf, ht = a[f"{w}_heirs_o"][idx], b[f"{w}_heirs_o"][idx]
        rel = (so_f - so_t) / so_t
        hm = ht > 0
        hrel = (hf[hm] - ht[hm]) / ht[hm] if hm.any() else np.array([0.0])
        flips = int(np.sum(a[f"{w}_owl_funded_mask"][idx] != b[f"{w}_owl_funded_mask"][idx]))
        row.append(f"{w}: spend rel diff median {np.median(rel) * 100:+.3f}% min {rel.min() * 100:+.3f}% max {rel.max() * 100:+.3f}%; "
                   f"heirs rel diff median {np.median(hrel) * 100:+.3f}% min {hrel.min() * 100:+.3f}%; funded flips {flips}")
    print(os.path.basename(p)[9:-4], " | ".join(row))

print("\n=== Part 4: advisor shocks (demo), F03 unless noted")
for shock in ("none", "social_security_cut", "early_drop", "higher_inflation"):
    for cfg in ("F03", "today"):
        for bank in ("mc100", "s1001x1000"):
            tag = f"{cfg}_{bank}_demo" + ("" if shock == "none" else f"_{shock}")
            p = f"{OUT}/tail_{tag}.json"
            if not os.path.exists(p):
                continue
            d = load(p)
            r0 = d["runs"][0]
            mpath = f"{OUT}/measures_{cfg}" + ("" if shock == "none" else f"_{shock}") + ".json"
            m = load(mpath).get("demo", {}).get(bank) if os.path.exists(mpath) else None
            tb = [r["tail_check_both_plans_s"] for r in d["runs"]]
            for w in ("base", "optimized"):
                x = r0[w]
                line = (f"{shock:20s} {cfg:5s} {bank:11s} {w:9s} replay: succ {x['replay_success']:.3f} p10 {x['replay_p10_sustainable']:8.0f} "
                        f"heirs {x['replay_median_heirs']:9.0f} rank {x['replay_rank_s']:.2f}s | owl tails {x['owl_spending_solves']}+{x['owl_heirs_solves']} "
                        f"{x['tail_check_s']:.2f}s")
                if m:
                    mm = m[w]
                    line += (f" | ES_r {mm['ES_r_pct']:.1f} ES_o {mm['ES_o_pct']:.1f} REC_B {mm['REC_B_pts']:.2f} SR_B {mm['SR_B']:.2f} "
                             f"SF_o {mm['SF_o_pts']:.1f} HEAD_T {mm['HEAD_T_pct']:.1f} LS_T {mm['LS_T_pts']:.2f} LB_T {mm['LB_T_dollars']:.0f} ({mm['LB_T_share']})")
                print(line)
            print(f"{'':20s} {cfg:5s} {bank:11s} both plans tail check median {np.median(tb):.2f}s over {len(tb)} reps")

print("\n=== Part 5: latency (engine time, imports excluded)")
for p in sorted(glob.glob(f"{OUT}/latency_*.json")):
    d = load(p)
    print(os.path.basename(p), "import", d["import_s"], "reps", d["reps"], json.dumps(d["median"]), d["tail_solves"])
    print("   figures optimized:", {k: round(v, 4) for k, v in d["figures"]["optimized"].items()})
    print("   figures base:     ", {k: round(v, 4) for k, v in d["figures"]["base"].items()})
