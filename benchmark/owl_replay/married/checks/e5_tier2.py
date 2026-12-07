"""Check E5, Tier 2 part (married/design.md E): unit tests for rules/rules2.py.

No Owl solve: the Tier 2 setups are read from rules/out/setup_cache_t2 (cases2.load_run_setup2, date pinned),
plus synthetic arrays. Base scenario, mc100 paths unless stated.

Tests:
 1 Year2 with exactly P = 2 and P = 3 paths against a per-path loop (design B.4: with P = I = 2 a mask along
   the wrong axis would pass silently): (a) one year of rule_variant2, Year2.cash and Year2.fill at a year
   before and a year after the first death, P paths at once against each path alone; (b) replay_v2 with detail
   and counters on the same paths, V0, V5, V7, VM2, VM3, VM4, VM5, VS1; (c) spending_v2 on exactly 2 failing
   paths. Pass: every array within $0.01 (bit-identical reported);
 2 the deposit split: deposit_shares (1 - eta, eta) before n_d and all to i_s from n_d (eta 0.3 synthetic and
   the cases' 0.5); in a replay, d_in_n = d_n x share every path-year, nothing to the deceased from n_d; the
   plan's own d_in split against eta;
 3 transfer timing: at the end of n_d - 1 the deceased's end-of-year balances (rebuilt from the start-of-year
   balances, the flows and the deceased's own returns) move to the survivor times phi, the deceased is 0 from
   n_d, the survivor's balance at n_d is own + moved; death_transfer counted once a path, in year n_d - 1
   (tests_couple i_d = 1, big_ira_couple and age_gap_couple i_d = 0);
 4 the splits: split_prorata (a person holding all the room gets exactly the total; sums; zero rooms),
   split_seq (order, rooms), split_pretax (penalty-free sub-slot first; a sub-slot with no room; VM3 order);
 5 the HSA group room on a synthetic HSA case (tests_couple with HSA balances on both spouses and plan HSA
   shares): the shares clipped to the household cap pro rata, the top-up's HSA group room
   min(sum_i room_i3, cap3 - sum_i w_base_i3), the household HSA withdrawal never above the cap in a full replay;
 6 deceased_share_after_death = 0 (counter and arrays) on all 12 Tier 2 setups, both plans, V0, VM2 and VM3;
 7 the Roth early block: no Roth withdrawal of a person in their blocked years (n < min(n595_i, n_d, h_i)) on
   couple_doc and age_gap_couple; roth_early_blocked counted only in those years;
 8 VM2's move against its formula (one year, track): moved = min(excess_i, xmax - x_k, room_k) for a spouse
   that may convert; every conversion <= xmax and the household's conversion <= its share total in a replay;
 9 VM3's order (one year, track): the income cap cuts the younger spouse first, the top-up draws the older
   spouse's pre-tax first within a sub-slot;
10 year_taxes2's penalty per person: 10% of the withdrawal of a person under 59 1/2 only (age_gap_couple year 0).
(Tier 2 audit round 1)
 2 also replays with eta 0.3 (a synthetic eta, the cases all have 0.5): d_in_n = d_n x (0.7, 0.3) before n_d and all
   to the survivor from n_d, so the direction of the eta split is exercised in a full replay;
11 the round-1 counters and VM2r (tests_couple, couple_doc, couple50, modest_couple, age_gap_couple, optimized plan):
   (a) rmd_over_cap_lead_p<k>: each rmd_over_cap path-year before n_d counted once (lead p1 + p2 = rmd_over_cap's
   path-years before n_d, from by_year), the lead's dollars = the pre-n_d dollar split's (both sum the year's excess);
   (b) roth_retainer_breach_p1 + _p2 dollars = roth_retainer_breach's; (c) one year, same state: VM2's final
   household conversion minus V0's = room_net of both (the closed form of xmax_other_room_net / vm2_net_added);
   VM2r's move + vm2r_blocked = VM2's move, and VM2r moves nothing into a spouse with roth_draw_next4; (d) VM2r
   counters on and off give the same replay; where VM2r's guard never binds in a replay, VM2r = VM2 bit for bit.
Output: checks/out/e5_tier2.json
"""

import dataclasses
import time

import mcommon as mc
import numpy as np

import grid
import cases
import cases2
import rules2

np.seterr(all="ignore")
TESTS = []
BAR = 0.01
_RS = {}


def test(fn):
    TESTS.append(fn)
    return fn


def rs2(cid):
    if cid not in _RS:
        r = cases2.load_run_setup2(cid)
        assert r.from_cache
        _RS[cid] = r
    return _RS[cid]


def inputs(cid, w="optimized", sc="base", bank="mc100"):
    rates, R, _ = cases.scenario_inputs(rs2(cid), sc, bank)
    return rates, R[w]


