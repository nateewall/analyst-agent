"""Wall time: (a) rules R0/R1/R7 alone, all seven figures (median of 3), and (b) an end-to-end
R7 + 2% band hybrid: the rule's figures, then Owl maxSpending on the band paths, maxBequest on the
band paths Owl funds, and for each stress the shocked band (10-step bisection of shocked failures,
then Owl maxSpending on them; the healthcare template is built as core._stress does).
Owl's thread pool as committed (core._many). Paths prebuilt; imports and plan settle not timed.
usage: vtime.py <case> [reps]"""
import json, statistics, sys, time
from vsetup import OUT, OWL_SIMULATOR_CARRY, VSetup, np, rparams, market
from analyst_agent.placeholders import MARKET_SETS, MarketSet
import rules

case = sys.argv[1]; reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
s = VSetup(case); core = s.core; T = s.target; H = core.horizon()
banks = {100: market.paths(s.scenario, market.bank_for(MARKET_SETS["owl-mc-v0"], H), H),
         1000: market.paths(s.scenario, market.bank_for(MarketSet("owl-mc-1000", 1000, 1001, "run"), H), H)}
out = {"case": case}
Rs = {w: rparams(s, w) for w in ("optimized", "base")}
for rule in ("R0", "R1", "R7"):
    for w in ("optimized", "base"):
        for n, rates in banks.items():
            ts = []
            for _ in range(reps):
                t = time.perf_counter(); rules.figures(Rs[w], rates, rule); ts.append(time.perf_counter() - t)
            out[f"{rule}_{w}_{n}"] = round(statistics.median(ts), 3)
            print(rule, w, n, out[f"{rule}_{w}_{n}"], flush=True)

def bis_fail(R, rr, ok, iters=10):
    sp = np.full(len(rr), T); idx = np.flatnonzero(~ok)
    if len(idx):
        lo, hi = np.zeros(len(idx)), np.full(len(idx), T)
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            r = rules.replay(R, rr[idx], "R7", need_real=mid)["success"]
            lo, hi = np.where(r, mid, lo), np.where(r, hi, mid)
        sp[idx] = lo
    return sp

for w in ("optimized", "base"):
    strategy, _ = s.plan(w)
    for n, rates in banks.items():
        t0 = time.perf_counter()
        pin = core.pins(strategy, OWL_SIMULATOR_CARRY)
        template = core.build(s.scenario); pin(template)
        R = rparams(s, w)
        fig, pp = rules.figures(R, rates, "R7", per_path=True)
        t1 = time.perf_counter()
        ok, g = pp["success"], pp["spending"]
        band = np.flatnonzero(~ok & (g >= 0.98 * T))
        vals = core._many(template, [rates[i] for i in band], "maxSpending", core._spending_options())
        funded = [i for i, v in zip(band, vals) if (v or 0) >= T * (1 - 1e-6)]
        core._many(template, [rates[i] for i in funded], "maxBequest", core._bequest_options())
        t2 = time.perf_counter()
        k, subset, early, infl = rules.stress_sets(rates)
        stressed = dict(s.scenario.assumptions)
        stressed["medical_inflation_excess"] = stressed["medical_inflation_excess"] + 0.02
        hc = core.case.build(stressed); pin(hc)
        nst = 0
        for kind, RR, rr, tpl in (("healthcare", rules.with_medical_shock(R, 0.02), subset, hc), ("early", R, early, template), ("inflation", R, infl, template)):
            okr = pp[f"stress_{kind}"]
            sp = bis_fail(RR, rr, okr)
            sb = np.flatnonzero(~okr & (sp >= 0.98 * T))
            nst += len(sb)
            core._many(tpl, [rr[i] for i in sb], "maxSpending", core._spending_options())
        t3 = time.perf_counter()
        out[f"hybrid_{w}_{n}"] = {"total_s": round(t3 - t0, 2), "rule_s": round(t1 - t0, 2), "band_owl_s": round(t2 - t1, 2),
                                  "stress_band_s": round(t3 - t2, 2), "band": int(len(band)), "bequest": len(funded), "stress_band": nst}
        print("hybrid", w, n, out[f"hybrid_{w}_{n}"], flush=True)
# Owl single-path latency vs batch throughput
strategy, _ = s.plan("optimized")
template = core.build(s.scenario); core.pins(strategy, OWL_SIMULATOR_CARRY)(template)
for m in (1, 4, 12):
    t = time.perf_counter(); core._many(template, [banks[100][i] for i in range(m)], "maxSpending", core._spending_options())
    out[f"owl_batch_{m}_s"] = round(time.perf_counter() - t, 2); print("owl batch", m, out[f"owl_batch_{m}_s"], flush=True)
json.dump(out, open(f"{OUT}/vtime_{case}.json", "w"), indent=1)
