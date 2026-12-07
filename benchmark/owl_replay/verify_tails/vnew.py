"""Verifier: a case or bank the tails agent did not use.

usage: [CFG=F03] vnew.py <case> <bank> [--truth]
  CFG unset/today: Owl as committed (vpatch is NOT imported).  CFG=F03: imports vpatch first.
  --truth: also run OwlCore.simulate unchanged on every path for both plans (ground truth),
           saved to out/vtruth_<bank>_<case>.npz; otherwise that file is loaded if present.

Per plan: replay S3 ranking (12 steps on [0, 4 need], as the tails agent times it), tails,
the tail check (maxSpending on the 2k tail paths, maxBequest at the need on those Owl funds),
timed with perf_counter (imports and setup excluded); then recall against Owl's own tails,
the R0 tail measures, flips and the band, when truth exists.
Output: out/vnew_<cfg>_<bank>_<case>.json
"""

import os
import sys

CFG = os.environ.get("CFG", "today")
if CFG != "today":
    sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/damping/verify")
    import vpatch  # noqa: F401  installs CFG on Owl and the adapter

import json  # noqa: E402
import time  # noqa: E402

from scipy.stats import spearmanr  # noqa: E402
from vsetup import OUT, OWL_SIMULATOR_CARRY, Case, k_tails, my_sustainable, np, rp  # noqa: E402

CASE, BANK = sys.argv[1], sys.argv[2]
DO_TRUTH = "--truth" in sys.argv

t_setup = time.perf_counter()
c = Case(CASE)
core, need = c.core, c.need
bank = c.bank(BANK)
R = c.rates(BANK)
t_setup = time.perf_counter() - t_setup
out = {"case": CASE, "bank": BANK, "cfg": CFG, "need": need, "n_paths": len(R), "setup_s": round(t_setup, 2)}
tpath = f"{OUT}/vtruth_{BANK}_{CASE}.npz"
truth = None
if DO_TRUTH:
    truth = {}
    for w in ("base", "optimized"):
        t = time.perf_counter()
        res = core.simulate(c.strat[w], c.scenario, bank, OWL_SIMULATOR_CARRY)
        out[f"truth_{w}_s"] = round(time.perf_counter() - t, 2)
        out[f"truth_{w}_figures"] = res.figures
        for k in ("spending", "success", "net_to_heirs"):
            truth[f"{w}_{k}"] = res.per_path[k]
    np.savez(tpath, **truth)
elif os.path.exists(tpath):
    truth = dict(np.load(tpath))