def year2_at(R, rates, n, b, need_mult=1.0):
    """A Year2 as replay_v2 builds it in year n, for the state b (paths, I, 4); MAGI two years back = 0."""
    P = R.P
    N = P.N
    Pn = rates.shape[0]
    tau = rates[:, :N, :]
    gamma = np.ones((Pn, N + 1))
    gamma[:, 1:] = np.cumprod(1.0 + tau[:, :, 3], axis=1)
    _, fak = rules2.returns2(P, tau)
    cgr = np.maximum(0.0, np.roll(tau[:, :, 0], 1, axis=1) - P.mu)
    g = gamma[:, n]
    need = P.need_real * g * P.xi[n] / P.xi[0] * need_mult
    Y = rules2.Year2(R, n, g, gamma, fak[:, :, n], cgr[:, n], b.copy(), need, np.zeros(Pn))
    return Y, gamma[:, n] / P.gamma_plan[n]


def maxdiff(a, b):
    if isinstance(a, dict):
        return max([maxdiff(a[k], b[k]) for k in a] or [0.0])
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.size == 0:
        return 0.0
    both_nan = np.isnan(a) & np.isnan(b)
    d = np.where(both_nan, 0.0, np.abs(a - b))
    return float(np.nanmax(np.where(np.isinf(a) & np.isinf(b) & (a == b), 0.0, d)))


# ------------------------------------------------------------------ 1 P = 2 and P = 3


@test
def t01_paths():
    cid = "tests_couple"
    rates, R = inputs(cid)
    V0 = rules2.VARIANTS2["V0"]
    need = 1.25 * R.P.need_real  # some paths fail
    full = rules2.replay_v2(R, rates, V0, need_real=need, detail=True)
    fail = np.flatnonzero(~full["success"])
    okp = np.flatnonzero(full["success"])
    assert len(fail) >= 2 and len(okp) >= 2, (len(fail), len(okp))
    sets = {"P2": [int(fail[0]), int(okp[0])], "P3": [int(fail[1]), int(okp[1]), int(fail[-1])]}
    nd = int(R.P.n_d)
    out = {"need_used": need, "paths": sets, "year": {}, "replay": {}, "spending": {}}
    worst = 0.0
    bit = True
    # (a) one year
    for tag, idx in sets.items():
        for n in (max(0, nd - 3), min(nd + 1, R.P.N - 1)):
            b = full["bal_in_n"][idx][:, :, :, n]
            for v in ("V0", "VM2", "VM3", "V7"):
                V = rules2.VARIANTS2[v]
                Y, s = year2_at(R, rates[idx], n, b, 1.4)
                w, x, _ = rules2.rule_variant2(Y, s, V)
                c = Y.cash(w, x, 0.0)[0]
                rows_w, rows_x, rows_c = [], [], []
                for p in range(len(idx)):
                    Y1, s1 = year2_at(R, rates[[idx[p]]], n, b[[p]], 1.4)
                    w1, x1, _ = rules2.rule_variant2(Y1, s1, V)
                    rows_w.append(w1[0])
                    rows_x.append(x1[0])
                    rows_c.append(Y1.cash(w1, x1, 0.0)[0][0])
                d = max(maxdiff(w, np.stack(rows_w)), maxdiff(x, np.stack(rows_x)), maxdiff(c, np.array(rows_c)))
                out["year"][f"{tag} n={n} {v}"] = d
                worst = max(worst, d)
                bit &= d == 0.0
    # (b) replays, detail and counters
    keys = ("success", "first_fail", "bequest_real", "x_in_n", "w_in_n", "d_in_n", "bal_in_n", "spend_real", "tax_n",
            "O_n", "moved_at_nd", "min_ratio")
    for tag, idx in sets.items():
        for v in ("V0", "V5", "V7", "VM2", "VM3", "VM4", "VM5", "VS1"):
            V = rules2.VARIANTS2[v]
            C = rules2.Counters2(len(idx), R.P.N)
            grp = rules2.replay_v2(R, rates[idx], V, need_real=need, detail=True, C=C)
            singles, cs = [], []
            for p in idx:
                C1 = rules2.Counters2(1, R.P.N)
                singles.append(rules2.replay_v2(R, rates[[p]], V, need_real=need, detail=True, C=C1))
                cs.append(C1.per_path())
            d = 0.0
            for k in keys:
                d = max(d, maxdiff(grp[k], np.concatenate([o[k] for o in singles])))
            pp = C.per_path()
            dc = max(maxdiff(pp[e]["years"], np.concatenate([c[e]["years"] for c in cs]))
                     + maxdiff(pp[e]["usd_real"], np.concatenate([c[e]["usd_real"] for c in cs])) for e in pp)
            out["replay"][f"{tag} {v}"] = {"arrays": d, "counters_per_path": dc}
            worst = max(worst, d, dc)
            bit &= d == 0.0 and dc == 0.0
    # (c) spending_v2 on exactly 2 failing paths
    idx = [int(fail[0]), int(fail[1])]
    sub = rates[idx]
    grp = rules2.spending_v2(R, sub, V0, rules2.PRIMARY, np.zeros(2, bool))
    one = np.array([rules2.spending_v2(R, rates[[p]], V0, rules2.PRIMARY, np.zeros(1, bool))[0] for p in idx])
    d = maxdiff(grp, one)
    out["spending"] = {"paths": idx, "max_abs": d}
    worst = max(worst, d)
    bit &= d == 0.0
    out["max_abs"] = worst
    out["bit_identical"] = bool(bit)
    out["note"] = ("one year (rule, cash, fill) is bit-identical; over whole replays the paths differ in the last bits "
                   "(1e-10 on balances of $1e5-$1e6): replay_base._bracket_tax computes filled @ rates, a BLAS "
                   "matrix-vector product whose summation order depends on the number of rows (shared with Tier 1 "
                   "and the single replay). A mask along the person axis would move whole dollars.")
    return worst <= BAR, out


