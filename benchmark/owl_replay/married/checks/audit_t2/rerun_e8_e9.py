"""Audit of the Tier 2 build: re-run E8 on 2 plans and E9 on 1 couple, plus per-person checks E9 does not gate.
Writes only checks/audit_t2/out/*.json (never the builder's checks/out files). Under the CPU lock."""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKS = os.path.dirname(HERE)
sys.path.insert(0, CHECKS)
os.environ.setdefault("OMP_NUM_THREADS", "1")

import mcommon as mc  # noqa: E402  (pins the date, sets paths)
import numpy as np  # noqa: E402

import grid  # noqa: E402

np.seterr(all="ignore")
OUT = os.path.join(HERE, "out")


def dump(name, obj):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, indent=1, default=float)


def e8_two():
    import e8_tiers

    res = {}
    for job in (("IV-1_r3", "optimized"), ("IV-1_r3@S2", "optimized")):
        t = time.perf_counter()
        row = e8_tiers.run(job)
        res[f"{job[0]} {job[1]}"] = row
        reps = [x for x in row["replays"].values() if "max_abs" in x]
        print("E8", job, "PASS" if row["pass"] else "FAIL", "replays", len(reps), "worst", row["worst"],
              "view", row["view_reproduces_tier1"], "fig", row.get("figures_counters_v0", {}).get("pass"),
              "heirs_max", max(x["heirs_max_abs"] for x in reps),
              "succ_dis", sum(x["success_disagree"] for x in reps),
              "x_n max", max(x["max_abs"]["x_n"] for x in reps),
              "bal max", max(x["max_abs"]["bal_n"] for x in reps),
              round(time.perf_counter() - t, 1), "s", flush=True)
    return res


def per_person_owl(cid, w):
    """Owl-loop mean path: every per-person flow and balance against Owl's own per-person rows."""
    import cases2
    import e9_vcases as e9
    import rules2

    rs = cases2.load_run_setup2(cid)
    a = rs.plan_arrays[w]
    R = rs.R[w]
    P = R.P
    N = P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    psi, fix, _ = e9.owl_flows(a, P)
    with e9.owl_loop(P, psi, fix):
        o = rules2.replay_v2(R, mean, rules2.VARIANTS2["V0"], detail=True)
    x_err = np.abs(o["x_in_n"][0] - np.asarray(a["x_in"])[:, :N])
    w_err = np.abs(o["w_in_n"][0] - np.asarray(a["w_ijn"])[:, :, :N])
    d_err = np.abs(o["d_in_n"][0] - np.asarray(a["d_in"])[:, :N])
    b_err = np.abs(o["bal_in_n"][0] - np.asarray(a["b_ijn"])[:, :, : N + 1])
    nd = int(P.n_d)
    # eta split of the replay's deposits before n_d, survivor only after
    d = o["d_in_n"][0]
    tot = d.sum(0)
    pre = tot[:nd] > 1.0
    eta_obs = (d[1, :nd][pre] / tot[:nd][pre]) if pre.any() else np.array([])
    # RMD floor per person on the mean path
    b1 = o["bal_in_n"][0][:, 1, :N]
    rmd_short = np.max(np.maximum(0.0, P.rho * b1 - o["w_in_n"][0][:, 1, :]))
    # the year after n_d: deceased all zero
    dec_after = float(np.abs(o["bal_in_n"][0][int(P.i_d), :, nd:]).max()) if nd < N else 0.0
    return {"x_in_max_abs": float(x_err.max()), "w_ijn_max_abs_by_acct": [float(w_err[:, j].max()) for j in range(4)],
            "d_in_max_abs": float(d_err.max()), "b_ijn_max_abs": float(b_err.max()),
            "b_ijn_max_rel_pct": float((b_err / np.maximum(np.asarray(a["b_ijn"])[:, :, : N + 1].sum((0, 1))[None, None], 1)).max() * 100),
            "eta": float(P.eta), "deposit_share_p2_before_nd_min_max": ([float(eta_obs.min()), float(eta_obs.max())]
                                                                        if len(eta_obs) else None),
            "deposits_after_nd_on_deceased": float(d[int(P.i_d), nd:].sum()) if nd < N else 0.0,
            "rmd_short_max": float(rmd_short), "deceased_after_nd_max": dec_after,
            "n_d": nd, "i_d": int(P.i_d), "i_s": int(P.i_s)}


def e9_one(cid):
    import e9_vcases as e9

    out = {"mean_path": {}, "roth_early_blocked": {}, "per_person_owl_loop": {}}
    for w in ("optimized", "base"):
        row = e9.mean_path(cid, w)
        out["mean_path"][w] = row
        p, q = row["plain"], row["owl_loop"]
        print("E9", cid, w, "PASS" if row["pass"] else "FAIL", "plain", p["pass"], "conv", p["conv_max_abs_year_err"],
              "heirs", p["heirs_err_pct"], "| loop conv", q["conv_max_abs_year_err"], "heirs", q["heirs_err_pct"],
              "nd", q.get("survivor", {}).get("balance_err_pct"), "gates", q["gates"], flush=True)
        out["per_person_owl_loop"][w] = pp = per_person_owl(cid, w)
        print("   per person", pp, flush=True)
        for mult in (1.0, 1.3):
            out["roth_early_blocked"][f"{w} x{mult}"] = r = e9.blocked_counts(cid, w, mult)
            print("   blocked", w, mult, r["success"], r["roth_early_blocked"]["path_years"],
                  r["roth_early_blocked_binding"]["path_years"], flush=True)
    out["spouse_order"] = so = e9.spouse_order(cid)
    for k, v in so.items():
        print("   order", k, {kk: vv for kk, vv in v.items() if not isinstance(vv, list)}, flush=True)
    return out


def main():
    t0 = time.perf_counter()
    with grid.cpu_lock("audit tier2 E8/E9 rerun"):
        print("lock taken after", round(time.perf_counter() - t0, 1), "s", flush=True)
        res = {"e8": e8_two()}
        dump("rerun_e8.json", res["e8"])
        res["e9"] = e9_one("age_gap_couple")
        dump("rerun_e9_age_gap_couple.json", res["e9"])
    print("done", round(time.perf_counter() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
