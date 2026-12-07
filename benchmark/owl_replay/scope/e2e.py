"""End-to-end engine time of the proposed pipeline, one run = both plans (base and optimized).

usage: CFG=today|F03 e2e.py <case> <bank> <scenario> <reps> [--truth]
  bank      mc100 | s1001x1000 | s2002x200
  scenario  base | social_security_cut | higher_inflation   (an advisor-chosen shock)
  --truth   also run OwlCore.simulate unchanged on every path for both plans, under the
            scenario, and compare (Owl under the same CFG).

Stages, timed with perf_counter, imports excluded:
  A  settle the optimum (OwlCore.settle), the optimized strategy, the base plan as it stands
     solved once with zero conversions pinned (gives the base plan's withdrawals); rule params
  B  R7 replay, seven figures, both plans (rules.figures with per-path output) -> FIRST ANSWER
  C  Owl check, both plans batched together (heterogeneous jobs, one pool call per stage):
       C1 maxSpending: 2% band (rule-failing paths within 2% below the need) + shocked band
          of each stress (shocked failures the rule funds at 0.98 x need: one replay)
       C2 maxBequest on band paths Owl funds; maxSpending on the p10 window (+-3 ranks) and
          the shortfall window (+-3 ranks around the median failing path), picked after the
          band substitution
       C3 maxBequest on the median-heirs window (+-5 ranks), picked after C2
     -> CHECKED FIGURES
  D  tail check, top and bottom 10%, both plans:
       D0 ranking (replay only): bottom by the rule's sustainable spending (the cheap
          bisection already in B), top by the rule's heirs; 10-step bisection of the rule's
          spending on the top paths on [need, 4 need] (for the headroom measure)
       D1 maxSpending on tail paths not solved already; D2 maxBequest on tail paths Owl funds
     -> TAIL MEASURES (as tails/measures.py defines them)
Owl answers already computed in C are reused in D. Templates: as OwlCore.simulate and _stress
build them (pins = OWL_SIMULATOR_CARRY). Pool: vpatch MAP (today: the adapter's thread pool;
F03: warm start + relTol 1e-3 + 4-process fork pool, damping 0.3).
Output: out/e2e_<cfg>_<bank>_<case>_<scenario>.json
"""

import os
import sys

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
sys.path.insert(0, f"{SCR}/perf/damping/verify")
import vpatch  # noqa: E402  first: installs CFG on Owl and the adapter

sys.path.insert(0, f"{SCR}/replay_scope/rules")
import dataclasses  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

import rules  # noqa: E402  the rules agent's final code, read only
import vcases  # noqa: E402
from analyst_agent.counterfactual import BASE, Carry, StrategyForm  # noqa: E402
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402
from analyst_agent.placeholders import MARKET_SETS, MarketSet  # noqa: E402

OUT = f"{SCR}/replay_scope/scope/out"
CASE, BANK, SCEN, REPS = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
TRUTH = "--truth" in sys.argv
PLANS = ("base", "optimized")
BANKS = {"mc100": MARKET_SETS["owl-mc-v0"], "s2002x200": MarketSet("owl-mc-chk", 200, 2002, "run"),
         "s1001x1000": MarketSet("owl-mc-1000", 1000, 1001, "run")}


def xmax(core):
    from owlplanner import utils as u

    o = core._options()
    if "maxRothConversion" not in o:
        return float("inf")
    v = u.get_monetary_option(o, "maxRothConversion", -1)
    return float("inf") if v < 0 else float(v)


def solve_jobs(core, jobs):
    """One pool call for heterogeneous jobs (template, rates, objective, options)."""
    if not jobs:
        return []
    res = vpatch.MAP(lambda j: vpatch._diag_on_path(core, *j), jobs)
    return [v for v, _, _ in res]


def bisect(R, rates, lo0, hi0, iters=10):
    lo, hi = np.full(len(rates), lo0, float), np.full(len(rates), hi0, float)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = rules.replay(R, rates, "R7", need_real=mid)["success"]
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    return lo


def window(order, pos, k):
    return order[max(0, int(np.floor(pos)) - k + 1): int(np.ceil(pos)) + k]