# ------------------------------------------------------------------ 2 deposit split


@test
def t02_deposits():
    out = {}
    ok = True
    for cid in ("tests_couple", "age_gap_couple"):
        rates, R = inputs(cid)
        P = R.P
        nd, i_s, i_d = int(P.n_d), int(P.i_s), int(P.i_d)
        Ps = dataclasses.replace(P, eta=0.3)
        sh = {n: rules2.deposit_shares(Ps, n).tolist() for n in (0, nd - 1, nd, P.N - 1)}
        exp = {n: ([0.7, 0.3] if n < nd else [1.0 if i == i_s else 0.0 for i in range(2)]) for n in sh}
        ok_sh = all(np.allclose(sh[n], exp[n], rtol=0, atol=1e-15) for n in sh)
        o = rules2.replay_v2(R, rates, rules2.VARIANTS2["V0"], detail=True)
        d, din = o["d_n"], o["d_in_n"]
        share = np.stack([rules2.deposit_shares(P, n) for n in range(P.N)], axis=1)  # (I, N)
        err = float(np.max(np.abs(din - d[:, None, :] * share[None])))
        sum_err = float(np.max(np.abs(din.sum(1) - d)))
        dec_after = float(np.max(np.abs(din[:, i_d, nd:]))) if nd < P.N else 0.0
        # the plan's own split (Owl's surplus_deposit rows)
        pa = rs2(cid).plan_arrays["optimized"]
        dpl = np.asarray(pa["d_in"], float)[:, : P.N]
        tot = dpl.sum(0)
        pre = [n for n in range(min(nd, P.N)) if tot[n] > 1.0]
        plan_eta = [float(dpl[1, n] / tot[n]) for n in pre]
        plan_eta_usd = max([float(abs(dpl[1, n] - P.eta * tot[n])) for n in pre] or [0.0])  # Owl stores cents
        post = [n for n in range(nd, P.N) if tot[n] > 1.0]
        plan_post_dec = float(np.abs(dpl[i_d, post]).max()) if post else 0.0
        # (Tier 2 audit round 1) a full replay at eta 0.3: the direction of the split is exercised
        Rs = dataclasses.replace(R, P=Ps)
        o3 = rules2.replay_v2(Rs, rates, rules2.VARIANTS2["V0"], detail=True)
        share3 = np.stack([rules2.deposit_shares(Ps, n) for n in range(P.N)], axis=1)
        err3 = float(np.max(np.abs(o3["d_in_n"] - o3["d_n"][:, None, :] * share3[None])))
        pre3 = o3["d_in_n"][:, :, :nd].sum(axis=(0, 2))
        frac3 = float(pre3[1] / pre3.sum()) if pre3.sum() > 0 else None
        dec3 = float(np.max(np.abs(o3["d_in_n"][:, i_d, nd:]))) if nd < P.N else 0.0
        moved3 = float(np.max(np.abs(o3["bal_in_n"] - o["bal_in_n"])))
        eta3 = {"replay_split_err": err3, "p2_share_of_deposits_before_nd": frac3, "deceased_after_nd_max": dec3,
                "per_person_balances_differ_from_eta_0.5_max": moved3}
        good3 = err3 <= 1e-9 and dec3 == 0.0 and (frac3 is None or abs(frac3 - 0.3) < 1e-9)
        good = (ok_sh and err <= 1e-9 and sum_err <= 1e-6 and dec_after == 0.0
                and plan_eta_usd <= 0.02 and plan_post_dec <= 0.02 and good3)
        ok &= good
        out[cid] = {"shares_eta_0.3": sh, "shares_ok": ok_sh, "replay_split_err": err, "replay_sum_err": sum_err,
                    "deposit_path_years": int(np.sum(d > 1e-9)),
                    "deposit_path_years_before_nd": int(np.sum(d[:, :nd] > 1e-9)), "deceased_after_nd_max": dec_after,
                    "plan_eta_years": len(plan_eta), "plan_eta_range": [min(plan_eta), max(plan_eta)] if plan_eta else None,
                    "plan_eta_err_usd_max": plan_eta_usd, "plan_deceased_deposit_after_nd_max": plan_post_dec, "eta": P.eta,
                    "replay_eta_0.3": eta3, "pass": bool(good)}
    return ok, out


