"""Summarise out/rank.json into the report's tables (out/rank_table.txt)."""
import json
import numpy as np
r = json.load(open("out/rank.json"))
STATS = ["S3_sustain", "S7_hybrid", "S1_wealth", "S2_worst_ratio", "S2b_short", "S4_ret10", "S5_ret_all", "S6_pv_ratio"]
CASES = ["demo", "widow72_FL", "torpedo_single"]
print("Against Owl truth (mc100 and s2002x200; 3 cases x 2 plans x 2 banks = 12 rankings): mean [min]")
print(f"{'stat':15s} {'spearman':>16s} {'bot recall':>14s} {'top recall':>14s} {'bot gap %need':>16s} {'top gap %need':>16s} {'top heirs cap':>15s}")
for s in STATS:
    rows = [r[c][b][w][s] for c in CASES for b in ("mc100", "s2002x200") for w in ("base", "optimized")]
    f = lambda k, mx=False: (np.mean([x[k] for x in rows]), (np.max if mx else np.min)([x[k] for x in rows]))
    sp, br, tr, bg, tg, hc = f("spearman_vs_owl_spending"), f("bottom_recall"), f("top_recall"), f("bottom_mean_gap_pct_need", True), f("top_mean_gap_pct_need", True), f("top_heirs_capture")
    print(f"{s:15s} {sp[0]:7.4f} [{sp[1]:.4f}] {br[0]:6.2f} [{br[1]:.2f}] {tr[0]:6.2f} [{tr[1]:.2f}] {bg[0]:7.2f} [max {bg[1]:.2f}] {tg[0]:7.2f} [max {tg[1]:.2f}] {hc[0]:6.3f} [{hc[1]:.3f}]")
print("\nCross-plan stability, Jaccard(base set, optimized set), per case and bank: bottom/top")
print(f"{'stat':15s} " + " ".join(f"{c[:8]+'/'+b[:5]:>17s}" for c in CASES for b in ("mc100", "s2002x200", "s1001x1000")))
for s in STATS + ["owl_truth"]:
    cells = []
    for c in CASES:
        for b in ("mc100", "s2002x200", "s1001x1000"):
            st = r[c][b]["stability"].get(s)
            cells.append(f"{st['jaccard_bottom_base_vs_opt']:.2f}/{st['jaccard_top_base_vs_opt']:.2f}" if st else "-")
    print(f"{s:15s} " + " ".join(f"{x:>17s}" for x in cells))
print("\nAgreement with S3 on 1,000 paths (optimized plan), Jaccard bottom/top")
for s in STATS:
    print(f"{s:15s} " + " ".join(f"{r[c]['s1001x1000']['stability'][s]['jaccard_bottom_vs_S3_opt']:.2f}/{r[c]['s1001x1000']['stability'][s]['jaccard_top_vs_S3_opt']:.2f}" for c in CASES))
print("\nPer ranking (case bank plan): S3 bottom/top recall, S6 bottom/top recall, S7 top recall; replay vs owl success")
for c in CASES:
    for b in ("mc100", "s2002x200"):
        for w in ("base", "optimized"):
            x = r[c][b][w]
            print(f"{c:15s} {b:10s} {w:9s} S3 {x['S3_sustain']['bottom_recall']:.2f}/{x['S3_sustain']['top_recall']:.2f}  S6 {x['S6_pv_ratio']['bottom_recall']:.2f}/{x['S6_pv_ratio']['top_recall']:.2f}  S7top {x['S7_hybrid']['top_recall']:.2f} S1 {x['S1_wealth']['bottom_recall']:.2f}/{x['S1_wealth']['top_recall']:.2f} succ {x['replay_success']:.3f}/{x['owl_success']:.3f} owl tail mean %need {x['owl_bottom_mean_spend_pct_need']:.1f}/{x['owl_top_mean_spend_pct_need']:.1f}")
print("\nTiming (s): stats other than S3 / S3 16-step bisection on all paths")
for c in CASES:
    for b in ("mc100", "s2002x200", "s1001x1000"):
        print(c, b, {w: r[c][b][w]["timing_s"] for w in ("base", "optimized")})
