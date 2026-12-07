"""Check E5 (married/design.md E): unit tests for Tier 1 and the step's variants and counters.

No Owl solve: synthetic plans (SimpleNamespace) for the guards, and the cached pilot setups (rules/out/setup_cache,
date pinned) for the rest. Tier 2 tests (Year2 with P = 2 and P = 3, the deposit split, the per-person splits,
the HSA group room, deceased_share_after_death) are not run: Tier 2 is not built in this pilot (owner override).

Tests:
 1 holder detection (rb.holders): one holder, a switch at n_d to i_s, two holders, a switch at the wrong year,
   a switch to the wrong person, a non-holder flow above $10;
 2 the A.6 guards of the married params_from_plan on synthetic plans: eta optimized, a beneficiary fraction 0.5,
   two holders, a switch at the wrong year, a survivor aged 58 at n_d; a clean synthetic plan passes every guard;
 3 VM1's head_n against a hand calculation from Owl's own bracket widths (DeltaBar_tn) on IV-1_r3's interior
   conversion years (and every plan year), both plans;
 4 rb.irmaa_tier / rb.irmaa_premium against rb.medicare (exact), every Medicare year of IV-1_r3 and IV-1_r3@S2
   at MAGI on both sides of every threshold;
 5 Variant refusals (__post_init__) and the new variants' definitions (one switch each on V0);
 6 the VM5 and V7 slot orders on a numeric example (VM5: Roth last);
 7 VM4's threshold (irmaa_guard_threshold): each plan tier, the frozen top tier, no guard past the plan, without
   Medicare in n + 2 or in the top tier;
 8 VM4's cut (_irmaa_guard) on mc100 paths, the plan tier set to 0 and conversions set to cross the threshold
   by $10k-$40k on every path: every path cut, MAGI after the cut within [thr - 1.5, thr - 0.5], the
   conversion never raised, withdrawals untouched;
 9 rules.roth_floor against a direct loop of Owl's roth_maturation row, with a holder switch and past conversions;
10 death_transfer on the S2 mean path: one event, in year n_d - 1, equal to the household balance at n_d;
11 rmd_over_cap_p1 + rmd_over_cap_p2 = rmd_over_cap (path-years and dollars) on M1 and S2 cells;
12 income_cap_cut_headroom only in plan-years with head_n >= $5k (real) and never above income_cap_binding;
13 VS1's window: years n_d - 3 .. n_d - 1 on S2, none on M1 and on a single plan;
14 survivor_rmd_unmodeled: 0 with the token; counted when the survivor's RMD row is switched off;
15 computed_events of the new variants (audit round 1: irmaa_guard_short and irmaa_guard_missed with VM4 only);
16 (audit round 1) VM4's guard events on IV-1_r3, base scenario, mc100, optimized plan, with the plan's tiers (0
   in every year) and with every tier set to 1 (the threshold one step up): irmaa_guard_short and irmaa_guard_undone recomputed independently
   in each year from the same start-of-year MAGI (rules._magi at the decisions before and after the top-up, the
   threshold from rules.irmaa_guard_threshold) and matched path by path; irmaa_guard_missed equals, year by
   year and path by path, the guard's cut in n and irmaa_tier_above_plan in n + 2; missed within cut. The old
   undone count (every year with MAGI above the threshold after the top-up) is reported beside the new one.
Output: checks/out/e5_units.json
"""

import dataclasses
import types

import mcommon as mc
import numpy as np

import replay_base as rb
import rules

np.seterr(all="ignore")
TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