# ------------------------------------------------------------------ 3 transfer timing


@test
def t03_transfer():
    out = {}
    ok = True
    for cid in ("tests_couple", "big_ira_couple", "age_gap_couple"):
        rates, R = inputs(cid)
        P = R.P
        N, nd, i_s, i_d = P.N, int(P.n_d), int(P.i_s), int(P.i_d)
        C = rules2.Counters2(len(rates), N)
        o = rules2.replay_v2(R, rates, rules2.VARIANTS2["V0"], detail=True, C=C)
        Ret, _ = rules2.returns2(P, rates[:, :N, :])
        n = nd - 1

        def end_of_year(i):
            b = o["bal_in_n"][:, i, :, n]
            w = o["w_in_n"][:, i, :, n]
            x = o["x_in_n"][:, i, n]
            d = o["d_in_n"][:, i, n]
            e = np.stack([(1 + Ret[:, i, 0, n]) * (b[:, 0] - w[:, 0] + d), (1 + Ret[:, i, 1, n]) * (b[:, 1] - w[:, 1] - x),
                          (1 + Ret[:, i, 2, n]) * (b[:, 2] - w[:, 2] + P.xnet * x), (1 + Ret[:, i, 3, n]) * (b[:, 3] - w[:, 3])],
                         axis=1)
            return np.maximum(e, 0.0)

        dec_end = end_of_year(i_d)
        moved_exp = P.phi[None, :] * dec_end
        e_moved = maxdiff(o["moved_at_nd"], moved_exp)
        e_surv = maxdiff(o["bal_in_n"][:, i_s, :, nd], end_of_year(i_s) + moved_exp)
        dec_zero = float(np.abs(o["bal_in_n"][:, i_d, :, nd:]).max())
        held_before = float(np.mean(o["bal_in_n"][:, i_d, :, n].sum(1) > 1.0))
        ev = C.summary(rules2.VARIANTS2["V0"])["events"]["death_transfer"]
        by = np.array(ev["by_year"])
        good = (e_moved <= 1e-6 and e_surv <= 1e-6 * max(1.0, float(np.abs(o["bal_in_n"][:, i_s, :, nd]).max()))
                and dec_zero == 0.0 and by[n] == int(np.sum(dec_end.sum(1) > rules2.EPS)) and by.sum() == by[n])
        ok &= bool(good)
        out[cid] = {"n_d": nd, "i_d": i_d, "i_s": i_s, "moved_err": e_moved, "survivor_err": e_surv,
                    "deceased_after_nd_max": dec_zero, "share_paths_deceased_held_money_at_nd_minus_1": held_before,
                    "death_transfer_path_years": int(ev["path_years"]), "death_transfer_year": n,
                    "moved_real_mean": float((o["moved_at_nd"].sum(1) / o["gamma"][:, nd]).mean()),
                    "pass": bool(good)}
    return ok, out


# ------------------------------------------------------------------ 4 splits


@test
def t04_splits():
    out = {}
    tot = np.array([100.0, 7.3, 0.0, 50.0, 1e6 / 3])
    rooms = np.array([[0.0, 80.0], [3.0, 3.0], [5.0, 5.0], [0.0, 0.0], [1.0, 2.0]])
    s = rules2.split_prorata(tot, rooms)
    out["prorata"] = s.tolist()
    c1 = s[0, 1] == tot[0] and s[0, 0] == 0.0  # all room on one person: exactly the total
    c2 = np.allclose(s.sum(1)[[0, 1, 2, 4]], tot[[0, 1, 2, 4]], rtol=1e-15, atol=1e-9)
    c3 = np.all(s[3] == 0.0)  # no room: nothing
    c4 = abs(s[4, 1] / s[4, 0] - 2.0) < 1e-12
    q = rules2.split_seq(np.array([10.0, 3.0]), np.array([[4.0, 20.0], [4.0, 20.0]]), (1, 0))
    c5 = q.tolist() == [[0.0, 10.0], [0.0, 3.0]]
    q2 = rules2.split_seq(np.array([10.0]), np.array([[4.0, 3.0]]), (0, 1))
    c6 = q2.tolist() == [[4.0, 3.0]]  # rooms bind, 3 left unplaced (the caller's group room prevents it)
    free = np.array([True, False])
    r = rules2.split_pretax(np.array([10.0, 30.0, 10.0]), np.array([[20.0, 20.0], [20.0, 20.0], [0.0, 20.0]]), free)
    c7 = r.tolist() == [[10.0, 0.0], [20.0, 10.0], [0.0, 10.0]]
    r2 = rules2.split_pretax(np.array([30.0]), np.array([[20.0, 20.0]]), np.array([True, True]), seq=(1, 0))
    c8 = r2.tolist() == [[10.0, 20.0]]
    r3 = rules2.split_pretax(np.array([30.0]), np.array([[20.0, 20.0]]), np.array([True, True]))
    c9 = r3.tolist() == [[15.0, 15.0]]
    checks = {"all_room_one_person_exact": bool(c1), "sums": bool(c2), "zero_rooms": bool(c3), "ratio": bool(c4),
              "seq_order": bool(c5), "seq_rooms_bind": bool(c6), "pretax_free_first": bool(c7),
              "pretax_vm3_order": bool(c8), "pretax_prorata": bool(c9)}
    out["checks"] = checks
    return all(checks.values()), out


