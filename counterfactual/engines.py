"""The seam between the counterfactual tools and the two engines.

The tools in this package never touch a model or a simulation directly. They call
these two interfaces, so the same card and matrix code runs over the toy engines in
`toy.py`, over a Gurobi model through `gurobi_engine.py`, and over the product
simulator once it implements `SimulatorEngine`.

What every implementation must do:

1. Be deterministic: the same scenario, strategy and shock bank give the same figures.
2. Never choose its own market draws. The simulator reads them from the `ShockBank`
   it is handed, in the draw mode the scenario names.
3. Report the solver gap it achieved. Regret is the difference of two optimal
   values, so the gap is part of every regret figure.
4. Report a strategy that cannot be funded as a measured unfunded amount, not as a
   failure.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np

from .scenarios import ResolvedScenario
from .shocks import ShockBank
from .strategies import Carry, Strategy

Sense = Literal["max", "min"]

# The seven evaluation dimensions and which direction is better (docs/agent-spec).
DIMENSION_BETTER: dict[str, Literal["higher", "lower"]] = {
    "probability_of_success": "higher",
    "shortfall_severity": "lower",
    "sustainable_spending": "higher",
    "median_net_to_heirs": "higher",
    "healthcare_risk": "lower",
    "early_retirement_risk": "lower",
    "inflation_risk": "lower",
}


class SolveFailed(Exception):
    """The optimizer did not reach an optimal solution."""


@dataclass(frozen=True)
class SolveResult:
    """G1: the best strategy under one scenario."""

    scenario_id: str
    strategy: Strategy
    objective_value: float
    status: str
    # Relative gap achieved. Zero for a linear program or a solve taken to optimality.
    gap: float


@dataclass(frozen=True)
class FixedEvaluation:
    """G2: what a given strategy is worth under a scenario."""

    scenario_id: str
    objective_value: float
    # Dollars the strategy called for that could not be funded. Zero when it all fits.
    unfunded: float
    feasible: bool
    gap: float


@dataclass(frozen=True)
class Sensitivity:
    """G3: the change in the optimal value for one more unit of an assumption.

    With SOS constraints in the model these are read from Gurobi's fixed model, so
    each one holds only on the current segment. ``valid_low`` and ``valid_high`` are
    an outer limit, not a guarantee: the best discrete choice can switch inside them.
    """

    assumption: str
    marginal_value: float
    valid_low: float | None
    valid_high: float | None
    # False when the duals are not unique. None when the engine has not checked.
    unique: bool | None


class OptimizerEngine(Protocol):
    version: str
    sense: Sense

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
    # Summary figures by dimension name.
    figures: Mapping[str, float]
    # Share of paths on which the schedule could not be funded as planned.
    unfunded_rate: float


class SimulatorEngine(Protocol):
    version: str

    def simulate_under(
        self, strategy: Strategy, scenario: ResolvedScenario, bank: ShockBank
    ) -> PathOutcomes: ...
