"""C1. The counterfactual card: what one scenario does to a plan, in three runs.

    base     the recommended strategy under the base assumptions
    exposed  the same strategy under the scenario
    adapted  the strategy re-optimized for the scenario

Exposed minus base is the damage. Adapted minus exposed is what re-planning
recovers, which is also the regret of the recommended strategy in that scenario.
"""

from dataclasses import dataclass

from .engines import DIMENSION_BETTER, SolveFailed
from .scenarios import BASE
from .strategies import OPTIMIZER_DEFAULT, Carry
from .workbench import (
    PairedComparison,
    Workbench,
    compare_paired,
    evaluate_fixed,
    resolve_under,
    simulate_under,
)


@dataclass(frozen=True)
class ThreeRuns:
    """One measure across the three runs. Signs are raw: adapted minus exposed, etc."""

    name: str
    base: float
    exposed: float
    adapted: float
    better: str

    @property
    def damage(self) -> float:
        return self.exposed - self.base

    @property
    def recovered(self) -> float:
        return self.adapted - self.exposed


@dataclass(frozen=True)
class CounterfactualCard:
    scenario_id: str
    scenario_version: str
    # Every figure here is what the engines compute under the scenario, not a forecast.
    hypothetical: bool
    carry: str
    optimizer: ThreeRuns
    # The recommended strategy's regret in this scenario, in objective units. Zero when
    # the difference is inside the solver gap.
    regret: float
    regret_within_gap: bool
    simulated: tuple[ThreeRuns, ...]
    # Adapted against exposed on the same stored draws.
    success_comparison: PairedComparison | None
    # Adapted minus recommended, for the decisions made now.
    first_year_change: dict[str, float]
    exposed_unfunded: float
    exposed_unfunded_rate: float
    run_ids: tuple[str, ...]


def counterfactual_card(
    bench: Workbench, scenario_id: str, carry: Carry = OPTIMIZER_DEFAULT
) -> CounterfactualCard:
    scenario = bench.library.resolve(scenario_id)
    sign = 1.0 if bench.optimizer.sense == "max" else -1.0

    base, r_base = resolve_under(bench, BASE)
    adapted, r_adapted = resolve_under(bench, scenario_id)
    exposed, r_exposed = evaluate_fixed(bench, base.strategy, scenario_id, carry)
    if not exposed.feasible:
        raise SolveFailed(
            f"the recommended strategy could not be evaluated under {scenario_id!r}: "
            "the model is infeasible even with the unfunded slack"
        )

    # Same rule as the matrix: a difference inside the solver gap is reported as zero.
    tolerance = (max(adapted.gap, exposed.gap) + 1e-9) * max(1.0, abs(adapted.objective_value))
    regret = sign * (adapted.objective_value - exposed.objective_value)
    within_gap = abs(regret) <= tolerance

    sim_base, s_base = simulate_under(bench, base.strategy, BASE)
    sim_exposed, s_exposed = simulate_under(bench, base.strategy, scenario_id)
    sim_adapted, s_adapted = simulate_under(bench, adapted.strategy, scenario_id)

    simulated = tuple(
        ThreeRuns(
            name=dimension,
            base=sim_base.figures[dimension],
            exposed=sim_exposed.figures[dimension],
            adapted=sim_adapted.figures[dimension],
            better=DIMENSION_BETTER.get(dimension, "higher"),
        )
        for dimension in sim_base.figures
    )
    comparison = (
        compare_paired(sim_adapted, sim_exposed, "success")
        if "success" in sim_adapted.per_path
        else None
    )
    now_base = base.strategy.first_years(1)
    now_adapted = adapted.strategy.first_years(1)
    return CounterfactualCard(
        scenario_id=scenario.scenario_id,
        scenario_version=scenario.version,
        hypothetical=True,
        carry=carry.key,
        optimizer=ThreeRuns(
            name="objective",
            base=base.objective_value,
            exposed=exposed.objective_value,
            adapted=adapted.objective_value,
            better="higher" if sign > 0 else "lower",
        ),
        regret=0.0 if within_gap else regret,
        regret_within_gap=within_gap,
        simulated=simulated,
        success_comparison=comparison,
        first_year_change={
            name: now_adapted[name][0] - now_base[name][0] for name in now_base if now_base[name]
        },
        exposed_unfunded=exposed.unfunded,
        exposed_unfunded_rate=sim_exposed.unfunded_rate,
        run_ids=tuple(
            r.run_id for r in (r_base, r_adapted, r_exposed, s_base, s_exposed, s_adapted)
        ),
    )