tail_total = 0.0
for w in ("base", "optimized"):
    P = c.P[w]
    rec = {}
    t = time.perf_counter()
    run = rp.replay(P, R, mode="fallback")
    sr12 = np.zeros(len(R))
    lo, hi = np.zeros(len(R)), np.full(len(R), 4 * P.need_real)
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        ok = rp.replay(P, R, mode="fallback", need_real=mid)["success"]
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    sr12 = lo
    B12, T12 = k_tails(sr12)
    rec["replay_rank_s"] = round(time.perf_counter() - t, 3)
    idx = np.union1d(B12, T12)
    t0 = time.perf_counter()
    template = core.build(c.scenario)
    core.pins(c.strat[w], OWL_SIMULATOR_CARRY)(template)
    so_t = np.array([v or 0.0 for v in core._many(template, list(R[idx]), "maxSpending", core._spending_options())])
    funded = idx[so_t >= need * (1 - 1e-6)]
    beq = core._many(template, list(R[funded]), "maxBequest", core._bequest_options())
    rec["tail_check_s"] = round(time.perf_counter() - t0, 3)
    tail_total += time.perf_counter() - t0
    rec["solves"] = [int(len(idx)), int(len(funded))]
    ho_t = np.zeros(len(R))
    ho_t[funded] = [b or 0.0 for b in beq]
    ok_r = run["success"]
    hr = np.where(ok_r, run["bequest_real"], 0.0)
    sr = my_sustainable(P, R, hi_mult=4.0, iters=20)  # finer s_r for the measures
    B, T = k_tails(sr)
    rec["sets_12_vs_20_same"] = [int(len(set(B) & set(B12))), int(len(set(T) & set(T12))), int(len(B))]
    rec["replay_success"] = float(ok_r.mean())
    rec["replay_p10"] = float(np.quantile(sr12, 0.10))
    rec["max_sr_over_need"] = float(sr.max() / need)
    rec["tail_owl_funded_bottom"] = int(np.sum(so_t[np.isin(idx, B12)] >= need * (1 - 1e-6)))
    # measures on the 12-step sets with Owl tail values (as the tails agent does)
    so_full = np.full(len(R), np.nan)
    so_full[idx] = so_t
    m = {"ES_r": 100 * sr[B12].mean() / need, "ES_o": 100 * so_full[B12].mean() / need}
    m["REC_B"] = m["ES_o"] - m["ES_r"]
    m["SF_o"] = 100 * float(np.mean(np.clip(1 - so_full[B12] / need, 0, None)))
    m["SF_r"] = 100 * float(np.mean(np.clip(1 - sr[B12] / need, 0, None)))
    m["AVOID_B"] = 1 - m["SF_o"] / m["SF_r"] if m["SF_r"] > 0 else None
    m["SR_B"] = float(np.mean(~ok_r[B12] & (so_full[B12] >= need * (1 - 1e-6))))
    m["HEAD_T"] = 100 * (sr[T12].mean() / need - 1)
    m["LS_T"] = 100 * float(((so_full[T12] - sr[T12]) / need).mean())
    m["LB_T_usd"] = float((ho_t[T12] - hr[T12]).mean())
    m["LB_T_share"] = float((ho_t[T12] - hr[T12]).sum() / ho_t[T12].sum()) if ho_t[T12].sum() > 0 else None
    m["top_h_o_below_h_r"] = int(np.sum(ho_t[T12] < hr[T12]))
    rec["measures"] = m
    if truth is not None:
        so, ho, ok_o = truth[f"{w}_spending"], truth[f"{w}_net_to_heirs"], truth[f"{w}_success"].astype(bool)
        Bo, To = k_tails(so)
        rec["owl_success"] = float(ok_o.mean())
        rec["tail_vs_truth_max_abs_spend"] = float(np.max(np.abs(so_t - so[idx])))
        rec["tail_vs_truth_max_abs_heirs"] = float(np.max(np.abs(ho_t[funded] - ho[funded]))) if len(funded) else 0.0
        rec["spearman_S3"] = float(spearmanr(sr, so).statistic)
        rec["recall_S3_12"] = [len(set(B12) & set(Bo)) / len(Bo), len(set(T12) & set(To)) / len(To)]
        rec["recall_S3_20"] = [len(set(B) & set(Bo)) / len(Bo), len(set(T) & set(To)) / len(To)]
        rec["bottom_gap_pts"] = float(100 * (so[B12].mean() - so[Bo].mean()) / need)
        rec["top_gap_pts"] = float(100 * (so[To].mean() - so[T12].mean()) / need)
        # S6 market-only statistic, own implementation
        N = P.N
        tau = R[:, :N, :]
        wgt = P.b0 / P.b0.sum()
        mix = np.einsum("j,jkn->kn", wgt, P.alpha)
        rr = (1 + np.einsum("kn,pnk->pn", mix, tau)) / (1 + tau[:, :, 3]) - 1
        disc = np.concatenate([np.ones((len(R), 1)), np.cumprod(1 / (1 + rr[:, :-1]), axis=1)], axis=1)
        pv = disc @ np.clip(need * P.xi / P.xi[0] - P.zeta, 0, None)
        s6 = (P.b0[0] + 0.8 * P.b0[1] + P.b0[2] + P.b0[3]) / pv
        B6, T6 = k_tails(s6)
        rec["recall_S6"] = [len(set(B6) & set(Bo)) / len(Bo), len(set(T6) & set(To)) / len(To)]
        fl = np.flatnonzero(ok_o & ~ok_r)
        pct = np.argsort(np.argsort(sr)) / (len(sr) - 1)
        rec["flips"] = int(len(fl))
        rec["reverse_flips"] = int(np.sum(~ok_o & ok_r))
        rec["flip_sr_over_need"] = [round(float(v), 4) for v in sr[fl] / need]
        rec["flip_pct"] = [round(float(v), 3) for v in pct[fl]]
        for x in (0.02, 0.025, 0.03):
            band = (~ok_r) & (sr >= need * (1 - x))
            rec[f"band{x}"] = [int(band.sum()), int((band & ok_o).sum()), float((ok_r | (band & ok_o)).mean())]
        mid = np.setdiff1d(np.arange(len(sr)), np.union1d(B12, T12))
        rec["GAP_mid"] = 100 * float(np.median((so[mid] - sr[mid]) / need))
        rec["paths_s_o_below_s_r"] = int(np.sum(so < sr * (1 - 1e-3)))
    out[w] = rec
    print(CFG, BANK, CASE, w, json.dumps(rec, default=float), flush=True)
out["tail_check_both_s"] = round(tail_total, 3)
if truth is not None:
    Bb, Tb = k_tails(truth["base_spending"])
    Bo_, To_ = k_tails(truth["optimized_spending"])
    out["owl_tails_jaccard_base_vs_opt"] = [len(set(Bb) & set(Bo_)) / len(set(Bb) | set(Bo_)),
                                             len(set(Tb) & set(To_)) / len(set(Tb) | set(To_))]
print("tail check both plans", out["tail_check_both_s"], "s", out.get("owl_tails_jaccard_base_vs_opt"))
with open(f"{OUT}/vnew_{CFG}_{BANK}_{CASE}.json", "w") as f:
    json.dump(out, f, indent=1, default=float)