def fake_plan(N=6, nd=None, i_s=-1, flows=None, eta_opt=False, phi=(1, 1, 1, 1), n595=(0, 0)):
    """A two-person namespace with what the guards read (zeros elsewhere)."""
    nd = N if nd is None else nd
    z = np.zeros((2, N))
    p = types.SimpleNamespace(
        N_i=2, N_n=N, n_d=nd, i_d=0, i_s=i_s, omega_in=z, netinv_in=z, piBar_in=z, spiaBar_in=z, Lambda_in=z,
        qcd_in=z, other_inc_in=z, kappa_ijn=np.zeros((2, 4, N)), gain_fraction_in=None, etaOptimize=eta_opt,
        phi_j=np.array(phi, float), n595=np.array(n595), b_ijn=np.zeros((2, 4, N + 1)), w_ijn=np.zeros((2, 4, N)),
        x_in=np.zeros((2, N)), d_in=np.zeros((2, N)))
    p.b_ijn[0, 1, :] = 1e5
    if flows:
        flows(p)
    return p


def raises(fn, *a):
    try:
        fn(*a)
    except AssertionError as e:
        return "assert", str(e)
    except Exception as e:  # noqa: BLE001  past the guards, the namespace lacks the tax inputs
        return "past_guards", f"{type(e).__name__}"
    return "none", ""


@test
def t01_holders():
    out = {}
    h, _ = rb.holders(fake_plan())
    out["one_holder"] = h.tolist() == [0] * 6

    def s2(p):
        p.b_ijn[0, :, 4:] = 0
        p.b_ijn[1, 1, 4:] = 1e5
        p.b_ijn[1, 1, :4] = 3.0  # the token, under $10

    h, _ = rb.holders(fake_plan(nd=4, i_s=1, flows=s2))
    out["switch_at_nd"] = h.tolist() == [0, 0, 0, 0, 1, 1]

    def two(p):
        p.b_ijn[1, 0, 2] = 50.0

    out["two_holders_refused"] = raises(rb.holders, fake_plan(flows=two))[0] == "assert"

    def wrong_year(p):
        p.b_ijn[0, :, 3:] = 0
        p.b_ijn[1, 1, 3:] = 1e5

    out["switch_wrong_year_refused"] = raises(rb.holders, fake_plan(nd=4, i_s=1, flows=wrong_year))[0] == "assert"

    def wrong_person(p):
        p.b_ijn[0, :, 4:] = 0
        p.b_ijn[1, 1, 4:] = 1e5

    out["switch_wrong_person_refused"] = raises(rb.holders, fake_plan(nd=4, i_s=0, flows=wrong_person))[0] == "assert"

    def flow(p):
        p.w_ijn[1, 0, 2] = 11.0

    out["nonholder_flow_refused"] = raises(rb.holders, fake_plan(flows=flow))[0] == "assert"
    return all(out.values()), out


@test
def t02_guards():
    pm = rb._params_married
    cases = {
        "clean": fake_plan(),
        "eta_optimized": fake_plan(eta_opt=True),
        "phi_half": fake_plan(phi=(1, 0.5, 1, 1)),
        "two_holders": fake_plan(flows=lambda p: p.b_ijn[1, 0].__setitem__(slice(None), 50.0)),
        "switch_wrong_year": fake_plan(nd=4, i_s=1, flows=lambda p: (p.b_ijn[0, :, 3:].__setitem__(slice(None), 0),
                                                                      p.b_ijn[1, 1, 3:].__setitem__(slice(None), 1e5))),
        "survivor_58": fake_plan(nd=4, i_s=1, n595=(0, 6), flows=lambda p: (
            p.b_ijn[0, :, 4:].__setitem__(slice(None), 0), p.b_ijn[1, 1, 4:].__setitem__(slice(None), 1e5))),
    }
    want = {"clean": "past_guards", "eta_optimized": "eta optimized", "phi_half": "beneficiary fraction",
            "two_holders": "two holders", "switch_wrong_year": "holder switch", "survivor_58": "under 59"}
    out = {}
    for k, p in cases.items():
        kind, msg = raises(pm, p, 1.0)
        out[k] = {"result": kind, "message": msg[:120],
                  "pass": (kind == "past_guards") if k == "clean" else (kind == "assert" and want[k] in msg)}
    return all(v["pass"] for v in out.values()), out


