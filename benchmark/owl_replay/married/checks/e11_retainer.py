"""Check E11 (married/design.md E): the Roth retainer floor (tracking only; owner: tracked and reported, not
enforced).

Cells: IV-1 r0-r7 under every pilot arm (M1, S2, S2-60, S1, the single version, xmax 167), both plans. No Owl
solve: the cached setups.
1. On the plan's rates, at the plan's own conversions: the replay's floor F_n (rules.roth_floor, with the
   holder of each year) equals the right-hand side of Owl's roth_maturation row for that holder, written here
   from Owl's formula (plan.py _add_roth_maturation_constraints): sum over dn = 1..4 of x[i, n - dn] times
   the product of Tau1_in[i, k] = 1 + sum_k alpha_ijkn[i, 2, k, n] tau_kn[k, n] over the years between,
   plus past conversions at 1.10 (none in these records: R.roth_x_past is zero; no contributions, asserted by
   params_from_plan). The floor is fed the holder's own conversions; Owl's S2 plans also convert p2's $1
   pre-tax token in year 0 (p2 not yet the holder), which the replay never holds: reported apart (non-holder
   conversions, at most the $10 holder threshold; the non-holder's right-hand side stays token-sized).
   Bar: within $1 a year.
2. Owl's own plan satisfies its rows: b_ijn[i, 2, n] - w_ijn[i, 2, n] - RHS_i[n] >= -$1 for every person and
   year of their horizon (reported, the slack's minimum).
3. On the mean path (V0, primary settings): roth_retainer_breach path-years and dollars, and the largest
   yearly gap (F_n - (b_R - w_R), where a Roth withdrawal is made) in real dollars. Bar: every yearly gap
   under $25 (design: "stays at 0, apart from gaps under $25 a year").
(audit round 1) --probe: the probe setups instead (cases/manifest_probe.json). Output e11_retainer_probe.json.
usage: e11_retainer.py [--probe]
Output: checks/out/e11_retainer.json (e11_retainer_probe.json)
"""

import sys

import mcommon as mc
import numpy as np

import grid_married as gm
import rules

V0 = rules.VARIANTS["V0"]
ARMS = ("M1", "S2", "S2-60", "S1", "single", "xmax167")
FLOOR_BAR = 1.0
SLACK_BAR = -1.0
GAP_BAR = 25.0
TOKEN = 10.0  # rb.holders' non-holder threshold (the S2 token is $1)


def owl_rhs(a, N):
    """RHS_i[n] of Owl's roth_maturation rows from the plan arrays (no past conversions, no contributions)."""
    I = int(a["N_i"])
    tau = a["tau_kn"][:, :N]
    Tau1 = 1 + np.sum(a["alpha_ijkn"][:, 2, :, :N] * tau[None], axis=1)  # (I, N)
    x = a["x_in"][:, :N]
    rhs = np.zeros((I, N))
    for i in range(I):
        for n in range(int(a["horizons"][i]) if "horizons" in a else N):
            cg = 1.0
            for dn in range(1, 6):
                nn = n - dn
                if nn >= 0:
                    cg *= Tau1[i, nn]
                    if dn <= 4:
                        rhs[i, n] += x[i, nn] * cg
    return rhs