# ------------------------------------------------------------------ 5 HSA group room


def hsa_case(cid="tests_couple", w="optimized", share=0.5, hsa=(8000.0, 5000.0)):
    rates, R = inputs(cid, w)
    P = R.P
    b0 = P.b0.copy()
    b0[:, 3] = hsa
    fw = R.fw.copy()
    fw[:, 3, :] = share
    P2 = dataclasses.replace(P, b0=b0)
    return rates, dataclasses.replace(R, P=P2, fw=fw)


@test
def t05_hsa():
    out = {}
    res = {}
    ok = True
    V0 = rules2.VARIANTS2["V0"]
    for tag, share, mult in (("cap_binds_on_shares_topup_runs", 0.5, 50.0), ("cap_room_left_topup_runs", 0.04, 50.0),
                             ("cap_binds_no_topup", 0.5, 0.2)):
        rates, R = hsa_case(share=share)
        P = R.P
        n = [n for n in range(P.N) if P.med_frac[n] > 0 and n < int(P.n_d)][0]
        o = rules2.replay_v2(R, rates, V0, detail=True)
        b = o["bal_in_n"][:, :, :, n].copy()
        b[:, :, 3] = np.array([30000.0, 12000.0])[None, :]  # shares 0.5: $21,000, above the cap on every path
        Y, s = year2_at(R, rates, n, b, mult)
        w, x, info = rules2.rule_variant2(Y, s, V0, track=True)
        cap3 = Y.hsa_room()
        ws3 = info["w_share"][:, :, 3]
        clip_exp = rules2.split_prorata(np.minimum(rules2.hh(ws3), cap3), ws3)
        wbase3 = b[:, :, 3] - info["rooms"][:, :, 3]
        e_clip = maxdiff(wbase3, clip_exp)
        ratio = float(np.nanmax(np.abs(wbase3[:, 0] / wbase3[:, 1] - ws3[:, 0] / ws3[:, 1])))
        G3_exp = np.minimum(rules2.hh(info["rooms"][:, :, 3]), np.maximum(0.0, cap3 - rules2.hh(wbase3)))
        e_G3 = maxdiff(info["G"][:, 3], G3_exp)
        over = float(np.max(rules2.hh(w[:, :, 3]) - cap3))
        take3 = info["take"][:, :, 3]
        e_take = maxdiff(take3, rules2.split_prorata(rules2.hh(take3), info["rooms"][:, :, 3]))
        good = e_clip <= 1e-9 and ratio <= 1e-9 and e_G3 <= 1e-9 and over <= 1e-6 and e_take <= 1e-9
        ok &= bool(good)
        res[tag] = {"year": n, "share": share, "need_mult": mult, "cap3_mean": float(cap3.mean()), "shares_mean": float(rules2.hh(ws3).mean()),
                    "clip_err": e_clip, "clip_ratio_err": ratio, "G3_err": e_G3, "hsa_over_cap_max": over,
                    "take3_prorata_err": e_take, "take3_mean": float(rules2.hh(take3).mean()), "pass": bool(good)}
    out["year_level"] = res
    # a full replay: the household HSA withdrawal never above the cap, both plans, V0 and V7 (HSA before Roth)
    rep = {}
    for w_ in ("optimized", "base"):
        for v in ("V0", "V7", "VM3"):
            rates, R = hsa_case(w=w_, share=0.6)
            C = rules2.Counters2(len(rates), R.P.N)
            o = rules2.replay_v2(R, rates, rules2.VARIANTS2[v], detail=True, C=C)
            w3 = o["w_in_n"][:, :, 3, :].sum(1)
            room = o["hsa_room_n"]
            over = float(np.nanmax(w3 - room))
            ev = C.summary(rules2.VARIANTS2[v])["events"]
            good = over <= 1e-6
            ok &= bool(good)
            rep[f"{w_} {v}"] = {"hsa_over_cap_max": over, "hsa_withdrawn_real": float((w3 / o["gamma"][:, :-1]).sum(1).mean()),
                                "hsa_cap_joint_path_years": ev["hsa_cap_joint"]["path_years"],
                                "hsa_cap_topup_path_years": ev["hsa_cap_topup"]["path_years"], "pass": bool(good)}
    out["replay"] = rep
    return ok, out