@test
def t03_head():
    out = {}
    ok = True
    for cid in ("IV-1_r3", "IV-1_r3@S2", "IV-1_r3@single"):
        r = mc.rs(cid)
        for w in ("optimized", "base"):
            a, R = r.plan_arrays[w], r.R[w]
            N = R.P.N
            G = a["G_n"][:N]
            x = a["x_in"][:, :N].sum(0)
            hand = np.zeros(N)
            for n in range(N):
                tops = np.cumsum(a["DeltaBar_tn"][:, n])[:-1]  # Owl's own widths at the plan's gamma
                edges = np.r_[0.0, tops]
                tol = a["gamma_n"][n]
                cand = edges[edges >= G[n] - tol]
                hand[n] = max(0.0, cand.min() - G[n]) if len(cand) else 0.0
            interior = [n for n in range(N) if 1.0 < x[n] < 100_000 * (1.67 if "xmax" in cid else 1.0) - 1.0]
            d_all = float(np.max(np.abs(hand - R.head)))
            rows = [{"n": n, "x": round(float(x[n]), 2), "G": round(float(G[n]), 2), "head_hand": round(float(hand[n]), 4),
                     "head": round(float(R.head[n]), 4)} for n in interior]
            out[f"{cid} {w}"] = {"interior_conversion_years": len(interior), "max_abs_diff_all_years": d_all,
                                 "interior": rows if cid == "IV-1_r3" else rows[:3]}
            ok &= d_all <= 0.01
    return ok, out


@test
def t04_irmaa_tier():
    worst = 0.0
    checked = 0
    for cid in ("IV-1_r3", "IV-1_r3@S2"):
        P = mc.rs(cid).R["optimized"].P
        gp = P.gamma_plan[None, :]
        for n in range(P.N):
            if P.med_frac[n] <= 0:
                continue
            from owlplanner import tax_federal as tx

            br = tx.irmaaBrackets[P.med_status[n]] * P.gamma_plan[n]
            m = np.concatenate([[0.0], np.ravel([[b - 0.01, b, b + 0.01] for b in br[1:]]), [br[-1] * 3]])
            g = np.full(len(m), P.gamma_plan[n])
            gam = np.repeat(gp, len(m), axis=0)
            a = rb.medicare(P, n, g, gam, m)
            b = rb.irmaa_premium(P, n, g, rb.irmaa_tier(P, n, g, gam, m))
            worst = max(worst, float(np.max(np.abs(a - b))))
            checked += len(m)
    return worst == 0.0, {"points": checked, "max_abs_diff": worst}


@test
def t05_variants():
    V = rules.Variant
    bad = {"cap_target_bad": dict(cap_target="x"), "edge_without_cap": dict(cap_target="edge", income_cap=False),
           "window_without_edge": dict(edge_window=3), "window_zero": dict(cap_target="edge", edge_window=0),
           "guard_both_plans": dict(irmaa_guard=True), "guard_no_conversions": dict(irmaa_guard=True, conversions=False,
                                                                                     optimized_only=True),
           "roth_last_without_cap": dict(topup="cap_room_roth_last", income_cap=False), "topup_bad": dict(topup="x")}
    out = {}
    for k, kw in bad.items():
        try:
            V("T", "t", **kw)
            out[k] = False
        except ValueError:
            out[k] = True
    v0 = dataclasses.asdict(rules.VARIANTS["V0"])
    diffs = {}
    for name in rules.NEW_VARIANTS:
        d = dataclasses.asdict(rules.VARIANTS[name])
        diffs[name] = sorted(k for k in d if k not in ("name", "label") and d[k] != v0[k])
    want = {"VM1": ["cap_target"], "VM4": ["irmaa_guard", "optimized_only"], "VM5": ["topup"],
            "VS1": ["cap_target", "edge_window"]}
    out["switches_from_V0"] = diffs
    return all(v for k, v in out.items() if k != "switches_from_V0") and diffs == want, out


