"""The core engine-level tools: G1 to G3 on the optimizer, M1 and M2 on the simulator.

A `Workbench` holds everything one plan's counterfactuals share, for one request.
The functions here are thin on purpose: they look the scenario up by ID, call the
engine, and write the run record. The math lives behind the engine interfaces.

Every run is keyed on the resolved scenario (its values, base values, draw mode and
library version), not on the scenario's version string alone, so a library revision
never serves a stale cached run.
"""

import math
from dataclasses import dataclass
from statistics import NormalDist
from typing import TYPE_CHECKING, Literal

import numpy as np

from .engines import (
    FixedEvaluation,
    OptimizerEngine,
    PathOutcomes,
    Sensitivity,
    SimulatorEngine,
    SolveResult,
)
from .records import RunRecord, RunStore
from .scenarios import ResolvedScenario, ScenarioLibrary
from .shocks import ShockBank
from .strategies import OPTIMIZER_DEFAULT, Carry, Strategy

if TYPE_CHECKING:
    from ..contracts import Manifest, PlanDocument
    from ..engines import Engines
    from ..logs import LogSink
    from ..placeholders import MarketSet


@dataclass
class Workbench:
    optimizer: OptimizerEngine
    simulator: SimulatorEngine
    library: ScenarioLibrary
    bank: ShockBank
    store: RunStore


class NoCounterfactualEngines(ValueError):
    """The configured engines do not support scenarios."""


def workbench_for(
    engines: "Engines",
    plan: "PlanDocument",
    market_set: "MarketSet",
    *,
    log: "LogSink | None" = None,
    manifest: "Manifest | None" = None,
    request_id: str = "counterfactual",
) -> Workbench:
    """A fresh workbench for one plan, from the same engine plug-in as the single run.

    Build one per request: the engines it binds and the store hold per-plan state.
    """
    cf = engines.counterfactual
    if cf is None:
        raise NoCounterfactualEngines(
            f"engines {engines.version!r} do not support scenarios (Engines.counterfactual is None)"
        )
    optimizer, simulator = cf.for_plan(plan)
    return Workbench(
        optimizer=optimizer,
        simulator=simulator,
        library=cf.library(),
        bank=cf.bank(plan, market_set),
        store=RunStore.for_plan(plan, log=log, manifest=manifest, request_id=request_id),
    )


def _scenario_fields(scenario: ResolvedScenario) -> dict:
    return {
        "scenario_id": scenario.scenario_id,
        "scenario_version": scenario.version,
        "library_version": scenario.library_version,
        "scenario_hash": scenario.values_hash,
    }


# Optimizer tools ---------------------------------------------------------------


def resolve_under(bench: Workbench, scenario_id: str) -> tuple[SolveResult, RunRecord]:
    """G1. The best strategy if the scenario were true (the adapted run)."""
    scenario = bench.library.resolve(scenario_id)
    return bench.store.run(
        "solve",
        (bench.optimizer.version, scenario.scenario_id, scenario.values_hash),
        lambda: bench.optimizer.resolve_under(scenario),
        lambda result, run_id: RunRecord(
            run_id=run_id,
            kind="solve",
            engine_version=bench.optimizer.version,
            plan_version=bench.store.plan_version,
            **_scenario_fields(scenario),
            strategy_fingerprint=result.strategy.fingerprint,
            solver_status=result.status,
            solver_gap=result.gap,
            summary={"objective_value": result.objective_value, "unfunded": result.unfunded},
        ),
    )


def evaluate_fixed(
    bench: Workbench, strategy: Strategy, scenario_id: str, carry: Carry = OPTIMIZER_DEFAULT
) -> tuple[FixedEvaluation, RunRecord]:
    """G2. What a given strategy is worth under a scenario (the exposed run)."""
    scenario = bench.library.resolve(scenario_id)
    return bench.store.run(
        "evaluate_fixed",
        (
            bench.optimizer.version,
            scenario.scenario_id,
            scenario.values_hash,
            strategy.fingerprint,
            carry.key,
        ),
        lambda: bench.optimizer.evaluate_fixed(strategy, scenario, carry),
        lambda result, run_id: RunRecord(
            run_id=run_id,
            kind="evaluate_fixed",
            engine_version=bench.optimizer.version,
            plan_version=bench.store.plan_version,
            **_scenario_fields(scenario),
            strategy_fingerprint=strategy.fingerprint,
            carry=carry.key,
            solver_status="optimal" if result.feasible else "infeasible",
            solver_gap=result.gap,
            summary={"objective_value": result.objective_value, "unfunded": result.unfunded},
        ),
    )