def one_run():
    t = {}
    t0 = time.perf_counter()
    # ---------------------------------------------------------------- A: optimum, base plan, params
    core = OwlCore(OwlCase.from_document(vcases.CASES[CASE]()), "e2e")
    lib = market.owl_library()
    base_sc = lib.resolve(BASE)
    scen = lib.resolve(SCEN) if SCEN != "base" else base_sc
    T = core.target()
    opt = core.settle(lambda: core.build(base_sc))
    strat = {"optimized": core.strategy(opt, "Recommended", "recommended", BASE), "base": core.as_it_stands()}
    base_solved = core.solve(core.build(base_sc), pins=core.pins(strat["base"], Carry(StrategyForm.SCHEDULE)))
    plans = {"optimized": opt.plan, "base": base_solved.plan}
    H = core.horizon()
    rates = market.paths(scen, market.bank_for(BANKS[BANK], H), H)
    n = len(rates)
    zeta = core.build(scen).zeta_in[0].copy() if SCEN == "social_security_cut" else None
    R = {}
    for w in PLANS:
        Rw = rules.rule_params(plans[w], T, xmax(core))
        if zeta is not None:
            Rw = dataclasses.replace(Rw, P=dataclasses.replace(Rw.P, zeta=zeta[: Rw.P.N]))
        R[w] = Rw
    t["A_optimum_base_params_s"] = time.perf_counter() - t0
    # ---------------------------------------------------------------- B: first answer
    tb = time.perf_counter()
    fig, pp = {}, {}
    for w in PLANS:
        fig[w], pp[w] = rules.figures(R[w], rates, "R7", per_path=True)
    t["B_rule_figures_s"] = time.perf_counter() - tb
    t["first_answer_s"] = time.perf_counter() - t0
    # ---------------------------------------------------------------- C: Owl check
    tc = time.perf_counter()
    tpl, hc_tpl = {}, {}
    k, subset, early, infl = rules.stress_sets(rates)
    stressed = dict(scen.assumptions)
    stressed["medical_inflation_excess"] = stressed["medical_inflation_excess"] + rules.HEALTHCARE_SHOCK
    for w in PLANS:
        pin = core.pins(strat[w], OWL_SIMULATOR_CARRY)
        tpl[w] = core.build(scen)
        pin(tpl[w])
        hc_tpl[w] = core.case.build(stressed)
        pin(hc_tpl[w])
    t["C0_templates_s"] = time.perf_counter() - tc
    tsel = time.perf_counter()
    so = {w: {} for w in PLANS}  # Owl maxSpending answers by path index
    ho = {w: {} for w in PLANS}  # Owl maxBequest answers by path index
    sso = {w: {} for w in PLANS}  # Owl shocked-stress answers: (stress, index) -> value
    jobs, keys = [], []
    band = {}
    for w in PLANS:
        ok, g = pp[w]["success"], pp[w]["spending"]
        band[w] = np.flatnonzero(~ok & (g >= 0.98 * T))
        for i in band[w]:
            jobs.append((tpl[w], rates[i], "maxSpending", core._spending_options()))
            keys.append(("s", w, int(i)))
        for kind, RR, rr, tp in (("healthcare", rules.with_medical_shock(R[w], rules.HEALTHCARE_SHOCK), subset, hc_tpl[w]),
                                 ("early", R[w], early, tpl[w]), ("inflation", R[w], infl, tpl[w])):
            okr = pp[w][f"stress_{kind}"]
            fail = np.flatnonzero(~okr)
            # band membership needs one replay: the rule funds the path at 0.98 x need
            near = rules.replay(RR, rr[fail], "R7", need_real=0.98 * T)["success"] if len(fail) else np.array([], bool)
            for i in fail[near]:
                jobs.append((tp, rr[i], "maxSpending", core._spending_options()))
                keys.append(("x", w, (kind, int(i))))
    t["C0_stress_band_select_s"] = time.perf_counter() - tsel
    t1 = time.perf_counter()
    vals = solve_jobs(core, jobs)
    t["C1_owl_s"] = time.perf_counter() - t1
    n_c1 = len(jobs)
    for (kind, w, i), v in zip(keys, vals):
        (so if kind == "s" else sso)[w][i] = v or 0.0
    funded = lambda w, i: so[w][i] >= T * (1 - 1e-6)  # noqa: E731
    # band substitution, then windows (p10, shortfall) from the substituted figures
    gb, okb = {}, {}
    jobs, keys = [], []
    for w in PLANS:
        ok, g = pp[w]["success"].copy(), pp[w]["spending"].copy()
        for i in band[w]:
            g[i] = so[w][i]
            ok[i] = funded(w, i)
        gb[w], okb[w] = g, ok
        for i in band[w]:
            if funded(w, i):
                jobs.append((tpl[w], rates[i], "maxBequest", core._bequest_options()))
                keys.append(("h", w, int(i)))
        order = np.argsort(g, kind="stable")
        win = set(map(int, window(order, 0.1 * (n - 1), 3)))
        fidx = np.flatnonzero(~ok)
        if len(fidx):
            forder = fidx[np.argsort(g[fidx], kind="stable")]
            win |= set(map(int, window(forder, (len(fidx) - 1) / 2, 3)))
        for i in sorted(win - set(so[w])):
            jobs.append((tpl[w], rates[i], "maxSpending", core._spending_options()))
            keys.append(("s", w, i))
    t1 = time.perf_counter()
    vals = solve_jobs(core, jobs)
    t["C2_owl_s"] = time.perf_counter() - t1
    n_c2 = len(jobs)
    for (kind, w, i), v in zip(keys, vals):
        (ho if kind == "h" else so)[w][i] = v or 0.0
    # heirs window from the substituted heirs
    hb = {}
    jobs, keys = [], []
    for w in PLANS:
        h = pp[w]["heirs"].copy()
        for i in band[w]:
            h[i] = ho[w].get(i, 0.0)
        hb[w] = h
        order = np.argsort(h, kind="stable")
        for i in map(int, window(order, (n - 1) / 2, 5)):
            okw = okb[w][i] if i not in so[w] else funded(w, i)
            if okw and i not in ho[w]:
                jobs.append((tpl[w], rates[i], "maxBequest", core._bequest_options()))
                keys.append(("h", w, i))
    t1 = time.perf_counter()
    vals = solve_jobs(core, jobs)
    t["C3_owl_s"] = time.perf_counter() - t1
    n_c3 = len(jobs)
    for (kind, w, i), v in zip(keys, vals):
        ho[w][i] = v or 0.0
    checked = {}
    for w in PLANS:
        g, ok, h = pp[w]["spending"].copy(), pp[w]["success"].copy(), hb[w].copy()
        for i, v in so[w].items():
            g[i] = v
            ok[i] = v >= T * (1 - 1e-6)
            if not ok[i]:
                h[i] = 0.0
        for i, v in ho[w].items():
            h[i] = v
        short = np.where(ok, 0.0, np.clip((T - g) / T, 0, 1))
        base_rate = float(ok[:k].mean())
        risks = {}
        for kind in ("healthcare", "early", "inflation"):
            okr = pp[w][f"stress_{kind}"].copy()
            for (kd, i), v in sso[w].items():
                if kd == kind:
                    okr[i] = v >= T * (1 - 1e-6)
            risks[kind] = base_rate - float(okr.mean())
        checked[w] = {"probability_of_success": float(ok.mean()),
                      "shortfall_severity": float(np.median(short[~ok])) if (~ok).any() else 0.0,
                      "sustainable_spending": float(np.quantile(g, 0.10)),
                      "median_net_to_heirs": float(np.median(h)),
                      "healthcare_risk": risks["healthcare"], "early_retirement_risk": risks["early"],
                      "inflation_risk": risks["inflation"]}
    t["C_check_s"] = time.perf_counter() - tc
    t["checked_answer_s"] = time.perf_counter() - t0
    # ---------------------------------------------------------------- D: tail check (top and bottom 10%)
    td = time.perf_counter()
    kt = max(1, int(round(0.1 * n)))
    tails, s_r_top = {}, {}
    for w in PLANS:
        bot = np.argsort(pp[w]["spending"], kind="stable")[:kt]
        top = np.argsort(pp[w]["heirs"], kind="stable")[-kt:]
        tails[w] = (np.sort(bot), np.sort(top))
        s_r_top[w] = bisect(R[w], rates[np.sort(top)], T, 4 * T)
    t["D0_rank_s"] = time.perf_counter() - td
    jobs, keys = [], []
    for w in PLANS:
        for i in map(int, np.union1d(*tails[w])):
            if i not in so[w]:
                jobs.append((tpl[w], rates[i], "maxSpending", core._spending_options()))
                keys.append(("s", w, i))
    t1 = time.perf_counter()
    vals = solve_jobs(core, jobs)
    t["D1_owl_s"] = time.perf_counter() - t1
    n_d1 = len(jobs)
    for (kind, w, i), v in zip(keys, vals):
        so[w][i] = v or 0.0
    jobs, keys = [], []
    for w in PLANS:
        for i in map(int, np.union1d(*tails[w])):
            if funded(w, i) and i not in ho[w]:
                jobs.append((tpl[w], rates[i], "maxBequest", core._bequest_options()))
                keys.append(("h", w, i))
    t1 = time.perf_counter()
    vals = solve_jobs(core, jobs)
    t["D2_owl_s"] = time.perf_counter() - t1
    n_d2 = len(jobs)
    for (kind, w, i), v in zip(keys, vals):
        ho[w][i] = v or 0.0
    meas = {}
    for w in PLANS:
        B, Tt = tails[w]
        sr_b = pp[w]["spending"][B]
        so_b = np.array([so[w][int(i)] for i in B])
        ok_r = pp[w]["success"]
        sr_t = s_r_top[w]
        so_t = np.array([so[w][int(i)] for i in Tt])
        hr_t = pp[w]["heirs"][Tt]
        ho_t = np.array([ho[w].get(int(i), 0.0) if so[w][int(i)] >= T * (1 - 1e-6) else 0.0 for i in Tt])
        m = {"ES_r_pct": 100 * sr_b.mean() / T, "ES_o_pct": 100 * so_b.mean() / T,
             "REC_B_pts": 100 * (so_b - sr_b).mean() / T,
             "SR_B": float(np.mean(~ok_r[B] & (so_b >= T * (1 - 1e-6)))),
             "SF_r_pts": 100 * float(np.mean(np.clip(1 - sr_b / T, 0, None))),
             "SF_o_pts": 100 * float(np.mean(np.clip(1 - so_b / T, 0, None))),
             "worst_s_r_pct": 100 * float(sr_b.min() / T), "worst_s_o_pct": 100 * float(so_b.min() / T),
             "HEAD_T_pct": 100 * (sr_t.mean() / T - 1), "LS_T_pts": 100 * float(((so_t - sr_t) / T).mean()),
             "LB_T_dollars": float((ho_t - hr_t).mean()),
             "LB_T_share": float((ho_t - hr_t).sum() / ho_t.sum()) if ho_t.sum() > 0 else None}
        m["AVOID_B"] = 1 - m["SF_o_pts"] / m["SF_r_pts"] if m["SF_r_pts"] > 0 else None
        meas[w] = {a: (round(b, 4) if isinstance(b, float) else b) for a, b in m.items()}
    t["D_tail_check_s"] = time.perf_counter() - td
    t["total_s"] = time.perf_counter() - t0
    counts = {"n_paths": n, "C1_jobs": n_c1, "C2_jobs": n_c2, "C3_jobs": n_c3, "D1_jobs": n_d1, "D2_jobs": n_d2,
              "band": {w: int(len(band[w])) for w in PLANS}}
    state = dict(core=core, strat=strat, scen=scen, rates=rates, T=T, so=so, band=band, pp=pp, tails=tails)
    return {a: round(b, 3) for a, b in t.items()}, fig, checked, meas, counts, state