@test
def t06_slots():
    slots = np.array([[10.0, 5.0, 3.0, 7.0, 4.0]])  # taxable, pre-tax within L, HSA, Roth, pre-tax above L
    E = np.array([25.0])
    v7 = rules.order_fill(E, slots, rules.CAP_ROOM_ORDER["cap_room"])[0]
    vm5 = rules.order_fill(E, slots, rules.CAP_ROOM_ORDER["cap_room_roth_last"])[0]
    out = {"v7_take": v7.tolist(), "vm5_take": vm5.tolist(),
           "vm5_order_roth_last": rules.CAP_ROOM_ORDER["cap_room_roth_last"][-1] == rules.CAP_ROOM_SLOTS.index("roth")}
    ok = v7.tolist() == [10, 5, 3, 7, 0] and vm5.tolist() == [10, 5, 3, 3, 4] and out["vm5_order_roth_last"]
    return ok, out


def year_obj(R, rates, n):
    """A rules.Year at year n on the paths, built as replay_v builds it (balances: the plan's own, scaled)."""
    P = R.P
    Pn, N = rates.shape[0], P.N
    tau = rates[:, :N, :]
    gamma = np.ones((Pn, N + 1))
    gamma[:, 1:] = np.cumprod(1.0 + tau[:, :, 3], axis=1)
    fak = np.einsum("kn,pnk->pn", P.alpha[0, 1:, :], np.maximum(0.0, tau[:, :, 1:]))
    cgr = np.maximum(0.0, np.roll(tau[:, :, 0], 1, axis=1) - P.mu)
    s = gamma[:, n] / P.gamma_plan[n]
    b = R.b_plan[:, n][None, :] * s[:, None]
    need = P.need_real * gamma[:, n] * P.xi[n] / P.xi[0]
    magi2 = np.full(Pn, R.magi_plan[n - 2] if n >= 2 else 0.0) * s
    return rules.Year(R, n, gamma[:, n], gamma, fak[:, n], cgr[:, n], b, need, magi2), s


@test
def t07_threshold():
    from owlplanner import tax_federal as tx

    r = mc.rs("IV-1_r3")
    R = r.R["optimized"]
    P = R.P
    rates = r.plan_arrays["optimized"]["tau_kn"][:, :P.N].T[None].copy()
    out = {}
    ok = True
    n = 10
    Y, s = year_obj(R, rates, n)
    br = tx.irmaaBrackets[P.med_status[n + 2]]
    gexp = Y.g * (1 + R.tau_exp[n, 3]) * (1 + R.tau_exp[n + 1, 3])
    for k in range(6):
        Rk = dataclasses.replace(R, irmaa_plan_tier=np.full(P.N, k))
        Y.R = Rk
        thr = rules.irmaa_guard_threshold(Y, s)
        if k <= 3:
            exp = br[1 + k] * gexp
        elif k == 4:
            exp = br[-1] * gexp / Y.gamma[:, P.nfrozen]
        else:
            exp = np.full(1, np.inf)
        good = bool(np.allclose(thr, exp, rtol=0, atol=1e-6) or (np.isinf(exp).all() and np.isinf(thr).all()))
        out[f"tier_{k}"] = {"thr": float(thr[0]), "expected": float(exp[0]), "pass": good}
        ok &= good
    Y.R = R
    Y2, s2 = year_obj(R, rates, P.N - 2)
    out["past_plan_is_inf"] = bool(np.isinf(rules.irmaa_guard_threshold(Y2, s2)).all())
    no_med = [m for m in range(P.N - 2) if P.med_frac[m + 2] <= 0]
    if no_med:
        Y3, s3 = year_obj(R, rates, no_med[0])
        out["no_medicare_is_inf"] = bool(np.isinf(rules.irmaa_guard_threshold(Y3, s3)).all())
    ok &= out["past_plan_is_inf"] and out.get("no_medicare_is_inf", True)
    return ok, out


