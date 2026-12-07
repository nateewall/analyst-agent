"""Rule-side bisection resolution in the scope's tail pipeline (e2e.py D0 and the cheap bisection):
top k by the rule's heirs, 10 steps on [T, 4T] (as e2e) vs 24 steps; bottom k by cheap 10-step vs 24 steps."""
import sys
SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
sys.path.insert(0, f"{SCR}/replay_scope/rules")
sys.path.insert(0, f"{SCR}/perf/damping/verify")
import numpy as np
import rules, vcases
from analyst_agent.counterfactual import BASE, Carry, StrategyForm
from analyst_agent.engines.owl import market
from analyst_agent.engines.owl.case import OwlCase
from analyst_agent.engines.owl.core import OwlCore
from analyst_agent.placeholders import MARKET_SETS

def xmax(core):
    from owlplanner import utils as u
    o = core._options()
    if "maxRothConversion" not in o: return float("inf")
    v = u.get_monetary_option(o, "maxRothConversion", -1)
    return float("inf") if v < 0 else float(v)

def bisect(R, rates, lo0, hi0, iters):
    lo, hi = np.full(len(rates), lo0, float), np.full(len(rates), hi0, float)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = rules.replay(R, rates, "R7", need_real=mid)["success"]
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    return lo

for case in sys.argv[1:]:
    core = OwlCore(OwlCase.from_document(vcases.CASES[case]()), "rv")
    lib = market.owl_library(); sc = lib.resolve(BASE); T = core.target()
    opt = core.settle(lambda: core.build(sc))
    base_solved = core.solve(core.build(sc), pins=core.pins(core.as_it_stands(), Carry(StrategyForm.SCHEDULE)))
    H = core.horizon(); rates = market.paths(sc, market.bank_for(MARKET_SETS["owl-mc-v0"], H), H)
    for w, plan in (("optimized", opt.plan), ("base", base_solved.plan)):
        R = rules.rule_params(plan, T, xmax(core))
        fig, pp = rules.figures(R, rates, "R7", per_path=True)
        k = 10
        top = np.sort(np.argsort(pp["heirs"], kind="stable")[-k:])
        bot = np.sort(np.argsort(pp["spending"], kind="stable")[:k])
        t10 = bisect(R, rates[top], T, 4 * T, 10); t24 = bisect(R, rates[top], T, 4 * T, 24)
        b24 = bisect(R, rates[bot], 0.0, T, 24); b10 = pp["spending"][bot]
        print(case, w, "top: mean(s24-s10)/T pts %.3f max %.3f" % (100*np.mean((t24-t10)/T), 100*np.max((t24-t10)/T)),
              "| bottom: mean(s24-s10)/T pts %.3f max %.3f" % (100*np.mean((b24-b10)/T), 100*np.max((b24-b10)/T)), flush=True)