# ------------------------------------------------------------------ 6 deceased share after death


@test
def t06_deceased():
    out = {}
    ok = True
    for cid in cases2.all_cases():
        for w in ("optimized", "base"):
            rates, R = inputs(cid, w)
            P = R.P
            nd, i_d = int(P.n_d), int(P.i_d)
            for v in ("V0", "VM2", "VM3"):
                V = rules2.VARIANTS2[v]
                if V.optimized_only and w != "optimized":
                    continue
                C = rules2.Counters2(len(rates), P.N)
                o = rules2.replay_v2(R, rates, V, detail=True, C=C)
                ev = C.summary(V)["events"]["deceased_share_after_death"]
                arr = 0.0
                if nd < P.N:
                    arr = float(max(np.abs(o["bal_in_n"][:, i_d, :, nd:]).max(), np.abs(o["w_in_n"][:, i_d, :, nd:]).max(),
                                    np.abs(o["x_in_n"][:, i_d, nd:]).max(), np.abs(o["d_in_n"][:, i_d, nd:]).max()))
                good = ev["path_years"] == 0 and arr == 0.0
                ok &= bool(good)
                out[f"{cid} {w} {v}"] = {"path_years": ev["path_years"], "arrays_max": arr, "n_d": nd, "i_d": i_d,
                                         "pass": bool(good)}
    return ok, out


# ------------------------------------------------------------------ 7 Roth early block


@test
def t07_roth_block():
    out = {}
    ok = True
    for cid in ("couple_doc", "age_gap_couple", "couple_doc@rev", "age_gap_couple@rev"):
        for w in ("optimized", "base"):
            rates, R = inputs(cid, w)
            P = R.P
            blocked = {n: rules2.roth_blocked_persons(P, n) for n in range(P.N)}
            yrs = sorted(n for n, v in blocked.items() if v)
            V = rules2.VARIANTS2["V0"]
            C = rules2.Counters2(len(rates), P.N)
            o = rules2.replay_v2(R, rates, V, detail=True, C=C, need_real=1.3 * P.need_real)
            roth_w = max([float(np.abs(o["w_in_n"][:, i, 2, n]).max()) for n, v in blocked.items() for i in v] or [0.0])
            ev = C.summary(V)["events"]["roth_early_blocked"]
            by = np.array(ev["by_year"])
            outside = int(sum(by[n] for n in range(P.N) if n not in yrs))
            plan_w = max([float(R.P.w_plan[i, 2, n]) for n, v in blocked.items() for i in v] or [0.0])
            good = roth_w == 0.0 and outside == 0
            ok &= bool(good)
            out[f"{cid} {w}"] = {"blocked_years": {str(n): blocked[n] for n in yrs}, "roth_withdrawn_blocked_max": roth_w,
                                 "plan_roth_withdrawn_blocked_max": plan_w,
                                 "roth_early_blocked_path_years_need_x1.3": int(ev["path_years"]),
                                 "outside_blocked_years": outside, "roth_start": P.b0[:, 2].tolist(), "pass": bool(good)}
    return ok, out


# ------------------------------------------------------------------ 8 VM2


@test
def t08_vm2():
    out = {}
    ok = True
    for cid in ("tests_couple", "big_ira_couple", "couple50"):
        rates, R = inputs(cid)
        P = R.P
        VM2, V0 = rules2.VARIANTS2["VM2"], rules2.VARIANTS2["V0"]
        o0 = rules2.replay_v2(R, rates, V0, detail=True)
        e_max, n_moved, n_test = 0.0, 0, 0
        for n in range(P.N):
            if not np.any(R.fx[:, n] > 0):
                continue
            b = o0["bal_in_n"][:, :, :, n]
            Y, s = year2_at(R, rates, n, b)
            _, _, info = rules2.rule_variant2(Y, s, VM2, track=True)
            Yb, sb = year2_at(R, rates, n, b)
            _, _, info0 = rules2.rule_variant2(Yb, sb, V0, track=True)
            xs = R.fx[:, n][None, :] * b[:, :, 1]
            x = np.minimum(xs, R.xmax)
            w1 = R.fw[:, 1, n][None, :] * b[:, :, 1]
            rmd = np.minimum(P.rho[:, n][None, :] * b[:, :, 1], b[:, :, 1])
            exp = np.zeros(len(rates))
            for i in range(2):
                k = 1 - i
                if not rules2.can_convert(P, k, n):
                    continue
                room = np.maximum(0.0, b[:, k, 1] - np.maximum(w1[:, k], rmd[:, k]) - x[:, k])
                exp += np.minimum(np.minimum(np.maximum(0.0, xs[:, i] - x[:, i]), np.maximum(0.0, R.xmax - x[:, k])), room)
            e = max(maxdiff(info["vm2_moved"], exp), maxdiff(info0["other_room"], exp))
            e_max = max(e_max, e)
            n_moved += int(np.sum(exp > 1e-9))
            n_test += len(rates)
        o2 = rules2.replay_v2(R, rates, VM2, detail=True)
        xmax_over = float(np.max(o2["x_in_n"] - R.xmax))
        hh_over = float(np.max(o2["x_n"] - (R.fx[None] * o2["bal_in_n"][:, :, 1, :-1]).sum(1)))
        good = e_max <= 1e-9 and xmax_over <= 1e-6 and hh_over <= 1e-6
        ok &= bool(good)
        out[cid] = {"formula_err": e_max, "path_years_with_move": n_moved, "path_years_tested": n_test,
                    "xmax": R.xmax, "per_person_over_xmax_max": xmax_over,
                    "household_over_share_total_max": hh_over, "pass": bool(good)}
    return ok, out


