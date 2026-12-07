"""Check E9, conversion-split probe (Tier 2 audit round 1): do Tier 2's results depend on how Owl splits the
household's conversions between the spouses?

The spouse-order test (e9_vcases.py) cannot show this: Owl's reversed solves come back as mirror images of the
originals (per-person conversions mirrored to the cent) and the replay is symmetric in the person index, so it
covers code symmetry and Owl's withdrawal split only. This probe builds Owl plans with a DIFFERENT per-person split
of the same household conversions and replays the rule on both.

Per couple, optimized plan (the base plans convert nothing), with the Tier 2 setup (cases2.load_run_setup2; no
setup solve):
  control   Owl solved with the plan's own per-person conversions pinned in every year (core.settle's second solve):
            Owl's re-solve noise alone;
  move_all  in each year, the larger converter's conversion moves to the other spouse, up to xmax - x_k, only in a
            year the other spouse may convert (n < horizon_k - 2); household conversion unchanged every year;
  move_half half of move_all's move.
Each alternative is pinned per person (Owl's "Roth conv fixed" rows) and Owl solves the case's own objective
(maxBequest at the need, core.solve: withdrawals, deposits and everything else free). An alternative counts as an
equally good Owl plan when its objective is within the original plan's gap (0.1%) of the original's.
The rule (rules2, tier2-2) then replays V0, VM2, VM2r and VM3 on mc100, base scenario, on the original plan and on
each solved alternative. A path agrees when success is the same and heirs differ by at most the band; two bands are
reported: 1e-3 x need (design D.2 / E8's tie band) and 1e-3 x max(heirs, need) (the spouse-order gate's band, an
analysis choice). Also VM2's effect against V0 (success, median heirs, moved and net moved conversion) on each
split.
Pass (per couple): every alternative within the gap agrees with the original on >= 99% of paths for V0, VM2 and
VM3 under the heirs-relative band. A couple with no alternative within the gap is "split determined": Owl's
optimum pins the split (no arbitrary choice to depend on) at the moves tried.
Under the CPU lock (one process; Owl solves are a few seconds). Output: checks/out/e9_split_probe.json
"""

import time

import mcommon as mc
import numpy as np

import grid
import cases
import cases2
import rules2

np.seterr(all="ignore")
COUPLES = cases2.TIER2_CASES
VARS = ("V0", "VM2", "VM2r", "VM3")
AGREE_MIN = 0.99
TIE = 1e-3


def alternative(X, P, xmax, frac):
    """The household conversions X (I, N) split differently: per year, frac of the largest move from the larger
    converter to the other spouse that keeps the other <= xmax and inside the years Owl lets them convert."""
    X1 = X.copy()
    N = X.shape[1]
    moved = 0.0
    for n in range(N):
        i = int(np.argmax(X[:, n]))
        k = 1 - i
        if X[i, n] <= 1.0 or not rules2.can_convert(P, k, n):
            continue
        m = frac * min(X[i, n], max(0.0, xmax - X[k, n]))
        X1[i, n] -= m
        X1[k, n] += m
        moved += m
    return X1, moved


def solve_pinned(rs, X):
    """Owl's solve of the case's objective with the per-person conversions X pinned (every year of each horizon)."""
    from analyst_agent.engines.owl import market

    core = rs.core
    plan = core.build(market.owl_library().resolve(cases.BASE))

    def pins(p):
        for i in range(X.shape[0]):
            h = int(p.horizons[i])
            p.myRothX_in[i, :h] = X[i, :h]
            p.rothXfixed_in[i, :h] = True

    t = time.perf_counter()
    try:
        s = core.solve(plan, pins=pins)
    except Exception as error:  # noqa: BLE001  (SolveFailed, NotSettled, CannotRepresent)
        return None, {"status": f"{type(error).__name__}: {error}"[:300], "solve_s": round(time.perf_counter() - t, 1)}
    p = s.plan
    N = int(p.N_n)
    info = {"status": "solved", "objective": float(s.objective_value), "gap": float(s.gap),
            "convergence": str(getattr(p, "convergenceType", "")), "solve_s": round(time.perf_counter() - t, 1),
            "x_pinned_back_max": float(np.max(np.abs(np.asarray(p.x_in)[:, :N] - X[:, :N]))),
            "conv_by_person": [float(v) for v in np.asarray(p.x_in)[:, :N].sum(1)]}
    return s, info


def replays(R, rates):
    out = {}
    for v in VARS:
        V = rules2.VARIANTS2[v]
        C = rules2.Counters2(len(rates), R.P.N)
        o = rules2.replay_v2(R, rates, V, C=C)
        ev = C.summary(V)["events"]
        heirs = np.where(o["success"], o["bequest_real"], 0.0)
        out[v] = {"success": o["success"], "bequest": o["bequest_real"],
                  "summary": {"success": float(o["success"].mean()), "median_heirs": float(np.median(heirs)),
                              **{f"{k}_usd": ev[k]["usd_real"] for k in ("vm2_moved", "vm2_net_added", "vm2r_blocked",
                                                                          "xmax_other_room", "xmax_other_room_net",
                                                                          "roth_retainer_breach")}}}
    return out


def agree(a, b, need):
    ha, hb = a["bequest"], b["bequest"]
    same = a["success"] == b["success"]
    d = np.abs(ha - hb)
    rel = TIE * np.maximum(np.maximum(np.abs(ha), np.abs(hb)), need)
    return {"agree_share_heirs_rel_band": float((same & (d <= rel)).mean()),
            "agree_share_need_band": float((same & (d <= TIE * need)).mean()),
            "success_disagree": int((~same).sum()), "heirs_max_abs_diff": float(d.max()),
            "heirs_max_rel_diff": float(np.max(d / np.maximum(np.maximum(np.abs(ha), np.abs(hb)), need)))}


