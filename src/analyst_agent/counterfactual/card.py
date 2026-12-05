"""C1. The counterfactual card: what one scenario does to a plan, in three runs.

    recommended  the recommended strategy under the base assumptions
    exposed      the same strategy under the scenario
    adapted      the strategy re-optimized for the scenario

Part 9 calls the first column "base". Here it is `recommended`, because in the single
run "base" means the plan as it stands. Pass the run's own strategy
(`strategy_from_optimize`) so the card explains the strategy the run recommended;
its recommended column on the run's market set is then the run's optimized
simulation (Part 9's stage-0 check).

Damage is how much worse the exposed run is than the recommended one. Recovered is how
much better the adapted run is than the exposed one. Both are oriented by the
measure's direction, so a positive damage is always harm and a positive recovered is
always a gain. On the optimizer row, recovered is the regret.
"""

from dataclasses import dataclass
from typing import Literal

from ..placeholders import LEVEL_METRICS
from .engines import better
from .regret import beaten_flag, beats_optimum, is_exact, optimizer_regret
from .scenarios import BASE
from .strategies import OPTIMIZER_DEFAULT, Carry, Strategy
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
    """One measure across the three runs."""

    name: str
    recommended: float
    exposed: float
    adapted: float
    better: Literal["higher", "lower"]
    # The strategy form these three figures were computed under.
    carry: str
    # Set on the optimizer row: the regret, zeroed inside the solver gap.
    regret: float | None = None

    @property
    def _sign(self) -> float:
        return 1.0 if self.better == "higher" else -1.0

    @property
    def damage(self) -> float:
        """How much worse exposed is than recommended. Positive is harm."""
        return self._sign * (self.recommended - self.exposed)

    @property
    def recovered(self) -> float:
        """How much better adapted is than exposed. Positive is a gain."""
        if self.regret is not None:
            return self.regret
        return self._sign * (self.adapted - self.exposed)


@dataclass(frozen=True)
class CounterfactualCard:
    scenario_id: str
    scenario_version: str
    scenario_hash: str
    # Every figure here is what the engines compute under the scenario, not a forecast.
    hypothetical: bool
    optimizer: ThreeRuns
    # The recommended strategy's regret in this scenario, in objective units. Zero when
    # the difference is inside the solver gap.
    regret: float
    regret_within_gap: bool
    simulated: tuple[ThreeRuns, ...]
    # Adapted against exposed on the same stored draws.
    success_comparison: PairedComparison | None
    # Adapted minus recommended, for the decisions made now (year 0).
    first_year_change: dict[str, float]
    exposed_unfunded: float
    exposed_unfunded_rate: float
    run_ids: tuple[str, ...]
    # Set when the optimizer is not exact and the strategy beat its optimum: the regret
    # is then zero, outside the gap (`regret.optimizer_regret`).
    flags: tuple[str, ...] = ()

    @property
    def optimizer_carry(self) -> str:
        return self.optimizer.carry

    @property
    def simulated_carry(self) -> str | None:
        return self.simulated[0].carry if self.simulated else None


def counterfactual_card(
    bench: Workbench,
    scenario_id: str,
    recommended: Strategy | None = None,
    carry: Carry = OPTIMIZER_DEFAULT,
) -> CounterfactualCard:
    """The card for one scenario. Without ``recommended``, the base optimum is re-solved."""
    scenario = bench.library.resolve(scenario_id)
    sense = bench.optimizer.sense
    exact = is_exact(bench.optimizer)
    flags: list[str] = []

    base, r_base = resolve_under(bench, BASE)
    strategy = recommended or base.strategy
    run_ids = [r_base.run_id]
    if recommended is None:
        as_recommended = base.objective_value
    else:
        evaluation, r_rec = evaluate_fixed(bench, strategy, BASE, carry)
        run_ids.append(r_rec.run_id)
        optimizer_regret(
            base, evaluation, sense, label=strategy.label, scenario_id=BASE, exact=exact
        )
        if not exact and (margin := beats_optimum(base, evaluation, sense)):
            flags.append(beaten_flag(strategy.label, BASE, margin))
        as_recommended = evaluation.objective_value
    adapted, r_adapted = resolve_under(bench, scenario_id)
    exposed, r_exposed = evaluate_fixed(bench, strategy, scenario_id, carry)
    run_ids += [r_adapted.run_id, r_exposed.run_id]
    regret, within_gap = optimizer_regret(
        adapted, exposed, sense, label=strategy.label, scenario_id=scenario_id, exact=exact
    )
    if not exact and (margin := beats_optimum(adapted, exposed, sense)):
        flags.append(beaten_flag(strategy.label, scenario_id, margin))

    sim_rec, s_rec = simulate_under(bench, strategy, BASE)
    sim_exposed, s_exposed = simulate_under(bench, strategy, scenario_id)
    sim_adapted, s_adapted = simulate_under(bench, adapted.strategy, scenario_id)
    run_ids += [s_rec.run_id, s_exposed.run_id, s_adapted.run_id]
    sim_carry = bench.simulator.carry.key

    simulated = tuple(
        ThreeRuns(
            name=metric,
            recommended=sim_rec.figures[metric],
            exposed=sim_exposed.figures[metric],
            adapted=sim_adapted.figures[metric],
            better=better(metric),
            carry=sim_carry,
        )
        for metric in LEVEL_METRICS
    )
    comparison = (
        compare_paired(sim_adapted, sim_exposed, "success")
        if "success" in sim_adapted.per_path
        else None
    )
    now_rec = strategy.first_years(1)
    now_adapted = adapted.strategy.first_years(1)
    return CounterfactualCard(
        scenario_id=scenario.scenario_id,
        scenario_version=scenario.version,
        scenario_hash=scenario.values_hash,
        hypothetical=True,
        optimizer=ThreeRuns(
            name="objective",
            recommended=as_recommended,
            exposed=exposed.objective_value,
            adapted=adapted.objective_value,
            better="higher" if sense == "max" else "lower",
            carry=carry.key,
            regret=regret,
        ),
        regret=regret,
        regret_within_gap=within_gap,
        simulated=simulated,
        success_comparison=comparison,
        first_year_change={
            name: now_adapted[name][0] - now_rec[name][0]
            for name in now_rec
            if now_rec[name] and now_adapted.get(name)
        },
        exposed_unfunded=exposed.unfunded,
        exposed_unfunded_rate=sim_exposed.unfunded_rate,
        run_ids=tuple(dict.fromkeys(run_ids)),
        flags=tuple(dict.fromkeys(flags)),  # the base card checks one cell twice
    )
