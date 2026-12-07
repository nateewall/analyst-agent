"""Diagnose the E7 S2 cells where Owl is infeasible with V0's decisions pinned: relax the pins in steps and bisect by
year. Owl solves (maxSpending, bequest floor 0, loop mode), each well under a second; run under the CPU lock."""
import copy
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc
import numpy as np
import grid
import rules
import e7_owl_pinned as e7


def setup(cid, w):
    grid.pin_date(mc.cases)
    e7._patch_owl()
    rs = mc.rs(cid)
    a = rs.plan_arrays[w]
    R = rs.R[w]
    N = R.P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    o = rules.replay_v(R, mean, e7.V0, rules.PRIMARY, detail=True)
    X, W, neg = e7.pins_for(a, R, o)
    hold = np.zeros(N, int) if R.P.holder is None else np.asarray(R.P.holder, int)
    return rs, a, R, o, X, W, hold, N


def solve(rs, a, X, W, seed):
    r = e7.owl_solve(rs, a, copy.deepcopy(X), W, seed, 0.0, None)
    return r["status"], (round(r["g0"] - rs.target, 2) if "g0" in r else None)


def widen(W, keys, d):
    W2 = dict(W)
    for k in keys:
        v = W2[k]
        lo, hi = (v, v) if not isinstance(v, tuple) else v
        W2[k] = (max(0.0, lo - d), hi + d)
    return W2


def main(cid, w):
    rs, a, R, o, X, W, hold, N = setup(cid, w)
    seed = o["med_n"][0]
    nd = int(a["n_d"])
    print(cid, w, "n_d", nd, "N", N, "holder", hold.tolist()[:nd + 2], "horizons", a["horizons"])
    nh = [k for k in W if k[0] != hold[k[2]] and e7._mid(W[k]) != 0.0]
    print("  non-holder nonzero pins:", {k: W[k] for k in nh}, "X nonholder:",
          {(i, n): X[i, n] for n in range(N) for i in range(X.shape[0]) if i != hold[n] and X[i, n] != 0})
    print("  as built:", solve(rs, a, X, W, seed))
    Wn = {k: v for k, v in W.items() if not (k[0] != hold[k[2]])}
    print("  non-holder withdrawals free:", solve(rs, a, X, Wn, seed))
    for d in (0.05, 1.0, 100.0):
        print(f"  all pins widened +-{d}:", solve(rs, a, X, widen(W, list(W), d), seed))
    print("  no withdrawal pins:", solve(rs, a, X, {}, seed))
    # bisect: pin withdrawals only in years < k
    lo, hi = 0, N
    while hi - lo > 1:
        mid = (lo + hi) // 2
        st, _ = solve(rs, a, X, {k: v for k, v in W.items() if k[2] < mid}, seed)
        if st == "solved":
            lo = mid
        else:
            hi = mid
    k = lo
    print("  withdrawal pins in years < k feasible up to k =", k, "-> first bad year", k)
    yr = {kk: W[kk] for kk in W if kk[2] == k}
    print("  pins in year", k, {kk: v for kk, v in yr.items() if e7._mid(v) != 0.0})
    base = {kk: v for kk, v in W.items() if kk[2] < k}
    for kk in sorted(yr):
        trial = dict(base)
        trial.update({q: yr[q] for q in yr if q != kk})
        st, g = solve(rs, a, X, trial, seed)
        if st == "solved":
            print("   freeing", kk, "(pin", W[kk], ") makes year", k, "feasible; g0-need", g)
    # balances in that year
    for i in range(X.shape[0]):
        print(f"   Owl plan b_ijn[{i}, :, {k}]", np.round(a["b_ijn"][i, :, k], 2).tolist() if "b_ijn" in a else "?",
              " w_ijn", np.round(a["w_ijn"][i, :, k], 2).tolist(), " x", round(float(a["x_in"][i, k]), 2))
    print("   V0 household w_n", np.round(o["w_n"][0][:, k], 2).tolist(), " x", round(float(o["x_n"][0][k]), 2),
          " bal", np.round(o["bal_n"][0][:, k], 2).tolist() if o["bal_n"].ndim == 3 else "")


if __name__ == "__main__":
    for x in sys.argv[1:]:
        main(*x.split())