# ------------------------------------------------------------------ 9 VM3


@test
def t09_vm3():
    out = {}
    ok = True
    for cid in ("tests_couple", "modest_couple", "big_ira_couple"):
        rates, R = inputs(cid)
        P = R.P
        older, younger = P.age_order[0], P.age_order[1]
        VM3 = rules2.VARIANTS2["VM3"]
        o = rules2.replay_v2(R, rates, VM3, detail=True)
        bad_cut = bad_take = cut_years = take_years = 0
        for n in range(min(int(P.n_d), P.N)):
            b = o["bal_in_n"][:, :, :, n]
            for mult in (1.0, 2.0):
                Y, s = year2_at(R, rates, n, b, mult)
                _, _, info = rules2.rule_variant2(Y, s, VM3, track=True)
                ci = info["cut_i"]
                xin = info["x_pre_cap"]
                # the older spouse's conversion is cut only once the younger spouse's is gone
                m = ci[:, older] > 1e-9
                bad_cut += int(np.sum(m & (ci[:, younger] < xin[:, younger] - 1e-6)))
                cut_years += int(np.sum(ci.sum(1) > 1e-9))
                t = info["take"][:, :, 1]
                rm = info["rooms"][:, :, 1]
                free = np.array([n >= int(P.n595[i]) for i in range(2)])
                if free[older] == free[younger]:  # one sub-slot: older first
                    m2 = t[:, younger] > 1e-9
                    bad_take += int(np.sum(m2 & (t[:, older] < rm[:, older] - 1e-6)))
                take_years += int(np.sum(t.sum(1) > 1e-9))
        good = bad_cut == 0 and bad_take == 0
        ok &= bool(good)
        out[cid] = {"older": int(older), "younger": int(younger), "cut_path_years": cut_years,
                    "older_cut_before_younger_gone": bad_cut, "pretax_take_path_years": take_years,
                    "younger_drawn_before_older_room_gone": bad_take, "pass": bool(good)}
    return ok, out


# ------------------------------------------------------------------ 10 penalty per person


@test
def t10_penalty():
    rates, R = inputs("age_gap_couple")
    P = R.P
    n = 0
    b = np.tile(P.b0[None], (len(rates), 1, 1))
    Y, s = year2_at(R, rates, n, b)
    w = np.zeros_like(b)
    w[:, 0, 1] = 10000.0
    w[:, 1, 1] = 7000.0
    x = np.zeros((len(rates), 2))
    _, _, parts = Y.taxes(w, x, 0.0)
    pen = parts[3]
    exp = sum(0.1 * w[:, i, 1] for i in range(2) if n < int(P.n595[i]))
    err = maxdiff(pen, exp)
    return err == 0.0, {"n595": P.n595.tolist(), "year": n, "penalty": float(np.mean(pen)), "expected": float(np.mean(exp)),
                        "err": err}


# ------------------------------------------------------------------ 11 round-1 counters and VM2r