@test
def t08_guard_cut():
    import cases

    r = mc.rs("IV-1_r3")
    rates, Rs, _ = cases.scenario_inputs(r, "base", "mc100")
    R = Rs["optimized"]
    P = R.P
    out = {}
    ok = True
    for n in (5, 12, 20):
        Y, s = year_obj(R, rates, n)
        # a tight guard: the plan's tier set to 0 every year, so the threshold is the first IRMAA step
        Y.R = dataclasses.replace(R, irmaa_plan_tier=np.zeros(P.N, int))
        b = Y.b
        w = R.fw[:, n][None, :] * b
        w0 = w.copy()
        # conversions that cross the threshold on every path by $10k-$40k (spread over the paths), within the
        # pre-tax left after w1
        thr0 = rules.irmaa_guard_threshold(Y, s)
        with Y.start_of_year_view():
            magi0 = rules._magi(Y, w, np.zeros(len(s)))
        over = np.linspace(10_000.0, 40_000.0, len(s)) * s
        x = np.clip(thr0 - magi0 + over, 0.0, b[:, 1] - w[:, 1])
        x_new, cut, thr = rules._irmaa_guard(Y, s, w, x)
        with Y.start_of_year_view():
            magi = rules._magi(Y, w, x_new)
        left = (cut > 0) & (x_new > 1e-6)
        zero = (cut > 0) & (x_new <= 1e-6)
        row = {"paths_cut": int((cut > 0).sum()), "paths_cut_to_zero": int(zero.sum()),
               "never_raised": bool(np.all(x_new <= x + 1e-9)), "w_untouched": bool(np.array_equal(w, w0)),
               "magi_minus_thr_where_left": [round(float(v), 3) for v in
                                             ((magi - thr)[left].min(), (magi - thr)[left].max())] if left.any() else None}
        row["paths"] = len(s)
        row["thr_real_first_path"] = round(float(thr[0] / Y.g[0]), 2)
        good = row["never_raised"] and row["w_untouched"] and row["paths_cut"] == len(s) and left.any() and (
            row["magi_minus_thr_where_left"][0] >= -1.5 and row["magi_minus_thr_where_left"][1] <= -0.5)
        row["pass"] = bool(good)
        out[f"year_{n}"] = row
        ok &= good
    return ok, out


@test
def t09_floor():
    rng = np.random.default_rng(7)
    Pn, N = 3, 12
    Ret = np.zeros((Pn, 4, N))
    Ret[:, 2, :] = rng.normal(0.05, 0.1, (Pn, N))
    x_hist = rng.uniform(0, 1e5, (Pn, N))
    hold = np.array([0] * 7 + [1] * 5)
    past = np.array([0.0, 1000.0, 0.0, 2000.0, 3000.0])  # years -5 .. -1
    R = types.SimpleNamespace(roth_x_past=past)
    worst = 0.0
    for n in range(N):
        F = rules.roth_floor(R, Ret, x_hist, hold, n)
        ref = np.zeros(Pn)
        for p in range(Pn):
            cg = 1.0
            for dn in range(1, 6):
                nn = n - dn
                if nn >= 0:
                    cg *= 1 + Ret[p, 2, nn]
                    if dn <= 4 and hold[nn] == hold[n]:
                        ref[p] += x_hist[p, nn] * cg
                else:
                    cg *= 1.10
                    if dn <= 4 and hold[n] == hold[0]:
                        ref[p] += past[5 + nn] * cg
        worst = max(worst, float(np.max(np.abs(F - ref))))
    F7 = rules.roth_floor(R, Ret, x_hist, hold, 7)  # the switch year: no conversion of the new holder yet
    return worst < 1e-6 and bool(np.all(F7 == 0)), {"max_abs_diff": worst, "floor_at_switch_year": F7.tolist()}


def mean_run(cid, plan="optimized", variant="V0"):
    r = mc.rs(cid)
    R = r.R[plan]
    rates = r.plan_arrays[plan]["tau_kn"][:, :R.P.N].T[None].copy()
    C = rules.Counters(1, R.P.N)
    o = rules.replay_v(R, rates, rules.VARIANTS[variant], rules.PRIMARY, detail=True, C=C)
    return r, R, o, C


