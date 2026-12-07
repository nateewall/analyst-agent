"""Check E9, conversion-split probe (Tier 2 audit rounds 1 and 2): do Tier 2's results depend on how Owl splits the
household's conversions between the spouses?

The spouse-order test (e9_vcases.py) cannot show this: Owl's reversed solves come back as mirror images of the
originals (per-person conversions mirrored to the cent) and the replay is symmetric in the person index, so it
covers code symmetry and Owl's withdrawal split only. This probe builds Owl plans with a DIFFERENT per-person split
of the same household conversions and replays the rule on both.

Per couple, optimized plan (the base plans convert nothing), with the Tier 2 setup (cases2.load_run_setup2; no
setup solve):
  control       Owl solved with the plan's own per-person conversions pinned in every year (core.settle's second
                solve): Owl's re-solve with the same split;
  move_<f>      in each year, the fraction f of the largest move from the larger converter to the other spouse (up to
                xmax - x_k, only in a year the other spouse may convert, n < horizon_k - 2); household conversion
                unchanged every year. Fixed steps f = 1, 0.5, 0.25, 0.1 (round 2 added 0.25 and 0.1: with only 1 and
                0.5 the round-1 probe called five couples "split determined" because of the step sizes tried, while
                smaller moves were within the gap on four of them; that label is gone);
  move_gap      (round 2) a step sized from the smallest solved fixed step's cost, linear in the move, so that its
                cost lands at half the plan's gap: f_s x 0.5 x gap / |cost(f_s)| (at most 1); when that solve is still
                outside the gap, one more try at a tenth of it.
Each alternative is pinned per person (Owl's "Roth conv fixed" rows) and Owl solves the case's own objective
(maxBequest at the need, core.solve: withdrawals, deposits and everything else free). These are plan-level solves on
the deterministic plan, not path-level. An alternative counts as an equally good Owl plan when its objective is within
the original plan's gap (0.1%) of the original's (either side).

Replays (rules2, tier2-2), mc100, base scenario:
  - V0, VM2, VM2r and VM3 on the original plan and on every solved alternative;
  - (round 2) every Tier 2 variant (V0-V7, VM1, VM4, VM5, VS1, VM2, VM2r, VM3) on the original plan and on every
    alternative within the gap, with each variant's sustainable spending on its failing paths (rules2.spending_v2's
    failing-path bisection), so rule failures at 0.1% can be counted against Owl's F03 truth for the couple's
    optimized base cell where that truth exists (the per-path hindsight re-solve does not depend on the plan's split).
Per comparison (an alternative against the original, same variant): a path agrees when success is the same and heirs
differ by at most the band; two bands: 1e-3 x need (design D.2 / E8's tie band) and 1e-3 x max(heirs, need) (the
spouse-order gate's band, an analysis choice). Per split, each variant's paired effect against V0 on that split
(success, median heirs, adoption item 4's median-heirs change on paths both fund, rule failures at 0.1%).
Pass (per couple): every alternative within the gap agrees with the original on >= 99% of paths for V0, VM2 and VM3
under the heirs-relative band. A couple with no alternative within the gap at the steps tried passes vacuously and is
labelled so ("no_alternative_within_gap_at_steps_tried"); that label describes the steps tried, not Owl's optimum.
Under the CPU lock (one process for the Owl solves, then a fork pool of 4 for the replays; the lock is held
throughout). Output: checks/out/e9_split_probe.json
usage: e9_split_probe.py [--couples a,b] [--out name.json]   (a subset writes only with --out)
       e9_split_probe.py --from-raw [--out name.json]   (no Owl solve, no replay, no lock: re-reads the solves and
                                                        replays saved in checks/out/e9_split_probe_raw.pkl and redoes
                                                        the comparisons, e.g. once more Owl truth exists)
The solves and replays (per path: success, heirs, sustainable spending on failing paths for the full replays) are
saved to checks/out/e9_split_probe_raw.pkl (or <out>_raw.pkl) before the comparisons.
"""

import multiprocessing as mp
import os
import pickle
import sys
import time

import mcommon as mc
import numpy as np

import grid
import cases
import cases2
import rules2

