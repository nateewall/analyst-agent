"""A closed-form stand-in for both engines, so the loop runs without the real ones.

It is a toy: every figure comes from a few linear effects around a calibrated
baseline. It is deterministic, so a logged request re-runs to the same figures. Swap
it for the real optimizer and simulator behind the same interfaces.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..contracts import (
    CheapDecision,
    Figures,
    LeverBound,
    OptimizeResult,
    PlanModel,
    PlanVersion,
    Sensitivity,
    SimulateResult,
    Strategy,
    YearCashflow,
)
from ..placeholders import MarketSet
from .base import CannotRepresent


@dataclass(frozen=True)
class StubCalibration:
    """The numbers the toy engine is built around, for one household."""

    base: PlanModel
    levers: tuple[LeverBound, ...]
    as_is_success: float = 0.61
    optimized_success: float = 0.74
    # Gain in probability of success for one step of a lever in its helpful direction.
    gain_per_step: Mapping[str, float] = field(default_factory=dict)
    # Cost of each preset constraint, in basis points of probability of success.
    constraint_cost_bp: Mapping[str, float] = field(default_factory=dict)
    constraint_labels: Mapping[str, str] = field(default_factory=dict)
    # Probability of success when a rule of thumb replaces the optimizer's choices.
    rule_success: Mapping[str, float] = field(default_factory=dict)
    scenario_shift: Mapping[str, float] = field(default_factory=dict)
    objective_shift: Mapping[str, float] = field(default_factory=dict)


class StubEngine:
    """Implements both the Optimizer and the Simulator interfaces."""

    version = "stub-0.1"

    def __init__(self, calibration: StubCalibration) -> None:
        self.cal = calibration

    # shared ---------------------------------------------------------------

    def _steps(self, model: PlanModel, lever: str) -> float:
        bound = next((b for b in self.cal.levers if b.lever == lever), None)
        if bound is None:  # not an allowed lever, so it cannot have moved
            return 0.0
        moved = (getattr(model, lever) - getattr(self.cal.base, lever)) / bound.step
        return moved if bound.helpful_direction == "up" else -moved

    def _check(self, model: PlanModel) -> None:
        for constraint in model.constraints:
            if constraint not in self.cal.constraint_cost_bp:
                raise CannotRepresent(f"constraint {constraint!r} is not modeled")
        if model.rule_id and model.rule_id not in self.cal.rule_success:
            raise CannotRepresent(f"rule {model.rule_id!r} is not modeled")
        if model.scenario_id and model.scenario_id not in self.cal.scenario_shift:
            raise CannotRepresent(f"scenario {model.scenario_id!r} is not modeled")

    def _success(self, model: PlanModel, *, optimized: bool) -> float:
        cal = self.cal
        if not optimized:
            value = cal.as_is_success
        elif model.rule_id:
            value = cal.rule_success[model.rule_id]
        else:
            value = cal.optimized_success
        value += sum(self._steps(model, lever) * gain for lever, gain in cal.gain_per_step.items())
        value -= sum(cal.constraint_cost_bp[c] for c in model.constraints) / 10_000
        value += cal.scenario_shift.get(model.scenario_id or "", 0.0)
        if model.optimizer_objective != cal.base.optimizer_objective:
            value += cal.objective_shift.get(model.optimizer_objective, 0.0)
        return round(min(0.99, max(0.01, value)), 4)

    def _figures(self, model: PlanModel, success: float) -> Figures:
        spending_first = model.optimizer_objective == "sustainable_spending"
        return Figures(
            probability_of_success=success,
            shortfall_severity=round(0.4 * (1 - success), 4),
            sustainable_spending=round(
                model.retirement_expenses
                * 12
                * (0.8 + 0.3 * success)
                * (1.03 if spending_first else 1.0),
                -2,
            ),
            median_net_to_heirs=round(
                300_000 + 700_000 * success - (80_000 if spending_first else 0), -3
            ),
            healthcare_risk=round(0.02 + 0.20 * (1 - success), 4),
            early_retirement_risk=round(
                max(
                    0.01, 0.03 + 0.25 * (1 - success) - 0.01 * self._steps(model, "retirement_age")
                ),
                4,
            ),
            inflation_risk=round(0.02 + 0.15 * (1 - success), 4),
        )

    # optimizer ------------------------------------------------------------

    def solve(self, version: PlanVersion, strategy_id: str) -> OptimizeResult:
        model = version.model
        self._check(model)
        figures = self._figures(model, self._success(model, optimized=True))
        start = int(model.retirement_age)
        withdrawal = model.retirement_expenses * 12
        at_bound = tuple(
            f"{b.lever}_bound"
            for b in self.cal.levers
            if getattr(model, b.lever) in (b.minimum, b.maximum)
        )
        return OptimizeResult(
            strategy_id=strategy_id,
            version_id=version.version_id,
            yearly=tuple(
                YearCashflow(
                    age=start + i,
                    contribution=0.0,
                    conversion=20_000.0 - 5_000.0 * i,
                    withdrawal=withdrawal,
                )
                for i in range(3)
            ),
            objective=model.optimizer_objective,
            objective_value=figures.get(model.optimizer_objective),
            binding_constraints=tuple(model.constraints) + at_bound,
            sensitivities=tuple(
                Sensitivity(lever=lever, dimension="probability_of_success", gain_per_step=gain)
                for lever, gain in self.cal.gain_per_step.items()
                if any(b.lever == lever for b in self.cal.levers)
            ),
            cheap_decisions=tuple(
                CheapDecision(
                    preset_id=pid, label=self.cal.constraint_labels.get(pid, pid), cost_bp=cost
                )
                for pid, cost in self.cal.constraint_cost_bp.items()
                if pid not in model.constraints
            ),
        )

    # simulator ------------------------------------------------------------

    def run(
        self, strategy: Strategy, market_set: MarketSet, solution: OptimizeResult | None = None
    ) -> SimulateResult:
        # The toy re-derives its figures from the plan model, so it ignores `solution`.
        model = strategy.model
        self._check(model)
        success = self._success(model, optimized=strategy.optimized)
        if market_set.used_by != "loop":
            # A different set of paths gives slightly different figures.
            success = round(max(0.01, success - 0.01), 4)
        funded_as_planned = not strategy.optimized or bool(model.rule_id)
        return SimulateResult(
            strategy_id=strategy.strategy_id,
            version_id=strategy.version_id,
            figures=self._figures(model, success),
            # The optimizer plans on a closed-form approximation of growth, so some
            # paths cannot fund a planned withdrawal or conversion. The simulator then
            # delivers them by proportional logic; this is how often that happened.
            unfunded_rate=0.0 if funded_as_planned else round(0.08 * (1 - success), 4),
        )