def run(cid, w):
    r = mc.rs(cid)
    a = r.plan_arrays[w]
    R = r.R[w]
    P = R.P
    N = P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    Ret = np.einsum("jkn,pnk->pjn", P.alpha, mean[:, :N, :])
    hold = np.zeros(N, int) if P.holder is None else np.asarray(P.holder, int)
    past = R.roth_x_past
    # the holder's own conversions each year (S2: Owl also converts p2's $1 pre-tax token in year 0, while p2
    # is not the holder; the replay never holds that token, so it is reported apart, not fed to the floor)
    x_hold = a["x_in"][hold, np.arange(N)][None]
    x_non = a["x_in"][:, :N].sum(0) - x_hold[0]
    F = np.array([rules.roth_floor(R, Ret, x_hold, hold, n)[0] for n in range(N)])
    rhs = owl_rhs(a, N)
    I = rhs.shape[0]
    rhs_h = rhs[hold, np.arange(N)]
    nonh = np.array([rhs[i, n] for n in range(N) for i in range(I) if i != hold[n]] or [0.0])
    hz = a["horizons"] if "horizons" in a else [N] * I
    slack = np.concatenate([a["b_ijn"][i, 2, :int(hz[i])] - a["w_ijn"][i, 2, :int(hz[i])] - rhs[i, :int(hz[i])]
                            for i in range(I)])
    # 3. the mean path
    o = rules.replay_v(R, mean, V0, rules.PRIMARY, detail=True)
    C = rules.Counters(1, N)
    rules.replay_v(R, mean, V0, rules.PRIMARY, C=C)
    gaps = np.zeros(N)
    for n in range(N):
        Fp = rules.roth_floor(R, Ret, o["x_n"], hold, n)
        w2 = o["w_n"][:, 2, n]
        gapF = Fp - (o["bal_n"][:, 2, n] - w2)
        gaps[n] = float(np.where(w2 > rules.EPS, np.maximum(gapF, 0.0), 0.0)[0] / o["gamma"][0, n])
    e = C.ev["roth_retainer_breach"]
    row = {
        "arm": r.meta.get("arm"),
        "roth_x_past_zero": bool(past is None or not np.any(past)),
        "floor_vs_owl_rhs_max_abs": mc.r2(np.max(np.abs(F - rhs_h)), 6),
        "floor_years_positive": int(np.sum(F > 1.0)),
        "nonholder_rhs_max_abs": mc.r2(np.max(np.abs(nonh)), 6),
        "nonholder_conversions_total": mc.r2(x_non.sum(), 4),
        "nonholder_conversion_years": [int(n) for n in np.flatnonzero(np.abs(x_non) > 1e-6)],
        "owl_slack_min": mc.r2(slack.min(), 4),
        "owl_rows_binding": int(np.sum(np.abs(slack) <= 1.0) - np.sum((np.abs(slack) <= 1.0)
                                                                        & (np.concatenate([rhs[i, :int(hz[i])] for i in range(I)]) <= 1.0))),
        "mean_path_breach_path_years": int(e["py"]),
        "mean_path_breach_usd_real": mc.r2(e["usd"]),
        "mean_path_max_year_gap_real": mc.r2(gaps.max(), 4),
        "mean_path_roth_withdrawal_years": int(np.sum(o["w_n"][0, 2] > rules.EPS)),
    }
    row["gates"] = {"floor_eq_owl_rhs": row["floor_vs_owl_rhs_max_abs"] <= FLOOR_BAR,
                    "nonholder_token_only": row["nonholder_conversions_total"] <= TOKEN
                    and row["nonholder_rhs_max_abs"] <= TOKEN * 1.10 ** 4 * 2,
                    "owl_slack": row["owl_slack_min"] >= SLACK_BAR,
                    "mean_path_gap": row["mean_path_max_year_gap_real"] < GAP_BAR,
                    "no_past_conversions": row["roth_x_past_zero"]}
    row["pass"] = all(row["gates"].values())
    return row


def main(argv=()):
    probe, sfx = mc.probe_flag(argv)
    ids = mc.probe_ok_ids() if probe else [gm.arm(rec, arm) for rec in gm.PILOT_RECORDS for arm in ARMS]
    res = {}
    for cid in ids:
        if True:
            for w in ("optimized", "base"):
                row = run(cid, w)
                res[f"{cid} {w}"] = row
                print(cid, w, "PASS" if row["pass"] else "FAIL", row["floor_vs_owl_rhs_max_abs"], row["owl_slack_min"],
                      row["mean_path_breach_path_years"], row["mean_path_max_year_gap_real"], flush=True)
    summ = {
        "cells": len(res),
        "pass": sum(r["pass"] for r in res.values()),
        "floor_vs_owl_rhs_worst": max(r["floor_vs_owl_rhs_max_abs"] for r in res.values()),
        "cells_with_a_positive_floor": sum(r["floor_years_positive"] > 0 for r in res.values()),
        "owl_slack_min": min(r["owl_slack_min"] for r in res.values()),
        "cells_with_binding_owl_rows": sum(r["owl_rows_binding"] > 0 for r in res.values()),
        "mean_path_breach_cells": sum(r["mean_path_breach_path_years"] > 0 for r in res.values()),
        "mean_path_breach_path_years": sum(r["mean_path_breach_path_years"] for r in res.values()),
        "mean_path_max_year_gap_worst": max(r["mean_path_max_year_gap_real"] for r in res.values()),
    }
    ok = summ["pass"] == summ["cells"]
    out = {"check": "E11", "probe": probe, "ok": ok, "bars": {"floor_usd": FLOOR_BAR, "owl_slack_usd": SLACK_BAR,
                                              "mean_path_gap_real_usd": GAP_BAR},
           "summary": summ, "failing": [k for k, r in res.items() if not r["pass"]], "cells": res}
    print(summ, "ok:", ok, "->", mc.jdump(out, f"e11_retainer{sfx}.json"))


if __name__ == "__main__":
    main(sys.argv[1:])