np.seterr(all="ignore")
COUPLES = cases2.TIER2_CASES
VARS = ("V0", "VM2", "VM2r", "VM3")  # every alternative (and the round-1 probe's set; small_move_probe imports it)
ALL_VARS = ("V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "VM1", "VM4", "VM5", "VS1", "VM2", "VM2r", "VM3")
GATE_VARS = ("V0", "VM2", "VM3")
FIXED = (("control", 0.0), ("move_all", 1.0), ("move_half", 0.5), ("move_quarter", 0.25), ("move_tenth", 0.1))
GAP_TARGET = 0.5
AGREE_MIN = 0.99
TIE = 1e-3
WORKERS = 4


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


def spending_failing(R, rates, V, success):
    """Sustainable spending on the failing paths only: rules2.spending_v2's first group (bisection between 0 and the
    need, S.bisect steps), so a path's figure equals the grid cell's; NaN on funded paths."""
    S = rules2.PRIMARY
    target = R.P.need_real
    out = np.full(len(rates), np.nan)
    idx = np.flatnonzero(~success)
    if len(idx):
        lo, hi = np.zeros(len(idx)), np.full(len(idx), target)
        sub = rates[idx]
        for _ in range(S.bisect):
            mid = 0.5 * (lo + hi)
            ok = rules2.replay_v2(R, sub, V, S, need_real=mid)["success"]
            lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
        out[idx] = lo
    return out


def replays(R, rates, variants=VARS, spending=False):
    out = {}
    for v in variants:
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
        if spending:
            out[v]["spending"] = spending_failing(R, rates, V, o["success"])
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


def rule_fail(success, spending, owl_spending, need, band=TIE):
    """analysis/common.rule_fail on arrays: the rule fails by more than the band where Owl funds by more than it."""
    owl_m = owl_spending / need - 1
    rule_m = 1 - spending / need
    return (~success) & (owl_m > band) & (rule_m > band)


def effects_all(rep, need, owl):
    """Each variant's paired effect against V0 on one split (adoption items 2 and 4, on mc100 base)."""
    s0 = rep["V0"]["success"]
    h0 = np.where(s0, rep["V0"]["bequest"], 0.0)
    r0 = rule_fail(s0, rep["V0"]["spending"], owl, need) if owl is not None and "spending" in rep["V0"] else None
    out = {}
    for v, r in rep.items():
        s = r["success"]
        h = np.where(s, r["bequest"], 0.0)
        both = s & s0
        e = {"success": float(s.mean()), "median_heirs": float(np.median(h)),
             "minus_V0_success": float(s.mean() - s0.mean()),
             "minus_V0_median_heirs": float(np.median(h) - np.median(h0)),
             "item4_heirs_median_change_pct": (float(100 * (np.median(r["bequest"][both])
                                                            / np.median(rep["V0"]["bequest"][both]) - 1))
                                               if both.any() else None),
             "item4_per_path_median_change_years": (float(np.median((r["bequest"][both] - rep["V0"]["bequest"][both])
                                                                    / need)) if both.any() else None),
             "retainer_breach_usd": r["summary"]["roth_retainer_breach_usd"]}
        if r0 is not None and "spending" in r:
            rv = rule_fail(s, r["spending"], owl, need)
            e.update(rule_failures_0_1pct=int(rv.sum()), V0_rule_failures_0_1pct=int(r0.sum()),
                     r_fixed_vs_V0=int((r0 & ~rv).sum()), k_caused_vs_V0=int((~r0 & rv).sum()),
                     rule_funds_owl_fails_0_1pct=int((s & (owl / need - 1 < -TIE)).sum()))
        out[v] = e
    return out


def owl_truth(cid, n_paths):
    """Owl F03 per-path spending for the couple's optimized base cell, or None while that truth is missing."""
    f = grid.truth_path(cid, "optimized", "base", grid.BANK_SMALL, "F03")
    if not os.path.exists(f):
        return None
    import json

    with open(f) as fh:
        t = json.load(fh)
    if t.get("status") != "ok":
        return None
    s = np.asarray(t["per_path"]["spending"], float)
    return s if len(s) == n_paths else None


# ---------------------------------------------------------------- replays in a fork pool (jobs set before the fork)
JOBS = []


def _init():
    grid.drop_inherited_lock()


def _run_job(j):
    R, rates, variants, spend = JOBS[j]
    rep = replays(R, rates, variants, spending=spend)
    return j, rep


def probe_solves(cid):
    """Owl solves for one couple: the fixed steps, then the gap-sized step(s). Returns the row and its R objects."""
    rs = cases2.load_run_setup2(cid)
    a = rs.plan_arrays["optimized"]
    R0 = rs.R["optimized"]
    P = R0.P
    N = P.N
    need = float(rs.target)
    rates, _, _ = cases.scenario_inputs(rs, "base", grid.BANK_SMALL)
    X = np.asarray(a["x_in"], float)[:, :N].copy()
    obj0, gap0 = float(a["objective_value"]), float(a["gap"])
    row = {"need": need, "xmax": rs.xmax, "objective_original": obj0, "gap_original": gap0,
           "convergence_original": a.get("convergence"),
           "conv_by_person_original": [float(v) for v in X.sum(1)], "alternatives": {}}
    Rs = {"original": R0}

    def one(tag, frac):
        X1, moved = alternative(X, P, rs.xmax, frac)
        s, info = solve_pinned(rs, X1)
        alt = {"frac": frac, "moved_nominal": round(moved, 2), "conv_by_person_pinned": [float(v) for v in X1.sum(1)],
               **info}
        if s is not None:
            alt["objective_rel_diff"] = (info["objective"] - obj0) / max(1.0, abs(obj0))
            alt["within_gap"] = bool(abs(alt["objective_rel_diff"]) <= gap0)
            Rs[tag], _ = rules2.rule_params2(s.plan, rs.target, rs.xmax)
        row["alternatives"][tag] = alt
        return alt

    for tag, frac in FIXED:
        one(tag, frac)
    # the gap-sized step, from the smallest solved fixed step's cost
    solved = [(f, row["alternatives"][t]["objective_rel_diff"]) for t, f in FIXED
              if f > 0 and "objective_rel_diff" in row["alternatives"][t]]
    gs = {"target_share_of_gap": GAP_TARGET}
    if solved:
        f_s, c_s = min(solved)
        gs.update(from_frac=f_s, from_cost=c_s)
        if abs(c_s) > 1e-12:
            f_g = float(min(1.0, f_s * GAP_TARGET * gap0 / abs(c_s)))
            gs["frac"] = f_g
            if all(abs(f_g - f) > 1e-9 for _, f in FIXED):
                alt = one("move_gap", f_g)
                if alt.get("within_gap") is False:
                    gs["retry_frac"] = f_g / 10
                    one("move_gap_tenth", f_g / 10)
    row["gap_sized_step"] = gs
    return row, Rs, rates, need


def run_raw(couples, raw_path):
    """The Owl solves and the replays (under the CPU lock), saved to raw_path."""
    t0 = time.perf_counter()
    res, ctx = {}, {}
    with grid.cpu_lock("married E9 split probe"):
        for cid in couples:
            row, Rs, rates, need = probe_solves(cid)
            res[cid] = row
            keys = {}
            for tag, R in Rs.items():
                full = tag == "original" or (row["alternatives"][tag].get("within_gap") and tag != "control")
                keys[tag] = len(JOBS)
                JOBS.append((R, rates, ALL_VARS if full else VARS, bool(full)))
            ctx[cid] = {"keys": keys, "need": need, "n_paths": int(len(rates))}
            print(cid, {t: (a.get("frac"), a.get("status"), a.get("objective_rel_diff"), a.get("within_gap"))
                        for t, a in row["alternatives"].items()}, flush=True)
        t1 = time.perf_counter()
        out_jobs = {}
        with mp.get_context("fork").Pool(WORKERS, initializer=_init) as pool:
            for j, rep in pool.imap_unordered(_run_job, range(len(JOBS))):
                out_jobs[j] = rep
        replay_s = time.perf_counter() - t1
    raw = {"res": res, "ctx": ctx, "out_jobs": out_jobs, "replay_jobs": len(JOBS), "replay_s": round(replay_s, 1),
           "solve_and_replay_wall_s": round(time.perf_counter() - t0, 1), "date_pin": mc.DATE_PIN,
           "tier2_rev": rules2.TIER2_REV, "saved": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(raw_path + ".tmp", "wb") as f:
        pickle.dump(raw, f)
    os.replace(raw_path + ".tmp", raw_path)
    print("raw ->", raw_path, flush=True)
    return raw


def main(argv):
    couples = tuple(argv[argv.index("--couples") + 1].split(",")) if "--couples" in argv else COUPLES
    name = argv[argv.index("--out") + 1] if "--out" in argv else "e9_split_probe.json"
    assert couples == COUPLES or name != "e9_split_probe.json", "a subset of couples needs --out"
    raw_path = os.path.join(mc.OUT, name[:-5] + "_raw.pkl")
    t0 = time.perf_counter()
    if "--from-raw" in argv:
        with open(raw_path, "rb") as f:
            raw = pickle.load(f)
    else:
        raw = run_raw(couples, raw_path)
    res, ctx, out_jobs = raw["res"], raw["ctx"], raw["out_jobs"]
    for cid, row in res.items():
        keys, need = ctx[cid]["keys"], ctx[cid]["need"]
        owl = owl_truth(cid, ctx[cid]["n_paths"])  # read now: --from-raw picks up truth written since the solves
        row["truth_optimized_base_f03"] = owl is not None
        base = out_jobs[keys["original"]]
        row["original"] = {v: r["summary"] for v, r in base.items()}
        row["effect_original"] = effect(base)
        row["effects_all_original"] = effects_all(base, need, owl)
        for tag, alt in row["alternatives"].items():
            if tag not in keys:
                continue
            rep = out_jobs[keys[tag]]
            alt["replay"] = {v: r["summary"] for v, r in rep.items()}
            alt["agreement"] = {v: agree(base[v], rep[v], need) for v in rep}
            alt["effect"] = effect(rep)
            if set(rep) == set(ALL_VARS):
                alt["effects_all"] = effects_all(rep, need, owl)
            alt["pass"] = bool(all(alt["agreement"][v]["agree_share_heirs_rel_band"] >= AGREE_MIN for v in GATE_VARS))
            alt["pass_need_band"] = bool(all(alt["agreement"][v]["agree_share_need_band"] >= AGREE_MIN
                                             for v in GATE_VARS))
        tested = [t for t, a in row["alternatives"].items() if t != "control" and a.get("within_gap")]
        row["alternatives_within_gap"] = tested
        row["no_alternative_within_gap_at_steps_tried"] = not tested
        row["pass"] = bool(all(row["alternatives"][t]["pass"] for t in tested))
        row["pass_need_band"] = bool(all(row["alternatives"][t]["pass_need_band"] for t in tested))
        row["success_disagree_within_gap"] = int(sum(g["success_disagree"] for t in tested
                                                     for g in row["alternatives"][t]["agreement"].values()))
        # how each variant's paired effect against V0 moves across equally good splits (original + within the gap)
        splits = ["original"] + [t for t in tested if "effects_all" in row["alternatives"][t]]
        eff = {t: (row["effects_all_original"] if t == "original" else row["alternatives"][t]["effects_all"])
               for t in splits}
        rng = {}
        for v in ALL_VARS:
            if v == "V0":
                continue
            dh = [eff[t][v]["minus_V0_median_heirs"] for t in splits]
            i4 = [eff[t][v]["item4_heirs_median_change_pct"] for t in splits
                  if eff[t][v]["item4_heirs_median_change_pct"] is not None]
            ds = [eff[t][v]["minus_V0_success"] for t in splits]
            rf = [eff[t][v].get("rule_failures_0_1pct") for t in splits]
            multi = len(splits) > 1  # a comparison across splits needs an alternative within the gap
            rng[v] = {"splits": splits, "minus_V0_median_heirs": dh,
                      "minus_V0_median_heirs_range": (max(dh) - min(dh)) if multi else None,
                      "minus_V0_median_heirs_sign_change": bool(multi and min(dh) < -1.0 < 1.0 < max(dh)),
                      "item4_pct": i4, "item4_pct_range": (max(i4) - min(i4)) if (i4 and multi) else None,
                      "item4_below_minus_0_5_on_some_split": bool(i4 and min(i4) < -0.5),
                      "item4_below_minus_0_5_on_every_split": bool(i4 and max(i4) < -0.5),
                      "minus_V0_success": ds,
                      "success_effect_same_every_split": bool(max(ds) - min(ds) < 1e-12) if multi else None,
                      "rule_failures_0_1pct": rf,
                      "rule_failures_same_every_split": (bool(len(set(rf)) == 1) if (multi and None not in rf)
                                                         else None)}
        row["effect_by_split"] = rng
    tested = {c: r["alternatives_within_gap"] for c, r in res.items()}
    v0_rel = [r["alternatives"][t]["agreement"]["V0"]["heirs_max_rel_diff"] for c, r in res.items() for t in tested[c]]
    v0_abs = [r["alternatives"][t]["agreement"]["V0"]["heirs_max_abs_diff"] for c, r in res.items() for t in tested[c]]
    v0_agree = [r["alternatives"][t]["agreement"]["V0"]["agree_share_heirs_rel_band"]
                for c, r in res.items() for t in tested[c]]
    all_agree = {v: [r["alternatives"][t]["agreement"][v]["agree_share_heirs_rel_band"] for c, r in res.items()
                     for t in tested[c]] for v in ALL_VARS}
    sign = {v: sorted(c for c, r in res.items() if r["effect_by_split"][v]["minus_V0_median_heirs_sign_change"])
            for v in ALL_VARS if v != "V0"}
    i4some = {v: sorted(c for c, r in res.items() if r["effect_by_split"][v]["item4_below_minus_0_5_on_some_split"])
              for v in ALL_VARS if v != "V0"}
    i4every = {v: sorted(c for c, r in res.items()
                         if r["effect_by_split"][v]["item4_below_minus_0_5_on_every_split"])
               for v in ALL_VARS if v != "V0"}
    rf_same = {v: {c: r["effect_by_split"][v]["rule_failures_same_every_split"] for c, r in res.items()}
               for v in ALL_VARS if v != "V0"}
    summ = {"couples": len(res), "pass": sum(r["pass"] for r in res.values()),
            "pass_need_band": sum(r["pass_need_band"] for r in res.values()),
            "couples_failing": sorted(c for c, r in res.items() if not r["pass"]),
            "couples_with_alternative_within_gap": sorted(c for c, t in tested.items() if t),
            "couples_no_alternative_within_gap_at_steps_tried": sorted(c for c, t in tested.items() if not t),
            "steps_tried": [f for _, f in FIXED if f > 0] + ["gap-sized (0.5 x gap), then a tenth of it"],
            "alternatives_tested": sum(len(t) for t in tested.values()),
            "success_disagree_within_gap_all_variants": sum(r["success_disagree_within_gap"] for r in res.values()),
            "success_disagree_within_gap_by_variant": {
                v: {c: sum(r["alternatives"][t]["agreement"][v]["success_disagree"] for t in tested[c])
                    for c, r in res.items() if tested[c]
                    and sum(r["alternatives"][t]["agreement"][v]["success_disagree"] for t in tested[c])}
                for v in ALL_VARS},
            "V0_agree_share_heirs_rel_band_within_gap": [min(v0_agree), max(v0_agree)] if v0_agree else None,
            "V0_heirs_max_rel_diff_within_gap": max(v0_rel) if v0_rel else None,
            "V0_heirs_max_abs_diff_within_gap": max(v0_abs) if v0_abs else None,
            "agree_share_heirs_rel_band_min_within_gap": {v: (min(a) if a else None) for v, a in all_agree.items()},
            "median_heirs_effect_sign_change_couples": sign,
            "item4_below_minus_0_5_on_some_split_couples": i4some,
            "item4_below_minus_0_5_on_every_split_couples": i4every,
            "rule_failures_0_1pct_same_every_split": rf_same,
            "couples_with_truth": sorted(c for c, r in res.items() if r["truth_optimized_base_f03"]),
            "control_agreement_min_V0": min(r["alternatives"]["control"].get("agreement", {}).get("V0", {})
                                            .get("agree_share_heirs_rel_band", np.nan) for r in res.values()),
            "control_paired_effect_change_max_usd": {
                v: max(abs((r["alternatives"]["control"]["replay"][v]["median_heirs"]
                            - r["alternatives"]["control"]["replay"]["V0"]["median_heirs"])
                           - (r["original"][v]["median_heirs"] - r["original"]["V0"]["median_heirs"]))
                       for r in res.values() if "replay" in r["alternatives"]["control"])
                for v in ("VM2", "VM2r", "VM3")},
            "replay_jobs": raw["replay_jobs"], "replay_s": raw["replay_s"],
            "solve_and_replay_wall_s": raw["solve_and_replay_wall_s"], "raw_saved": raw["saved"],
            "from_raw": "--from-raw" in argv, "wall_s": round(time.perf_counter() - t0, 1)}
    ok = summ["pass"] == summ["couples"]
    out = {"check": "E9 conversion-split probe", "ok": ok, "date_pin": mc.DATE_PIN, "tier2_rev": rules2.TIER2_REV,
           "probe_rev": "round2", "agree_min": AGREE_MIN, "tie": TIE,
           "bands": {"heirs_rel": "1e-3 x max(heirs, need) (analysis choice, as the spouse-order gate)",
                     "need": "1e-3 x need (design D.2 / E8 tie band)"},
           "reading": ("ok means every couple's alternatives within the gap agree with the original on >= 99% of paths "
                       "for V0, VM2 and VM3 (heirs-relative band). A couple with no alternative within the gap passes "
                       "only vacuously, at the steps tried."),
           "summary": summ, "couples": res}
    print({k: summ[k] for k in ("couples", "pass", "couples_failing", "couples_no_alternative_within_gap_at_steps_tried",
                                "success_disagree_within_gap_all_variants", "V0_heirs_max_rel_diff_within_gap",
                                "wall_s")}, "ok:", ok, "->", mc.jdump(out, name), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
