"""Verifier's own setup (independent of tails/tcommon.py). Owl as committed: no vpatch is imported.

Uses only the repository's OwlCore, perf/replay/replay.py (the replay under test) and vcases.
"""

import os
import sys

os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
sys.path.insert(0, os.path.join(SCR, "perf", "replay"))
sys.path.insert(1, os.path.join(SCR, "perf", "damping", "verify"))

import numpy as np  # noqa: E402

import replay as rp  # noqa: E402
import vcases  # noqa: E402
from analyst_agent.counterfactual import BASE, Carry, StrategyForm  # noqa: E402
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402
from analyst_agent.placeholders import MARKET_SETS, MarketSet  # noqa: E402

OUT = os.path.join(SCR, "replay_scope", "verify_tails", "out")
TAILS_OUT = os.path.join(SCR, "replay_scope", "tails", "out")
TRUTH = os.path.join(SCR, "replay_scope", "rules", "out")


def market_set(bank):
    if bank == "mc100":
        return MARKET_SETS["owl-mc-v0"]
    if bank == "s2002x200":
        return MarketSet("owl-mc-chk", 200, 2002, "run")
    seed, n = bank[1:].split("x")
    return MarketSet(f"vt-{n}", int(n), int(seed), "run")


class Case:
    def __init__(self, name):
        self.name = name
        self.core = core = OwlCore(OwlCase.from_document(vcases.CASES[name]()), "verify-tails")
        self.scenario = market.owl_library().resolve(BASE)
        self.need = core.target()
        self.opt = core.settle(lambda: core.build(self.scenario))
        self.strat = {"optimized": core.strategy(self.opt, "Recommended", "recommended", BASE),
                      "base": core.as_it_stands()}
        self.base = core.solve(core.build(self.scenario),
                               pins=core.pins(self.strat["base"], Carry(StrategyForm.SCHEDULE)))
        self.plan = {"optimized": self.opt.plan, "base": self.base.plan}
        self.P = {w: rp.params_from_plan(self.plan[w], self.need) for w in self.plan}

    def bank(self, bank):
        return market.bank_for(market_set(bank), self.core.horizon())

    def rates(self, bank):
        return market.paths(self.scenario, self.bank(bank), self.core.horizon())


def my_sustainable(P, rates, lo_mult=0.0, hi_mult=3.0, iters=20):
    """Own bisection (different bracket and step count from the tails agent's)."""
    lo = np.full(len(rates), lo_mult * P.need_real)
    hi = np.full(len(rates), hi_mult * P.need_real)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = rp.replay(P, rates, mode="fallback", need_real=mid)["success"]
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    return lo


def k_tails(score, frac=0.10):
    k = max(1, int(round(frac * len(score))))
    o = np.argsort(score, kind="stable")
    return np.sort(o[:k]), np.sort(o[-k:])