runs = [one_run() for _ in range(REPS)]
timings = [r[0] for r in runs]
med = {a: round(float(np.median([x[a] for x in timings])), 3) for a in timings[0]}
_, fig, checked, meas, counts, st = runs[0]
out = {"cfg": vpatch.describe(), "case": CASE, "bank": BANK, "scenario": SCEN, "reps": REPS, "median": med,
       "runs": timings, "counts": counts, "rule_figures": fig, "checked_figures": checked, "tail_measures": meas}
if TRUTH:
    core, T = st["core"], st["T"]
    bank = market.bank_for(BANKS[BANK], core.horizon())
    tr = {}
    for w in PLANS:
        t1 = time.perf_counter()
        res = core.simulate(st["strat"][w], st["scen"], bank, OWL_SIMULATOR_CARRY)
        s_true = res.per_path["spending"]
        B, Tt = st["tails"][w]
        tr[w] = {"owl_s": round(time.perf_counter() - t1, 2), "figures": res.figures,
                 "owl_only": int(np.sum(res.per_path["success"] & ~st["pp"][w]["success"])),
                 "rule_only": int(np.sum(~res.per_path["success"] & st["pp"][w]["success"])),
                 "max_abs_pipeline_vs_truth_spend": float(max([abs(v - s_true[i]) for i, v in st["so"][w].items()] or [0.0])),
                 "bottom_recall": len(set(map(int, B)) & set(map(int, np.argsort(s_true, kind="stable")[:len(B)]))) / len(B),
                 "top_recall_heirs": len(set(map(int, Tt)) & set(map(int, np.argsort(res.per_path["net_to_heirs"], kind="stable")[-len(Tt):]))) / len(Tt)}
    out["truth"] = tr
os.makedirs(OUT, exist_ok=True)
name = f"{OUT}/e2e_{vpatch.CFG}_{BANK}_{CASE}_{SCEN}.json"
with open(name, "w") as f:
    json.dump(out, f, indent=1, default=float)
print(json.dumps({"cfg": vpatch.CFG, "case": CASE, "bank": BANK, "scen": SCEN, "median": med, "counts": counts}), flush=True)
for w in PLANS:
    print(" ", w, "rule", {a: round(b, 4) for a, b in fig[w].items()})
    print(" ", w, "checked", {a: round(b, 4) for a, b in checked[w].items()})
    print(" ", w, "tails", meas[w])
    if TRUTH:
        print(" ", w, "truth", {a: (round(b, 4) if isinstance(b, float) else b) for a, b in out["truth"][w]["figures"].items()},
              {a: b for a, b in out["truth"][w].items() if a != "figures"})
