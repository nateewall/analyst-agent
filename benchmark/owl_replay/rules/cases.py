"""Case setup shared by the ground truth and the rule replays.

For one case (a name from perf/damping/verify/vcases.CASES), builds the OwlCore, settles the
optimized plan exactly as the single run does (OwlCore.settle on the base scenario), solves the
base plan (zero conversions pinned in every year; perf/replay/common.base_params) and exposes
both plans' strategies and solved Owl plans. Nothing in the repository is modified.
"""

import os
import sys

os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(SCRATCH, "perf", "damping", "verify"))

import numpy as np  # noqa: E402

import vcases  # noqa: E402
from analyst_agent.counterfactual import BASE, Carry, StrategyForm  # noqa: E402
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402
from analyst_agent.placeholders import MARKET_SETS, MarketSet  # noqa: E402

BANKS = {
    "mc100": MARKET_SETS["owl-mc-v0"],  # 100 paths, seed 1001
    "s2002x200": MarketSet("owl-mc-chk", 200, 2002, "run"),  # out of sample (perf/verify_replay)
}
CASES = ["demo", "widow72_FL", "modest_single", "torpedo_single", "late_claim_62_70",
         "other_inc_single", "demo_ns58"]
OUT = os.path.join(HERE, "out")


def market_set(bank: str):
    if bank in BANKS:
        return BANKS[bank]
    seed, n = bank[1:].split("x")  # s<SEED>x<N>
    return MarketSet(f"rules-{n}", int(n), int(seed), "run")


class Setup:
    def __init__(self, name: str):
        self.name = name
        self.core = OwlCore(OwlCase.from_document(vcases.CASES[name]()), "rules")
        self.scenario = market.owl_library().resolve(BASE)
        core = self.core
        self.target = core.target()
        self.opt_solved = core.settle(lambda: core.build(self.scenario))
        self.opt_strategy = core.strategy(self.opt_solved, "Recommended", "recommended", BASE)
        self.base_strategy = core.as_it_stands()
        self.base_solved = core.solve(core.build(self.scenario),
                                      pins=core.pins(self.base_strategy, Carry(StrategyForm.SCHEDULE)))

    def plan(self, which: str):
        """(strategy, solved Owl plan) for 'optimized' or 'base'."""
        if which == "optimized":
            return self.opt_strategy, self.opt_solved.plan
        return self.base_strategy, self.base_solved.plan

    def rates(self, bank: str, n_years: int | None = None) -> np.ndarray:
        years = n_years or self.core.horizon()
        b = market.bank_for(market_set(bank), self.core.horizon())
        return market.paths(self.scenario, b, years)

    def mean_rates(self) -> np.ndarray:
        """Owl's own deterministic path: the plan's rates (the scenario means), (1, N, 4)."""
        p = self.opt_solved.plan
        return p.tau_kn[:, : int(p.N_n)].T[None, :, :].copy()


__all__ = ["BASE", "Carry", "StrategyForm", "OWL_SIMULATOR_CARRY", "np", "Setup", "BANKS", "CASES",
           "OUT", "market_set"]


def xmax_option(core) -> float:
    """The case's maxRothConversion in dollars (Owl's own reading of the option); inf if unset."""
    from owlplanner import utils as u

    options = core._options()
    if "maxRothConversion" not in options:
        return float("inf")
    v = u.get_monetary_option(options, "maxRothConversion", -1)
    return float("inf") if v < 0 else float(v)


def rule_params_for(s: "Setup", which: str):
    import rules

    _, plan = s.plan(which)
    return rules.rule_params(plan, s.target, xmax_option(s.core))