@test
def t10_death_transfer():
    out = {}
    ok = True
    for cid in ("IV-1_r3@S2", "IV-1_r0@S2-60", "IV-1_r5@S1", "IV-1_r3"):
        r, R, o, C = mean_run(cid)
        e = C.ev["death_transfer"]
        nd = int(R.P.n_d)
        if cid.endswith(("@S2", "@S2-60")):
            bal = float(o["bal_n"][0, :, nd].sum() / o["gamma"][0, nd])
            good = e["py"] == 1 and int(np.flatnonzero(e["by_year"])[0]) == nd - 1 and abs(e["usd"] - bal) < 1e-6
            out[cid] = {"events": e["py"], "year": int(np.flatnonzero(e["by_year"])[0]), "n_d": nd,
                        "usd_real": e["usd"], "balance_at_nd_real": bal, "pass": bool(good)}
        else:
            good = e["py"] == 0
            out[cid] = {"events": e["py"], "pass": bool(good)}
        ok &= good
    return ok, out


@test
def t11_rmd_split():
    import cases

    out = {}
    ok = True
    for cid in ("IV-1_r3", "IV-1_r3@S2", "BU-1_r0"):
        r = mc.rs(cid)
        rates, Rs, _ = cases.scenario_inputs(r, "base", "mc100")
        R = Rs["optimized"]
        C = rules.Counters(len(rates), R.P.N)
        rules.replay_v(R, rates, rules.VARIANTS["V0"], rules.PRIMARY, C=C)
        a, p1, p2 = C.ev["rmd_over_cap"], C.ev["rmd_over_cap_p1"], C.ev["rmd_over_cap_p2"]
        good = a["py"] == p1["py"] + p2["py"] and abs(a["usd"] - p1["usd"] - p2["usd"]) < 1e-3 * max(1.0, a["usd"])
        if getattr(R.P, "holder", None) is not None:
            hold = R.P.holder
            good &= bool(np.all(p2["by_year"][hold == 0] == 0) and np.all(p1["by_year"][hold == 1] == 0))
        else:
            good &= p2["py"] == 0
        out[cid] = {"rmd_over_cap": a["py"], "p1": p1["py"], "p2": p2["py"], "pass": bool(good)}
        ok &= good
    return ok, out


@test
def t12_headroom_counter():
    import cases

    out = {}
    ok = True
    for cid in ("IV-1_r3", "IV-1_r3@S2", "BU-1_r0", "IV-4_r3"):
        r = mc.rs(cid)
        rates, Rs, _ = cases.scenario_inputs(r, "base", "mc100")
        R = Rs["optimized"]
        C = rules.Counters(len(rates), R.P.N)
        rules.replay_v(R, rates, rules.VARIANTS["V0"], rules.PRIMARY, C=C)
        h = C.ev["income_cap_cut_headroom"]
        big = R.head / R.P.gamma_plan[:R.P.N] >= rules.HEAD_MIN_REAL
        good = bool(np.all(h["by_year"][~big] == 0) and np.all(h["by_year"] <= C.ev["income_cap_binding"]["by_year"]))
        out[cid] = {"path_years": h["py"], "plan_years_head_ge_5k": int(big.sum()),
                    "binding_path_years": C.ev["income_cap_binding"]["py"], "pass": good}
        ok &= good
    return ok, out


