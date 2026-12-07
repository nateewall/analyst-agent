"""Verifier re-computation of the tails report's part 1 and part 2 (R0) on the 12 truth cells,
with an own bisection (20 steps on [0, 3 need]) and own measure code; no Owl path solves.

usage: vcheck.py  -> out/vcheck.json
"""

import json
import time

from scipy.stats import spearmanr
from vsetup import OUT, TAILS_OUT, TRUTH, Case, k_tails, market, my_sustainable, np, rp

CASES = ["demo", "widow72_FL", "torpedo_single"]
BANKS = ["mc100", "s2002x200"]
res = {"cells": {}, "zeta": {}}
flip_all = []
t0 = time.perf_counter()
for case in CASES:
    c = Case(case)
    need = c.need
    # Social Security arrays: solved plan vs a fresh build, and the cut scenario's build
    zb = c.core.build(c.scenario).zeta_in[0, : c.P["base"].N]
    zc = c.core.build(market.owl_library().resolve("social_security_cut")).zeta_in[0, : c.P["base"].N]
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = np.where(zb > 0, zc / zb, np.nan)
    res["zeta"][case] = {
        "solved_vs_build_max_abs": float(max(np.max(np.abs(c.P[w].zeta - zb)) for w in c.P)),
        "cut_ratio_unique": sorted(set(np.round(ratio[np.isfinite(ratio)], 4).tolist())),
        "first_cut_year_index": int(np.argmax(np.isfinite(ratio) & (ratio < 0.999))) if np.any(ratio < 0.999) else None,
        "year0": int(c.plan["base"].year_n[0]),
    }
    for bank in BANKS:
        R = c.rates(bank)
        truth = dict(np.load(f"{TRUTH}/truth_{bank}_{case}.npz"))
        theirs = np.load(f"{TAILS_OUT}/rank_{bank}_{case}.npz")
        mt = json.load(open(f"{TAILS_OUT}/measures_today.json"))[case][bank]
        cell = {}
        bo_o = {}
        for w in ("base", "optimized"):
            P = c.P[w]
            sr = my_sustainable(P, R)
            run = rp.replay(P, R, mode="fallback")
            ok_r = run["success"]
            hr = np.where(ok_r, run["bequest_real"], 0.0)
            so, ho, ok_o = truth[f"{w}_spending"], truth[f"{w}_heirs"], truth[f"{w}_success"]
            B, T = k_tails(sr)
            Bo, To = k_tails(so)
            bo_o[w] = (Bo, To)
            tB, tT = k_tails(theirs[f"{w}_S3_sustain"])
            m = {
                "max_abs_sr_vs_theirs_pct_need": float(100 * np.max(np.abs(sr - theirs[f"{w}_S3_sustain"])) / need),
                "B_same_as_theirs": bool(set(B) == set(tB)), "T_same_as_theirs": bool(set(T) == set(tT)),
                "replay_success": float(ok_r.mean()), "theirs_replay_success": float(theirs[f"{w}_success"].mean()),
                "owl_success": float(ok_o.mean()),
                "spearman": float(spearmanr(sr, so).statistic),
                "bottom_recall": len(set(B) & set(Bo)) / len(Bo), "top_recall": len(set(T) & set(To)) / len(To),
                "ES_r": 100 * sr[B].mean() / need, "ES_o": 100 * so[B].mean() / need,
                "REC_B": 100 * (so[B] - sr[B]).mean() / need, "REC_B_usd": float((so[B] - sr[B]).mean()),
                "SR_B": float(np.mean(~ok_r[B] & ok_o[B])),
                "SF_r": 100 * float(np.mean(np.clip(1 - sr[B] / need, 0, None))),
                "SF_o": 100 * float(np.mean(np.clip(1 - so[B] / need, 0, None))),
                "HEAD_T": 100 * (sr[T].mean() / need - 1), "LS_T": 100 * float(((so[T] - sr[T]) / need).mean()),
                "LB_T_usd": float((ho[T] - hr[T]).mean()), "LB_T_share": float((ho[T] - hr[T]).sum() / ho[T].sum()),
                # paths where the replay beats Owl's hindsight optimum (upper-bound check)
                "paths_s_o_below_s_r": int(np.sum(so < sr * (1 - 1e-3))),
                "min_rel_s_o_minus_s_r": float(np.min((so - sr) / sr)),
                "top_paths_h_o_below_h_r": int(np.sum(ho[T] < hr[T])),
                "min_top_rel_h_o_minus_h_r": float(np.min((ho[T] - hr[T]) / np.maximum(hr[T], 1))),
            }
            m["AVOID_B"] = 1 - m["SF_o"] / m["SF_r"]
            mid = np.setdiff1d(np.arange(len(sr)), np.union1d(B, T))
            m["GAP_mid"] = 100 * float(np.median((so[mid] - sr[mid]) / need))
            # differences against the tails agent's measures_today.json
            mine2theirs = {"ES_r": "ES_r_pct", "ES_o": "ES_o_pct", "REC_B": "REC_B_pts", "SF_o": "SF_o_pts",
                           "AVOID_B": "AVOID_B", "HEAD_T": "HEAD_T_pct", "LS_T": "LS_T_pts", "LB_T_share": "LB_T_share",
                           "GAP_mid": "GAP_mid_pts", "SR_B": "SR_B"}
            m["diff_vs_theirs"] = {k: round(float(m[k] - mt[w][v]), 4) for k, v in mine2theirs.items()}
            # flips: Owl funds, replay fails
            fl = np.flatnonzero(ok_o & ~ok_r)
            rv = np.flatnonzero(~ok_o & ok_r)
            pct = np.argsort(np.argsort(sr)) / (len(sr) - 1)
            m["flips"] = int(len(fl))
            m["reverse_flips"] = int(len(rv))
            m["flip_sr_over_need"] = [round(float(v), 4) for v in sr[fl] / need]
            m["flip_pct"] = [round(float(v), 3) for v in pct[fl]]
            for x in (0.02, 0.025, 0.03):
                band = (~ok_r) & (sr >= need * (1 - x))
                m[f"band{x}_n"] = int(band.sum())
                m[f"band{x}_caught"] = int((band & ok_o & ~ok_r).sum())
                m[f"band{x}_success"] = float((ok_r | (band & ok_o)).mean())
            flip_all += list(sr[fl] / need)
            cell[w] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()}
        jb = len(set(bo_o["base"][0]) & set(bo_o["optimized"][0])) / len(set(bo_o["base"][0]) | set(bo_o["optimized"][0]))
        jt = len(set(bo_o["base"][1]) & set(bo_o["optimized"][1])) / len(set(bo_o["base"][1]) | set(bo_o["optimized"][1]))
        cell["owl_tails_jaccard_base_vs_opt"] = [jb, jt]
        res["cells"][f"{case}/{bank}"] = cell
        print(case, bank, json.dumps({w: {k: cell[w][k] for k in ("spearman", "bottom_recall", "top_recall", "ES_r", "ES_o", "REC_B", "LB_T_share", "flips", "diff_vs_theirs")} for w in ("base", "optimized")}), flush=True)
res["n_flips"] = len(flip_all)
res["flip_range"] = [float(min(flip_all)), float(max(flip_all))] if flip_all else None
res["wall_s"] = time.perf_counter() - t0
with open(f"{OUT}/vcheck.json", "w") as f:
    json.dump(res, f, indent=1, default=float)
print("zeta", json.dumps(res["zeta"]))
print("flips", res["n_flips"], res["flip_range"])
