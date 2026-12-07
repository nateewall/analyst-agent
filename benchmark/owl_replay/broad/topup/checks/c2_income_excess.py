"""Check (c, part 2): what drives topup_raised_income_over_cap, for V0, V6 and V7, on every ok case x both plans
x the 10 scenarios, mc100 (main replay, counters on). A hook around rules.rule_variant reads each year's
decisions (it changes nothing) and, under the same start-of-year view the counter uses, splits the excess
of ordinary income over max(cap target, income after the cap cut) into:
  over_cap  pre-tax top-up above the cap's room L (V7: slot B)     = O(end) - O(end without it)
  taxable   the taxable top-up (capital gains raise taxable Social Security; less interest lowers income)
                                                                    = O(without over_cap) - O(also without the taxable take)
  rest      what is left: pre-tax within L above the target (P1's solve residual, nonlinear Social Security)
Each path-year with an excess above $0.50 is put in one class: over_cap if that part is above $0.50, else
taxable if that part is above $0.50, else rest. Dollars are real (deflated by the path's price level).
Also counts, per variant, the shared fill's near-exhausted failing years (room left below the gap), with the
largest and total room left unspent (nominal $) and the smallest gap / room-left ratio.
Writes out/c2_income_excess.json. usage: flock <lock> python c2_income_excess.py
"""
import multiprocessing as mp
import sys
import time

sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/checks")
from tchk_common import PLANS, SCEN10, cases, np, ok_cases, rules, setup, write_json  # noqa: E402

ORIG = rules.rule_variant
TOL = rules.TOL
ACC = {}
KEYS = ("py", "py_excess", "usd_excess", "py_over_cap", "py_taxable", "py_rest", "usd_over_cap", "usd_taxable",
        "usd_rest", "py_taxable_take_lowered_income", "py_near_exhausted_short", "near_max_room_left_usd",
        "near_sum_room_left_usd", "near_min_gap_over_room")
INIT = {"near_min_gap_over_room": float("inf")}
MERGE = {"near_max_room_left_usd": max, "near_min_gap_over_room": min}


def hooked(Y, s, V, track=False):
    w, x, info = ORIG(Y, s, V, track)
    if not track or not V.income_cap:
        return w, x, info
    a = ACC.setdefault(V.name, {k: INIT.get(k, 0.0) for k in KEYS})
    take, L = info["take"], info["L"]
    w_base = w - take
    over = take[:, 1] - np.minimum(take[:, 1], L)
    real = 1.0 / Y.g
    with Y.start_of_year_view():
        o_end = rules._ordinary_income(Y, w, x)
        w1 = w.copy()
        w1[:, 1] -= over
        o_a = rules._ordinary_income(Y, w1, x)
        w2 = w1.copy()
        w2[:, 0] = w_base[:, 0]
        o_b = rules._ordinary_income(Y, w2, x)
        o_cut = rules._ordinary_income(Y, w_base, x)
    ref = np.maximum(Y.R.O_plan[Y.n] * s, o_cut)
    exc = o_end - ref
    assert np.allclose(exc, info["income_excess"], rtol=0, atol=1e-6)
    m = exc > TOL
    c_over, c_tx, c_rest = o_end - o_a, o_a - o_b, o_b - ref
    k_over = m & (c_over > TOL)
    k_tx = m & ~k_over & (c_tx > TOL)
    k_rest = m & ~k_over & ~k_tx
    a["py"] += len(m)
    a["py_excess"] += int(m.sum())
    a["usd_excess"] += float(np.sum(np.where(m, exc, 0.0) * real))
    a["py_over_cap"] += int(k_over.sum())
    a["py_taxable"] += int(k_tx.sum())
    a["py_rest"] += int(k_rest.sum())
    a["usd_over_cap"] += float(np.sum(np.where(m, c_over, 0.0) * real))
    a["usd_taxable"] += float(np.sum(np.where(m, c_tx, 0.0) * real))
    a["usd_rest"] += float(np.sum(np.where(m, c_rest, 0.0) * real))
    a["py_taxable_take_lowered_income"] += int(np.sum((take[:, 0] > rules.EPS) & (c_tx < -TOL)))
    c0 = Y.cash(w, x, 0.0)[0]
    left_room = info["rooms"].sum(axis=1) - info["E"]
    tol = np.broadcast_to(Y.tol, Y.need.shape)
    near = (left_room > 1e-6) & (c0 < Y.need - tol) & (left_room < Y.need - c0 - tol)
    a["py_near_exhausted_short"] += int(np.sum(near))
    if near.any():
        a["near_max_room_left_usd"] = max(a["near_max_room_left_usd"], float(left_room[near].max()))
        a["near_sum_room_left_usd"] += float(left_room[near].sum())
        a["near_min_gap_over_room"] = min(a["near_min_gap_over_room"],
                                          float(np.min((Y.need - c0)[near] / left_room[near])))
    return w, x, info


rules.rule_variant = hooked


def work(cid):
    ACC.clear()
    rs = setup(cid)
    for sc in SCEN10:
        rates, R, _ = cases.scenario_inputs(rs, sc, "mc100")
        for plan in PLANS:
            for vn in ("V0", "V6", "V7"):
                C = rules.Counters(len(rates), R[plan].P.N)
                rules.replay_v(R[plan], rates, rules.VARIANTS[vn], rules.PRIMARY, C=C)
    return cid, {k: dict(v) for k, v in ACC.items()}


def main():
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4) as pool:
        res = pool.map(work, ok_cases(), chunksize=1)
    tot = {}
    by_group = {}
    for cid, acc in res:
        grp = cid.split("_r")[0] if cid[:3] in ("BU-", "IV-") else "vcases"
        for vn, a in acc.items():
            for dest in (tot.setdefault(vn, {k: INIT.get(k, 0.0) for k in KEYS}),
                         by_group.setdefault(grp, {}).setdefault(vn, {k: INIT.get(k, 0.0) for k in KEYS})):
                for k in KEYS:
                    dest[k] = MERGE[k](dest[k], a[k]) if k in MERGE else dest[k] + a[k]

    def finish(a):
        a = {k: (round(v, 6) if k.startswith("near_") else round(v, 2) if k.startswith("usd") else int(v))
             if np.isfinite(v) else None for k, v in a.items()}
        a["pct_py_excess"] = round(100 * a["py_excess"] / a["py"], 3)
        return a

    out = {"note": "main replay, mc100, 52 ok cases x 2 plans x 10 scenarios; real dollars",
           "totals": {vn: finish(a) for vn, a in tot.items()},
           "by_group": {g: {vn: finish(a) for vn, a in d.items()} for g, d in by_group.items()},
           "wall_s": round(time.perf_counter() - t0, 1)}
    print(write_json("c2_income_excess.json", out))
    for vn, a in out["totals"].items():
        print(vn, a)


if __name__ == "__main__":
    main()
