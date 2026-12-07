"""Shared setup for the tail study (replay on every path, Owl re-solve on the tails).

Import vpatch FIRST in any script that solves (it installs CFG=today|F03 on Owl and the
adapter). This module only reads the repository; nothing there is modified.

- Setup(case): the OwlCore, the base-scenario target, the settled optimum (OwlCore.settle, as
  the single run does), the base plan (zero conversions pinned in every year), and replay
  parameters for both plans from perf/replay/replay.py (params_from_plan).
- rates(bank): market paths, banks mc100 (owl-mc-v0, 100 paths, seed 1001), s2002x200
  (200 paths, seed 2002, out of sample), s1001x1000 (1,000 paths, seed 1001).
- ranking statistics (see stats()).
"""

import os
import sys

os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(SCRATCH, "perf", "replay"))
sys.path.insert(2, os.path.join(SCRATCH, "perf", "damping", "verify"))

import vpatch  # noqa: E402,F401  first: installs CFG (today | F03) on Owl and the adapter

import numpy as np  # noqa: E402

import replay as rp  # noqa: E402  perf/replay/replay.py, unmodified
import vcases  # noqa: E402
from analyst_agent.counterfactual import BASE, Carry, StrategyForm  # noqa: E402
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402
from analyst_agent.placeholders import MARKET_SETS, MarketSet  # noqa: E402

OUT = os.path.join(HERE, "out")
TRUTH = os.path.join(SCRATCH, "replay_scope", "rules", "out")  # the rules agent's Owl truth (read only)
BANKS = {
    "mc100": MARKET_SETS["owl-mc-v0"],
    "s2002x200": MarketSet("owl-mc-chk", 200, 2002, "run"),
    "s1001x1000": MarketSet("owl-mc-1000", 1000, 1001, "run"),
}
PLANS = ("base", "optimized")


def market_set(bank):
    if bank in BANKS:
        return BANKS[bank]
    seed, n = bank[1:].split("x")
    return MarketSet(f"tails-{n}", int(n), int(seed), "run")


class Setup:
    def __init__(self, name, scenario_id=BASE):
        self.name = name
        self.core = OwlCore(OwlCase.from_document(vcases.CASES[name]()), "tails")
        core = self.core
        lib = market.owl_library()
        self.base_scenario = lib.resolve(BASE)
        self.scenario = lib.resolve(scenario_id)
        self.target = core.target()
        self.opt_solved = core.settle(lambda: core.build(self.base_scenario))
        self.opt_strategy = core.strategy(self.opt_solved, "Recommended", "recommended", BASE)
        self.base_strategy = core.as_it_stands()
        self.base_solved = core.solve(core.build(self.base_scenario),
                                      pins=core.pins(self.base_strategy, Carry(StrategyForm.SCHEDULE)))
        self.P = {"optimized": rp.params_from_plan(self.opt_solved.plan, self.target),
                  "base": rp.params_from_plan(self.base_solved.plan, self.target)}

    def strategy(self, which):
        return self.opt_strategy if which == "optimized" else self.base_strategy

    def rates(self, bank, scenario=None):
        b = market.bank_for(market_set(bank), self.core.horizon())
        return market.paths(scenario or self.scenario, b, self.core.horizon())

    def template(self, which, scenario=None):
        """The Owl plan a path solve copies, exactly as OwlCore.simulate builds it."""
        t = self.core.build(scenario or self.scenario)
        self.core.pins(self.strategy(which), OWL_SIMULATOR_CARRY)(t)
        return t


def load_truth(bank, case):
    path = os.path.join(TRUTH, f"truth_{bank}_{case}.npz")
    return dict(np.load(path)) if os.path.exists(path) else None


# ---------------------------------------------------------------- replay statistics

def sustainable(P, rates, hi_mult=4.0, iters=16, idx=None):
    """Replay sustainable spending: per path, the highest first-year real spending (with the
    plan's spending profile) the fixed schedule plus fallback rule funds in every year.
    Bisection on [0, hi_mult x need]; resolution need x hi_mult / 2^iters."""
    sub = rates if idx is None else rates[idx]
    lo = np.zeros(len(sub))
    hi = np.full(len(sub), hi_mult * P.need_real)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = rp.replay(P, sub, mode="fallback", need_real=mid)["success"]
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    return lo


def portfolio_real_returns(P, rates):
    """Per path and year, the real return of the plan's starting portfolio (balance-weighted
    account allocations, Owl's alpha), shape (paths, N). Market data plus the case's
    allocation only: identical for the base and optimized plans."""
    N = P.N
    tau = rates[:, :N, :]
    w = P.b0 / P.b0.sum()
    mix = np.einsum("j,jkn->kn", w, P.alpha)  # (4 classes, N)
    nominal = np.einsum("kn,pnk->pn", mix, tau)
    return (1.0 + nominal) / (1.0 + tau[:, :, 3]) - 1.0


def stats(P, rates, need=None):
    """Every candidate ranking statistic, per path. Higher = better outcome for all of them."""
    r = rp.replay(P, rates, mode="fallback", detail=False)
    need_real = P.need_real
    profile = P.xi / P.xi[0]
    ratio = r["spend_real"] / (need_real * profile[None, :])  # funded ratio per year
    worst = ratio.min(axis=1)
    short = np.clip(1.0 - ratio, 0.0, None).sum(axis=1)  # need-years unfunded
    wealth = r["bequest_real"]
    rr = portfolio_real_returns(P, rates)
    first10 = np.prod(1.0 + rr[:, :10], axis=1) ** (1 / 10) - 1.0
    horizon = np.prod(1.0 + rr, axis=1) ** (1 / P.N) - 1.0
    # sequence-weighted: present value, at the path's own real portfolio returns, of the
    # spending need net of Social Security (profile shaped), over starting wealth
    disc = np.concatenate([np.ones((len(rates), 1)), np.cumprod(1.0 / (1.0 + rr[:, :-1]), axis=1)], axis=1)
    net_need = np.clip(need_real * profile - P.zeta, 0.0, None)
    pv = disc @ net_need
    w0 = P.b0[0] + P.b0[1] * 0.8 + P.b0[2] + P.b0[3]  # after a flat 20% on tax-deferred
    out = {
        "success": r["success"],
        "first_fail": r["first_fail"],
        # S1: terminal real wealth; failing paths (wealth 0) ordered by unfunded need-years
        "S1_wealth": np.where(r["success"], wealth, -short),
        # S2: worst-year funded ratio; funded paths (ratio 1) ordered by terminal wealth
        "S2_worst_ratio": np.where(r["success"], 1.0 + wealth / (1e3 * need_real), worst),
        "S2b_short": -short,
        # S4: annualised real return of the starting portfolio, first 10 years
        "S4_ret10": first10,
        # S5: whole-horizon annualised real return (pure market)
        "S5_ret_all": horizon,
        # S6: path funded ratio, market only (no replay, no taxes)
        "S6_pv_ratio": w0 / pv,
        "wealth_real": wealth,
        "short_years": short,
        "worst_ratio": worst,
    }
    return out


def tails(score, frac=0.10):
    """(bottom, top) index arrays: the frac lowest and highest scores (stable tie order)."""
    n = len(score)
    k = max(1, int(round(frac * n)))
    order = np.argsort(score, kind="stable")
    return np.sort(order[:k]), np.sort(order[-k:])


def jaccard(a, b):
    a, b = set(map(int, a)), set(map(int, b))
    return len(a & b) / max(1, len(a | b))


def spearman(x, y):
    from scipy.stats import spearmanr

    return float(spearmanr(x, y).statistic)