@test
def t13_vs1_window():
    out = {}
    V = rules.VARIANTS["VS1"]
    for cid in ("IV-1_r3@S2", "IV-1_r3@S1", "IV-1_r3", "BU-1_r0", "IV-1_r3@single"):
        R = mc.rs(cid).R["optimized"]
        yrs = [n for n in range(R.P.N) if rules._edge_year(R, V, n)]
        out[cid] = {"n_d": R.n_d, "window_years": yrs}
    ok = (out["IV-1_r3@S2"]["window_years"] == list(range(out["IV-1_r3@S2"]["n_d"] - 3, out["IV-1_r3@S2"]["n_d"]))
          and out["IV-1_r3@S1"]["window_years"] == list(range(out["IV-1_r3@S1"]["n_d"] - 3, out["IV-1_r3@S1"]["n_d"]))
          and out["IV-1_r3"]["window_years"] == [] and out["BU-1_r0"]["window_years"] == []
          and out["IV-1_r3@single"]["window_years"] == [])
    return ok, out


@test
def t14_survivor_rmd():
    r, R, o, C = mean_run("IV-1_r3@S2")
    with_token = C.ev["survivor_rmd_unmodeled"]["py"]
    rmd_on = R.P.rmd_on.copy()
    rmd_on[1, :] = False
    R2 = dataclasses.replace(R, P=dataclasses.replace(R.P, rmd_on=rmd_on))
    rates = r.plan_arrays["optimized"]["tau_kn"][:, :R.P.N].T[None].copy()
    C2 = rules.Counters(1, R.P.N)
    rules.replay_v(R2, rates, rules.VARIANTS["V0"], rules.PRIMARY, C=C2)
    without = C2.ev["survivor_rmd_unmodeled"]["py"]
    nd = int(R.P.n_d)
    return with_token == 0 and without == R.P.N - nd, {"with_token": with_token, "rmd_row_off": without,
                                                       "survivor_years": R.P.N - nd}


@test
def t15_computed():
    out = {v: sorted(set(rules.B5_EVENTS) & set(rules.computed_events(rules.VARIANTS[v])))
           for v in ("V0", "V1", "V5", "VM1", "VM4", "VM5", "VS1")}
    guard = ("irmaa_guard_cut", "irmaa_guard_undone", "irmaa_guard_short", "irmaa_guard_missed")
    ok = (all(k in out["VM4"] for k in guard) and not any(k in out[v] for k in guard for v in out if v != "VM4")
          and "income_cap_cut_headroom" not in out["V1"] and "rmd_over_cap_p1" not in out["V5"]
          and "roth_retainer_breach" in out["V1"])
    return ok, out


