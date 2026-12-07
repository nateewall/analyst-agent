"""Verifier's own setup (independent of rules/cases.py, same product calls as engines/owl/__init__.py)."""
import os, sys
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
sys.path.insert(0, f"{SCR}/perf/damping/verify")
sys.path.insert(0, f"{SCR}/replay_scope/rules")  # rules.py / replay_base.py: the code under test
import numpy as np
import vcases
from analyst_agent.counterfactual import BASE, Carry, StrategyForm
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market
from analyst_agent.engines.owl.case import OwlCase
from analyst_agent.engines.owl.core import OwlCore
from analyst_agent.placeholders import MARKET_SETS, MarketSet

OUT = f"{SCR}/replay_scope/verify_rules/out"
RULES_OUT = f"{SCR}/replay_scope/rules/out"


def market_set(bank):
    if bank == "mc100":
        return MARKET_SETS["owl-mc-v0"]
    if bank == "s2002x200":
        return MarketSet("owl-mc-chk", 200, 2002, "run")
    seed, n = bank[1:].split("x")
    return MarketSet(f"verify-{seed}", int(n), int(seed), "run")


class VSetup:
    def __init__(self, name):
        self.core = core = OwlCore(OwlCase.from_document(vcases.CASES[name]()), "verify")
        self.scenario = market.owl_library().resolve(BASE)
        self.target = core.target()
        self.opt_solved = core.settle(lambda: core.build(self.scenario))
        self.opt_strategy = core.strategy(self.opt_solved, "Recommended", "recommended", BASE)
        self.base_strategy = core.as_it_stands()
        self.base_solved = core.solve(core.build(self.scenario),
                                      pins=core.pins(self.base_strategy, Carry(StrategyForm.SCHEDULE)))

    def plan(self, which):
        return (self.opt_strategy, self.opt_solved.plan) if which == "optimized" else (self.base_strategy, self.base_solved.plan)

    def bank(self, bank):
        return market.bank_for(market_set(bank), self.core.horizon())

    def rates(self, bank):
        return market.paths(self.scenario, self.bank(bank), self.core.horizon())


def xmax(core):
    from owlplanner import utils as u
    o = core._options()
    if "maxRothConversion" not in o:
        return float("inf")
    v = u.get_monetary_option(o, "maxRothConversion", -1)
    return float("inf") if v < 0 else float(v)


def rparams(s, which):
    import rules
    return rules.rule_params(s.plan(which)[1], s.target, xmax(s.core))