def get_sensitivities(
    bench: Workbench, scenario_id: str
) -> tuple[tuple[Sensitivity, ...], RunRecord]:
    """G3. The value of one more unit of each assumption, on the current segment."""
    scenario = bench.library.resolve(scenario_id)
    return bench.store.run(
        "sensitivities",
        (bench.optimizer.version, scenario.scenario_id, scenario.values_hash),
        lambda: bench.optimizer.sensitivities(scenario),
        lambda result, run_id: RunRecord(
            run_id=run_id,
            kind="sensitivities",
            engine_version=bench.optimizer.version,
            plan_version=bench.store.plan_version,
            **_scenario_fields(scenario),
            summary={row.assumption: row.marginal_value for row in result},
        ),
    )


# Simulator tools ---------------------------------------------------------------


def simulate_under(
    bench: Workbench, strategy: Strategy, scenario_id: str
) -> tuple[PathOutcomes, RunRecord]:
    """M1. How a strategy fares under a scenario, on the bank's stored draws.

    The record carries the simulator's own strategy form (`SimulatorEngine.carry`),
    which can differ from the optimizer's.
    """
    scenario = bench.library.resolve(scenario_id)
    carry = bench.simulator.carry
    return bench.store.run(
        "simulate",
        (
            bench.simulator.version,
            scenario.scenario_id,
            scenario.values_hash,
            strategy.fingerprint,
            carry.key,
            bench.bank.fingerprint,
        ),
        lambda: bench.simulator.simulate_under(strategy, scenario, bench.bank),
        lambda result, run_id: RunRecord(
            run_id=run_id,
            kind="simulate",
            engine_version=bench.simulator.version,
            plan_version=bench.store.plan_version,
            **_scenario_fields(scenario),
            strategy_fingerprint=strategy.fingerprint,
            carry=carry.key,
            market_set=bench.bank.fingerprint,
            draw_mode=result.draw_mode,
            summary=dict(result.figures),
        ),
    )


class NotPaired(ValueError):
    """Two results were not run on the same stored draws, so they cannot be paired."""


@dataclass(frozen=True)
class PairedComparison:
    """M2. Whether the difference between two runs is real. Differences are a minus b."""

    measure: str
    better: Literal["higher", "lower"]
    paths: int
    mean_a: float
    mean_b: float
    mean_difference: float
    standard_error: float
    interval: tuple[float, float]
    confidence: float
    # Share of paths on which a is strictly better than b, in the measure's direction.
    win_rate: float
    # For a boolean measure: paths true only under a, and only under b, with an exact
    # two-sided test that the two are equally likely.
    only_a: int | None = None
    only_b: int | None = None
    flip_p_value: float | None = None


def compare_paired(
    a: PathOutcomes,
    b: PathOutcomes,
    measure: str = "success",
    confidence: float = 0.95,
    better: Literal["higher", "lower"] | None = None,
) -> PairedComparison:
    """M2. Compare two runs path by path on the same stored draws.

    ``better`` defaults to the direction the result declares for the measure
    (`PathOutcomes.per_path_better`); a boolean measure is higher-is-better.
    """
    if a.bank != b.bank:
        raise NotPaired(f"runs used different stored draws: {a.bank} and {b.bank}")
    if a.draw_mode != b.draw_mode:
        raise NotPaired(f"runs used different draw modes: {a.draw_mode} and {b.draw_mode}")
    xa, xb = a.per_path[measure], b.per_path[measure]
    boolean = xa.dtype == bool and xb.dtype == bool
    if better is None:
        declared = a.per_path_better.get(measure) or b.per_path_better.get(measure)
        if declared is None and not boolean:
            raise ValueError(f"no direction declared for per-path measure {measure!r}")
        better = declared or "higher"
    fa, fb = xa.astype(float), xb.astype(float)
    diff = fa - fb
    n = diff.size
    se = float(diff.std(ddof=1) / math.sqrt(n)) if n > 1 else 0.0
    z = NormalDist().inv_cdf(0.5 + confidence / 2)
    mean = float(diff.mean())
    only_a = only_b = None
    p_value = None
    if boolean:
        only_a, only_b = int(np.sum(xa & ~xb)), int(np.sum(~xa & xb))
        p_value = _exact_sign_test(only_a, only_b)
    wins = diff > 0 if better == "higher" else diff < 0
    return PairedComparison(
        measure=measure,
        better=better,
        paths=n,
        mean_a=float(fa.mean()),
        mean_b=float(fb.mean()),
        mean_difference=mean,
        standard_error=se,
        interval=(mean - z * se, mean + z * se),
        confidence=confidence,
        win_rate=float(np.mean(wins)),
        only_a=only_a,
        only_b=only_b,
        flip_p_value=p_value,
    )


def _exact_sign_test(only_a: int, only_b: int) -> float:
    """Two-sided exact test on the paths that flip (McNemar's exact test)."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)