@test
def t16_guard_events():
    """(audit round 1) irmaa_guard_short / _undone / _missed against an independent recomputation."""
    import cases

    r = mc.rs("IV-1_r3")
    rates, Rs, _ = cases.scenario_inputs(r, "base", "mc100")
    R0 = Rs["optimized"]
    V = rules.VARIANTS["VM4"]
    orig = rules._record
    out, ok = {}, True
    # the optimized plan's tier is 0 in every year (the tightest guard); "tiers_1" moves every threshold one step up
    for tag, R in (("plan_tiers", R0), ("tiers_1", dataclasses.replace(R0, irmaa_plan_tier=np.ones(R0.P.N, int)))):
        cap = {k: {} for k in ("ind_short", "ind_undone", "info_short", "info_undone", "old_undone")}

        class Rec(rules.Counters):
            def __init__(self, *a):
                super().__init__(*a)
                self.masks = {}

            def add(self, name, n, mask, usd_real=None):
                m = np.asarray(mask, bool).copy()
                d = self.masks.setdefault(name, {})
                d[n] = d[n] | m if n in d else m
                super().add(name, n, mask, usd_real)

        def rec(C, Y, V_, s, g, w, x, d, spend, need, fail, info):
            if V_.irmaa_guard and "irmaa_short" in info:
                n = Y.n
                w_base = w - info["take"]
                thr = rules.irmaa_guard_threshold(Y, s)
                with Y.start_of_year_view():
                    mb, me = rules._magi(Y, w_base, x), rules._magi(Y, w, x)
                fin = np.isfinite(thr)
                cap["ind_short"][n] = np.where(fin, mb - thr, -np.inf)
                cap["ind_undone"][n] = np.where(fin, me - np.maximum(thr, mb), -np.inf)
                cap["old_undone"][n] = np.where(fin, me - thr, -np.inf)
                cap["info_short"][n], cap["info_undone"][n] = info["irmaa_short"], info["irmaa_undone"]
            return orig(C, Y, V_, s, g, w, x, d, spend, need, fail, info)

        rules._record = rec
        try:
            C = Rec(rates.shape[0], R.P.N)
            rules.replay_v(R, rates, V, rules.PRIMARY, C=C)
        finally:
            rules._record = orig
        N, Pn = R.P.N, rates.shape[0]
        zero = np.zeros(Pn, bool)
        mk = lambda name, n: C.masks.get(name, {}).get(n, zero)  # noqa: E731
        years = sorted(cap["info_short"])

        def close(a, b):
            fa, fb = np.isfinite(a), np.isfinite(b)
            return bool(np.array_equal(fa, fb) and np.allclose(a[fa], b[fb], rtol=0, atol=1e-6))

        same_short = all(close(cap["ind_short"][n], cap["info_short"][n]) for n in years)
        same_undone = all(close(cap["ind_undone"][n], cap["info_undone"][n]) for n in years)
        mask_short = all(np.array_equal(mk("irmaa_guard_short", n), cap["ind_short"][n] > rules.TOL) for n in years)
        mask_undone = all(np.array_equal(mk("irmaa_guard_undone", n), cap["ind_undone"][n] > rules.TOL)
                          for n in years)
        missed_ok = all(np.array_equal(mk("irmaa_guard_missed", n),
                                       mk("irmaa_guard_cut", n) & mk("irmaa_tier_above_plan", n + 2))
                        for n in range(N))
        within = all(not np.any(mk("irmaa_guard_missed", n) & ~mk("irmaa_guard_cut", n)) for n in range(N))
        ev = C.summary(V)["events"]
        row = {"years_tracked": len(years), "short_values_match": same_short, "undone_values_match": same_undone,
               "short_mask_match": mask_short, "undone_mask_match": mask_undone,
               "missed_equals_cut_and_above_in_n_plus_2": missed_ok, "missed_within_cut": within,
               "path_years": {k: ev[k]["path_years"] for k in ("irmaa_guard_cut", "irmaa_guard_short",
                                                                "irmaa_guard_undone", "irmaa_guard_missed",
                                                                "irmaa_tier_above_plan")},
               "old_undone_path_years": int(sum(int((cap["old_undone"][n] > rules.TOL).sum()) for n in years)),
               "old_undone_and_short_path_years": int(sum(int(((cap["old_undone"][n] > rules.TOL)
                                                                & (cap["ind_short"][n] > rules.TOL)).sum())
                                                           for n in years))}
        good = all(row[k] for k in ("short_values_match", "undone_values_match", "short_mask_match",
                                    "undone_mask_match", "missed_equals_cut_and_above_in_n_plus_2",
                                    "missed_within_cut")) and len(years) > 0
        if tag == "plan_tiers":
            good &= row["path_years"]["irmaa_guard_cut"] > 0 and row["path_years"]["irmaa_guard_missed"] > 0
        row["pass"] = bool(good)
        out[tag] = row
        ok &= good
    return ok, out


def main():
    res = {}
    for fn in TESTS:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        res[fn.__name__] = {"pass": bool(ok), "detail": detail}
        print(fn.__name__, "PASS" if ok else "FAIL", flush=True)
    ok = all(v["pass"] for v in res.values())
    out = {"check": "E5", "ok": ok, "tests": len(res), "passed": sum(v["pass"] for v in res.values()),
           "not_run": "Tier 2 tests (Year2 P=2/P=3, deposit split, per-person splits, HSA group room, "
                      "deceased_share_after_death): Tier 2 is not built in this pilot (owner override)",
           "results": res}
    print("E5 ok:", ok, "->", mc.jdump(out, "e5_units.json"))


if __name__ == "__main__":
    main()
