"""G1 to G3 over a gurobipy model. Needs ``gurobipy`` and a Gurobi license.

Run so far only on the toy conversion model in tests/counterfactual/test_gurobi_engine.py
(gurobipy 14.0.0 with its size-limited license; ``uv run --group gurobi``), with and
without an SOS constraint. It has not met the product model: writing that model's
`ModelBuilder` is the engine team's first job.

The engine team supplies one object, the `ModelBuilder`. It builds the plan's model
under a set of assumption values and says where the decisions, the unfunded slack
and each assumption sit in it. `GurobiOptimizer` then implements `OptimizerEngine`.

Three things follow from the model having SOS constraints (playbook, "What the SOS
constraints change"):

- Gurobi solves it as a mixed-integer program and returns no duals. Sensitivities
  are read from ``Model.fixed()``, which holds the SOS choices at their solved values
  and is a linear program because the objective is linear.
- Those sensitivities hold only while the SOS choice holds.
- The solver gap is part of every regret figure, so solves run with ``MIPGap`` at
  zero unless told otherwise, and the gap achieved is returned.

Both G1 and G2 report the penalized objective (the unfunded slack's penalty
included), so a scenario's optimum evaluated in its own scenario gives the optimum
back and its regret is zero. The unfunded dollars are reported beside it.

TODO(engines), in the order the playbook's experiments need them:
- X1: compare a re-solve started from the previous solution with a fresh build. No
  warm start is used now, so figures never depend on the order scenarios are solved.
- X3, X4: check sensitivities against re-solves, and flag duals that are not unique.
- Z5: send a regret-matrix column through one multi-scenario call (fixing a decision
  is a bound change) and measure it against the loop in `regret.regret_matrix`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from .engines import FixedEvaluation, Sense, Sensitivity, SolveFailed, SolveResult
from .scenarios import BASE, ResolvedScenario
from .strategies import Carry, Strategy, StrategyForm

try:
    import gurobipy as gp
    from gurobipy import GRB
except ImportError:  # pragma: no cover - exercised only where gurobipy is missing
    gp = None
    GRB = None


@dataclass(frozen=True)
class AssumptionEffect:
    """How one more unit of an assumption moves the model, at the point it was built.

    Every constraint and variable named here must have a name in the model: the
    sensitivities are read from the fixed model, where objects are found by name.
    """

    # (constraint, change in its right-hand side)
    rhs: Sequence[tuple[Any, float]] = ()
    # (constraint, variable, change in that coefficient)
    coefficients: Sequence[tuple[Any, Any, float]] = ()
    # (variable, change in its objective coefficient)
    objective: Sequence[tuple[Any, float]] = ()
    # Change in the objective's constant term.
    objective_constant: float = 0.0


class ModelBuilder(Protocol):
    """What the engine team supplies for one plan."""

    version: str
    sense: Sense
    # Objective cost of one unfunded dollar, so it can be backed out of the value.
    unfunded_penalty: float

    def build(self, assumptions: Mapping[str, float]) -> Any:
        """A fresh model for these assumption values, with every object named."""
        ...

    def decision_vars(self, model: Any) -> Mapping[str, Sequence[Any]]:
        """Decision name to one variable per year, year 0 first."""
        ...

    def unfunded_vars(self, model: Any) -> Sequence[Any]:
        """Penalized slack on the funding constraints. Nonzero only where no strategy
        can fund what the scenario asks for."""
        ...

    def assumption_effects(self, model: Any) -> Mapping[str, AssumptionEffect]:
        """The assumptions this model can give a sensitivity for."""
        ...


class Infeasible(SolveFailed):
    """Gurobi proved the model infeasible."""


class GurobiOptimizer:
    """Implements `OptimizerEngine` over a `ModelBuilder`."""

    def __init__(self, builder: ModelBuilder, *, mip_gap: float = 0.0) -> None:
        if gp is None:
            raise ImportError("GurobiOptimizer needs gurobipy")
        self.builder = builder
        self.mip_gap = mip_gap
        self.version = f"gurobi:{builder.version}:gap{mip_gap:g}"
        self.sense: Sense = builder.sense
        # One plan per instance. Keyed on the resolved values, never on the name alone.
        self._models: dict[str, tuple[Any, float]] = {}

    # shared ----------------------------------------------------------------

    def _optimize(self, model: Any) -> float:
        """Solve and return the relative gap achieved.

        Raises `SolveFailed` unless the solve reached optimality. An infeasible model
        raises `Infeasible`, which the fixed evaluation turns into ``feasible=False``.
        """
        model.Params.MIPGap = self.mip_gap
        model.optimize()
        if model.Status in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
            raise Infeasible(f"Gurobi status {model.Status}: infeasible")
        if model.Status != GRB.OPTIMAL:
            # TIME_LIMIT, SUBOPTIMAL and the rest: not an answer, and not "infeasible".
            raise SolveFailed(f"Gurobi stopped with status {model.Status} before optimality")
        return float(model.MIPGap) if model.IsMIP else 0.0

    def _solved(self, scenario: ResolvedScenario) -> tuple[Any, float]:
        key = scenario.values_hash
        if key not in self._models:
            model = self.builder.build(scenario.assumptions)
            try:
                gap = self._optimize(model)
            except Infeasible as error:
                raise SolveFailed(
                    f"no plan is feasible under {scenario.scenario_id!r}: {error}"
                ) from None
            self._models[key] = (model, gap)
        return self._models[key]

    def _unfunded(self, model: Any) -> float:
        return float(sum(v.X for v in self.builder.unfunded_vars(model)))

    # G1 --------------------------------------------------------------------

    def resolve_under(self, scenario: ResolvedScenario) -> SolveResult:
        model, gap = self._solved(scenario)
        decisions = {
            name: tuple(float(v.X) for v in variables)
            for name, variables in self.builder.decision_vars(model).items()
        }
        base = scenario.scenario_id == BASE
        return SolveResult(
            scenario_id=scenario.scenario_id,
            strategy=Strategy(
                label="Recommended" if base else f"Best under {scenario.scenario_id}",
                source="recommended" if base else "scenario_optimum",
                decisions=decisions,
                built_under=scenario.scenario_id,
            ),
            objective_value=float(model.ObjVal),
            status="optimal",
            gap=gap,
            unfunded=self._unfunded(model),
        )

    # G2 --------------------------------------------------------------------

    def evaluate_fixed(
        self, strategy: Strategy, scenario: ResolvedScenario, carry: Carry
    ) -> FixedEvaluation:
        if carry.form is StrategyForm.RULE:
            raise ValueError("this engine fixes decisions by year; it cannot carry a rule")
        model = self.builder.build(scenario.assumptions)
        for name, variables in self.builder.decision_vars(model).items():
            if name not in strategy.decisions:
                raise SolveFailed(
                    f"strategy {strategy.label!r} has no decision {name!r}, which the model fixes"
                )
            values = strategy.decisions[name]
            years = (
                len(variables)
                if carry.form is StrategyForm.SCHEDULE
                else min(carry.committed_years, len(variables))
            )
            if len(values) < years:
                raise SolveFailed(
                    f"strategy {strategy.label!r} has {len(values)} years of {name!r}; "
                    f"carrying it as {carry.key} needs {years}"
                )
            for var, value in zip(variables[:years], values[:years], strict=True):
                var.LB = value
                var.UB = value
        model.update()
        try:
            gap = self._optimize(model)
        except Infeasible:
            return FixedEvaluation(scenario.scenario_id, float("nan"), float("nan"), False, 0.0)
        # The penalized objective, the same basis as resolve_under.
        return FixedEvaluation(
            scenario.scenario_id, float(model.ObjVal), self._unfunded(model), True, gap
        )

    # G3 --------------------------------------------------------------------

    def sensitivities(self, scenario: ResolvedScenario) -> tuple[Sensitivity, ...]:
        model, _ = self._solved(scenario)
        effects = self.builder.assumption_effects(model)
        if model.IsMIP:
            lp = model.fixed()
            lp.Params.OutputFlag = 0
            lp.Params.Method = 1  # dual simplex, so a basis and ranging are available
            lp.optimize()
            if lp.Status != GRB.OPTIMAL:
                raise SolveFailed(f"fixed model: Gurobi status {lp.Status}")
        else:
            lp = model
        rows = []
        for name, effect in effects.items():
            value = effect.objective_constant
            for constr, d_rhs in effect.rhs:
                value += lp.getConstrByName(constr.ConstrName).Pi * d_rhs
            for constr, var, d_coef in effect.coefficients:
                pi = lp.getConstrByName(constr.ConstrName).Pi
                value -= pi * d_coef * lp.getVarByName(var.VarName).X
            for var, d_obj in effect.objective:
                value += d_obj * lp.getVarByName(var.VarName).X
            low, high = self._range(lp, effect, scenario.assumptions[name])
            # TODO(X4): set `unique` by checking the basis for degeneracy.
            rows.append(Sensitivity(name, float(value), low, high, unique=None, method="dual"))
        return tuple(rows)

    @staticmethod
    def _range(lp: Any, effect: AssumptionEffect, at: float) -> tuple[float | None, float | None]:
        """The ranging interval in the assumption's own units, where one exists.

        Only a single right-hand side maps cleanly. Anything else gets no interval.
        """
        if len(effect.rhs) != 1 or effect.coefficients or effect.objective:
            return None, None
        constr, d_rhs = effect.rhs[0]
        if d_rhs == 0:
            return None, None
        twin = lp.getConstrByName(constr.ConstrName)
        ends = []
        for bound in (twin.SARHSLow, twin.SARHSUp):
            # Gurobi reports an unbounded end as +/- GRB.INFINITY (1e100).
            ends.append(None if abs(bound) >= GRB.INFINITY else at + (bound - twin.RHS) / d_rhs)
        finite = sorted(e for e in ends if e is not None)
        if len(finite) == 2:
            return float(finite[0]), float(finite[1])
        if not finite:
            return None, None
        # One end is unbounded: which side depends on the sign of d_rhs.
        (end,) = finite
        unbounded_low = (ends[0] is None) == (d_rhs > 0)
        return (None, float(end)) if unbounded_low else (float(end), None)