@test
def t11_round1():
    out = {}
    ok = True
    V0, VM2, VM2r = (rules2.VARIANTS2[v] for v in ("V0", "VM2", "VM2r"))
    for cid in ("tests_couple", "couple_doc", "couple50", "modest_couple", "age_gap_couple"):
        rates, R = inputs(cid)
        P = R.P
        nd = int(P.n_d)
        r = {}
        # (a), (b) on replays with counters
        for v, V in (("V0", V0), ("VM2", VM2), ("VM2r", VM2r)):
            C = rules2.Counters2(len(rates), P.N)
            o = rules2.replay_v2(R, rates, V, C=C)
            ev = C.summary(V)["events"]
            lead_py = ev["rmd_over_cap_lead_p1"]["path_years"] + ev["rmd_over_cap_lead_p2"]["path_years"]
            pre_py = int(np.sum(ev["rmd_over_cap"]["by_year"][:nd]))
            lead_usd = ev["rmd_over_cap_lead_p1"]["usd_real"] + ev["rmd_over_cap_lead_p2"]["usd_real"]
            split_usd = ev["rmd_over_cap_pre_nd_p1"]["usd_real"] + ev["rmd_over_cap_pre_nd_p2"]["usd_real"]
            rb_sum = ev["roth_retainer_breach_p1"]["usd_real"] + ev["roth_retainer_breach_p2"]["usd_real"]
            rb = ev["roth_retainer_breach"]["usd_real"]
            net_le = ev["xmax_other_room_net"]["usd_real"] <= ev["xmax_other_room"]["usd_real"] + 0.01
            c = {"lead_path_years": lead_py, "rmd_over_cap_path_years_before_nd": pre_py,
                 "lead_usd": lead_usd, "split_usd": split_usd, "retainer_by_person_usd": rb_sum, "retainer_usd": rb,
                 "net_le_pre_cap": bool(net_le)}
            c["pass"] = bool(lead_py == pre_py and abs(lead_usd - split_usd) <= 0.05 + 1e-9 * abs(lead_usd)
                             and abs(rb_sum - rb) <= 0.05 + 1e-9 * abs(rb) and net_le)
            if v == "VM2r":
                o_off = rules2.replay_v2(R, rates, V)
                c["counters_on_off_identical"] = bool(np.array_equal(o["bequest_real"], o_off["bequest_real"])
                                                      and np.array_equal(o["success"], o_off["success"]))
                c["guard_blocked_usd"] = ev["vm2r_blocked"]["usd_real"]
                o2 = rules2.replay_v2(R, rates, VM2)
                c["equals_VM2_bit_for_bit"] = bool(np.array_equal(o["bequest_real"], o2["bequest_real"])
                                                   and np.array_equal(o["success"], o2["success"]))
                c["pass"] = bool(c["pass"] and c["counters_on_off_identical"]
                                 and (ev["vm2r_blocked"]["path_years"] > 0 or c["equals_VM2_bit_for_bit"]))
            r[v] = c
        # (c) one year at a time, the same state for V0, VM2 and VM2r (V0's path)
        o0 = rules2.replay_v2(R, rates, V0, detail=True)
        e_net = e_net0 = e_guard = 0.0
        bad_into = 0
        yrs = 0
        for n in range(P.N):
            if not np.any(R.fx[:, n] > 0):
                continue
            b = o0["bal_in_n"][:, :, :, n]
            res = {}
            for v, V in (("V0", V0), ("VM2", VM2), ("VM2r", VM2r)):
                Y, s = year2_at(R, rates, n, b)
                _, x, info = rules2.rule_variant2(Y, s, V, track=True)
                res[v] = (x, info)
            dX = rules2.hh(res["VM2"][0]) - rules2.hh(res["V0"][0])
            e_net = max(e_net, maxdiff(dX, res["VM2"][1]["room_net"]))
            e_net0 = max(e_net0, maxdiff(dX, res["V0"][1]["room_net"]))
            e_guard = max(e_guard, maxdiff(res["VM2r"][1]["vm2_moved"] + res["VM2r"][1]["guard_blocked"],
                                           res["VM2"][1]["vm2_moved"]))
            for k in range(2):
                if R.roth_draw_next4[k, n]:
                    # VM2r adds nothing to k's conversion over V0 in a year k's Roth is drawn in n+1..n+4
                    bad_into += int(np.sum(res["VM2r"][1]["x_pre_cap"][:, k] > res["V0"][1]["x_pre_cap"][:, k] + 1e-9))
            yrs += 1
        r["one_year"] = {"years": yrs, "net_vs_VM2_room_net_err": e_net, "net_vs_V0_room_net_err": e_net0,
                         "VM2r_moved_plus_blocked_vs_VM2_moved_err": e_guard, "VM2r_moves_into_guarded_spouse": bad_into,
                         "roth_draw_next4_years": [int(v) for v in R.roth_draw_next4.sum(1)]}
        r["one_year"]["pass"] = bool(e_net <= 1e-6 and e_net0 <= 1e-6 and e_guard <= 1e-9 and bad_into == 0)
        r["pass"] = all(x["pass"] for x in r.values())
        ok &= bool(r["pass"])
        out[cid] = r
    return ok, out


def main():
    t0 = time.perf_counter()
    res = {}
    with grid.cpu_lock("married E5 Tier 2"):
        for fn in TESTS:
            t = time.perf_counter()
            try:
                ok, detail = fn()
            except Exception as e:  # noqa: BLE001
                import traceback

                ok, detail = False, {"error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-1500:]}
            res[fn.__name__] = {"pass": bool(ok), "wall_s": round(time.perf_counter() - t, 1), "detail": detail}
            print(fn.__name__, "PASS" if ok else "FAIL", res[fn.__name__]["wall_s"], flush=True)
    ok = all(r["pass"] for r in res.values())
    out = {"check": "E5 Tier 2", "ok": ok, "date_pin": mc.DATE_PIN, "tier2_rev": rules2.TIER2_REV,
           "wall_s": round(time.perf_counter() - t0, 1), "tests": res}
    print("ok:", ok, "->", mc.jdump(out, "e5_tier2.json"), flush=True)


if __name__ == "__main__":
    main()
