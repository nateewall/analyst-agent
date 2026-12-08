"""The seam between the counterfactual tools and the two engines.

The tools in this package never touch a model or a simulation directly. They call
these interfaces, so the same card and matrix code runs over the toy engines in
`toy.py`, over a Gurobi model through `gurobi_engine.py`, and over Owl through
`analyst_agent.engines.owl`.

The single run and the counterfactual tools use the same supplied engine package.
`analyst_agent.engines.Engines` carries the single run's `Optimizer` and `Simulator`,
and, when the package supports scenarios, a `CounterfactualEngines` that builds the
two scenario-aware engines below for one plan.

What every implementation must do:

1. Be deterministic: the same plan, scenario, strategy and shock bank give the same
   figures.
2. Never choose its own market draws. The simulator reads them from the `ShockBank`
   it is handed, in the draw mode the scenario names.
3. Report the solver gap it achieved. Regret is the difference of two optimal
   values, so the gap is part of every regret figure.
   An optimizer whose optimum is only the best a heuristic found, not a proven one,
   says so with ``exact = False`` (Owl's self-consistent loop is one). A strategy that
   beats such an optimum then gets zero regret and a flag, instead of stopping the
   tool. Without the attribute, an optimizer is taken to be exact.
4. Put the resolve and the fixed evaluation on the same objective basis, so a
   scenario's own optimum evaluated in that scenario gives the optimum back.
5. Return every metric in `placeholders.METRICS` from a simulation.
6. Say which strategy form its simulation uses (`SimulatorEngine.carry`), so every
   simulated figure is labelled with the form it was computed under.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal, Protocol

import numpy as np

from ..placeholders import METRICS, MarketSet
from .scenarios import ResolvedScenario, ScenarioLibrary
from .shocks import ShockBank
from .strategies import Carry, Strategy

if TYPE_CHECKING:
    from ..contracts import PlanDocument

Sense = Literal["max", "min"]


def better(metric: str) -> Literal["higher", "lower"]:
    """Which direction is better for a metric, from the one registry the run uses."""
    try:
        return METRICS[metric].better
    except KeyError:
        raise KeyError(
            f"{metric!r} is not in placeholders.METRICS, so it has no direction"
        ) from None


class SolveFailed(Exception):
    """The optimizer did not reach an optimal solution, or could not apply a strategy."""


@dataclass(frozen=True)
class SolveResult:
    """G1: the best strategy under one scenario."""

    scenario_id: str
    strategy: Strategy
    # On the same basis as FixedEvaluation.objective_value (penalties included).
    objective_value: float
    status: str
    # Relative gap achieved, relative to this result's own objective_value. Zero for a
    # linear program or a solve taken to optimality.
    gap: float
    # Dollars the optimum could not fund. Zero unless no strategy can fund the scenario.
    unfunded: float = 0.0


@dataclass(frozen=True)
class FixedEvaluation:
    """G2: what a given strategy is worth under a scenario."""

    scenario_id: str
    objective_value: float
    # Dollars the strategy called for that could not be funded. Zero when it all fits.
    unfunded: float
    feasible: bool
    # Relative to this evaluation's own objective_value, like SolveResult.gap.
    gap: float


@dataclass(frozen=True)
class Sensitivity:
    """G3: the change in the optimal value for one more unit of an assumption.

    With SOS constraints in the model these are read from the fixed model, so each
    one holds only on the current segment. ``valid_low`` and ``valid_high`` are an
    outer limit, not a guarantee. An engine that measures sensitivities by re-solving
    (``method="finite_difference"``) gives no range.
    """

    assumption: str
    marginal_value: float
    valid_low: float | None
    valid_high: float | None
    # False when the duals are not unique. None when the engine has not checked.
    unique: bool | None
    method: Literal["dual", "finite_difference", "closed_form"] = "dual"


class OptimizerEngine(Protocol):
    version: str
    sense: Sense
    # Optional: False when resolve_under returns the best a heuristic found rather than
    # a proven optimum (see `regret.is_exact`). Taken to be True when absent.
    # exact: bool

    def resolve_under(self, scenario: ResolvedScenario) -> SolveResult: ...

    def evaluate_fixed(
        self, strategy: Strategy, scenario: ResolvedScenario, carry: Carry
    ) -> FixedEvaluation: ...

    def sensitivities(self, scenario: ResolvedScenario) -> tuple[Sensitivity, ...]: ...


@dataclass(frozen=True)
class PathOutcomes:
    """M1: one strategy under one scenario, kept path by path.

    The per-path arrays are what make paired comparison and flip attribution
    possible, so they are kept, not only the summary figures.
    """

    scenario_id: str
    strategy_fingerprint: str
    # Identifies the stored draws. Two results are paired only if these match.
    bank: str
    draw_mode: str
    # Measure name to one value per path. "success" is boolean.
    per_path: Mapping[str, np.ndarray]
    # Summary figures by metric name: every metric in placeholders.METRICS.
    figures: Mapping[str, float]
    # Share of paths on which the strategy could not be funded as planned.
    unfunded_rate: float
    # Which direction is better for each per-path measure that is not boolean.
    per_path_better: Mapping[str, Literal["higher", "lower"]] = field(default_factory=dict)
    # Share of paths on which a planned draw met an empty account, by kind of draw and
    # "any", for a simulator that plans draws and tracks this. Empty otherwise.
    empty_account_draws: Mapping[str, float] = field(default_factory=dict)


class SimulatorEngine(Protocol):
    version: str
    # The strategy form this simulator applies to a strategy on every path.
    carry: Carry

    def simulate_under(
        self, strategy: Strategy, scenario: ResolvedScenario, bank: ShockBank
    ) -> PathOutcomes: ...


class CounterfactualEngines(Protocol):
    """What a supplied engine package adds when it supports scenarios.

    `analyst_agent.engines.Engines.counterfactual` holds one, so a single plug-in
    (``ANALYST_AGENT_ENGINES``) serves the single run and the counterfactual tools.
    """

    version: str

    def library(self) -> ScenarioLibrary:
        """The scenario library whose assumption names this engine knows how to apply."""
        ...

    def for_plan(self, plan: "PlanDocument") -> tuple[OptimizerEngine, SimulatorEngine]:
        """The two scenario-aware engines, bound to one plan."""
        ...

    def bank(self, plan: "PlanDocument", market_set: MarketSet) -> ShockBank:
        """The stored draws for this plan's horizon on a market set."""
        ...