def effect(rep):
    v0, v2 = rep["V0"]["summary"], rep["VM2"]["summary"]
    return {"VM2_minus_V0_success": v2["success"] - v0["success"],
            "VM2_minus_V0_median_heirs": v2["median_heirs"] - v0["median_heirs"],
            "VM2_moved_usd": v2["vm2_moved_usd"], "VM2_net_added_usd": v2["vm2_net_added_usd"],
            "VM2_retainer_breach_usd": v2["roth_retainer_breach_usd"],
            "V0_xmax_other_room_usd": v0["xmax_other_room_usd"], "V0_xmax_other_room_net_usd": v0["xmax_other_room_net_usd"]}


def probe(cid):
    rs = cases2.load_run_setup2(cid)
    a = rs.plan_arrays["optimized"]
    R0 = rs.R["optimized"]
    P = R0.P
    N = P.N
    need = float(rs.target)
    rates, _, _ = cases.scenario_inputs(rs, "base", grid.BANK_SMALL)
    X = np.asarray(a["x_in"], float)[:, :N].copy()
    obj0, gap0 = float(a["objective_value"]), float(a["gap"])
    base = replays(R0, rates)
    row = {"need": need, "xmax": rs.xmax, "objective_original": obj0, "gap_original": gap0,
           "convergence_original": a.get("convergence"),
           "conv_by_person_original": [float(v) for v in X.sum(1)],
           "original": {v: r["summary"] for v, r in base.items()}, "effect_original": effect(base), "alternatives": {}}
    for tag, frac in (("control", 0.0), ("move_all", 1.0), ("move_half", 0.5)):
        X1, moved = alternative(X, P, rs.xmax, frac)
        s, info = solve_pinned(rs, X1)
        alt = {"moved_nominal": round(moved, 2), "conv_by_person_pinned": [float(v) for v in X1.sum(1)], **info}
        if s is not None:
            alt["objective_rel_diff"] = (info["objective"] - obj0) / max(1.0, abs(obj0))
            alt["within_gap"] = bool(abs(alt["objective_rel_diff"]) <= gap0)
            R1, _ = rules2.rule_params2(s.plan, rs.target, rs.xmax)
            rep = replays(R1, rates)
            alt["replay"] = {v: r["summary"] for v, r in rep.items()}
            alt["agreement"] = {v: agree(base[v], rep[v], need) for v in VARS}
            alt["effect"] = effect(rep)
            alt["pass"] = bool(all(alt["agreement"][v]["agree_share_heirs_rel_band"] >= AGREE_MIN
                                   for v in ("V0", "VM2", "VM3")))
            alt["pass_need_band"] = bool(all(alt["agreement"][v]["agree_share_need_band"] >= AGREE_MIN
                                             for v in ("V0", "VM2", "VM3")))
        row["alternatives"][tag] = alt
    tested = [t for t in ("move_all", "move_half") if row["alternatives"][t].get("within_gap")]
    row["alternatives_within_gap"] = tested
    row["split_determined"] = not tested
    row["pass"] = bool(all(row["alternatives"][t]["pass"] for t in tested))
    row["pass_need_band"] = bool(all(row["alternatives"][t]["pass_need_band"] for t in tested))
    return row


def main():
    t0 = time.perf_counter()
    res = {}
    with grid.cpu_lock("married E9 split probe"):
        for cid in COUPLES:
            res[cid] = r = probe(cid)
            for t, alt in r["alternatives"].items():
                ag = alt.get("agreement", {})
                print(cid, t, alt.get("status"), "moved", alt["moved_nominal"], "obj", alt.get("objective_rel_diff"),
                      "within gap", alt.get("within_gap"),
                      {v: (round(x["agree_share_heirs_rel_band"], 3), round(x["agree_share_need_band"], 3))
                       for v, x in ag.items()}, flush=True)
    tested = {c: r["alternatives_within_gap"] for c, r in res.items()}
    summ = {"couples": len(res), "pass": sum(r["pass"] for r in res.values()),
            "pass_need_band": sum(r["pass_need_band"] for r in res.values()),
            "couples_with_alternative_within_gap": sorted(c for c, t in tested.items() if t),
            "couples_split_determined": sorted(c for c, r in res.items() if r["split_determined"]),
            "alternatives_tested": sum(len(t) for t in tested.values()),
            "control_agreement_min_V0": min(r["alternatives"]["control"].get("agreement", {}).get("V0", {})
                                            .get("agree_share_heirs_rel_band", np.nan) for r in res.values()),
            "wall_s": round(time.perf_counter() - t0, 1)}
    ok = summ["pass"] == summ["couples"]
    out = {"check": "E9 conversion-split probe", "ok": ok, "date_pin": mc.DATE_PIN, "tier2_rev": rules2.TIER2_REV,
           "agree_min": AGREE_MIN, "tie": TIE,
           "bands": {"heirs_rel": "1e-3 x max(heirs, need) (analysis choice, as the spouse-order gate)",
                     "need": "1e-3 x need (design D.2 / E8 tie band)"},
           "summary": summ, "couples": res}
    print(summ, "ok:", ok, "->", mc.jdump(out, "e9_split_probe.json"), flush=True)


if __name__ == "__main__":
    main()
