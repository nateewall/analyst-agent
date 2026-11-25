"""The engine contract, run against whatever ANALYST_AGENT_ENGINES selects.

These tests name no figures, so they pass unchanged on the stub and on the real
engines. Run them against the internal engine package with:

    ANALYST_AGENT_ENGINES=package \\
    ANALYST_AGENT_ENGINE_CLIENT=your_pkg.client:make \\
    uv run pytest tests/contract

TODO(engines): the plan below is the scaffold's three-lever stand-in. Once the plan
adapter exists, add plans from the benchmark set that the real engines can solve.
"""

import pytest

from analyst_agent.bootstrap import build_engines
from analyst_agent.config import Settings
from analyst_agent.contracts import PlanVersion, Strategy
from analyst_agent.contracts.scope import Dimension, LeverName
from analyst_agent.engines import CannotRepresent, Engines
from analyst_agent.fixtures import current_plan, scope_record, stub_engines
from analyst_agent.placeholders import MARKET_SETS

LEVERS = set(LeverName.__args__)
DIMENSIONS = set(Dimension.__args__)
SHARES = (
    "probability_of_success",
    "shortfall_severity",
    "healthcare_risk",
    "early_retirement_risk",
    "inflation_risk",
)


@pytest.fixture(scope="module")
def engines() -> Engines:
    settings = Settings.from_env()
    return build_engines(settings, stub=lambda: stub_engines(current_plan(), scope_record()))


def version(**plan) -> PlanVersion:
    return PlanVersion(
        version_id="v-contract",
        parent_id=None,
        slot="optimal",
        model=current_plan(**plan),
        source="optimal",
    )


def solve_and_run(engines: Engines, market: str = "loop-v0", **plan):
    v = version(**plan)
    solution = engines.optimizer.solve(v, "s-contract")
    strategy = Strategy(
        strategy_id="s-contract", version_id=v.version_id, model=v.model, optimized=True
    )
    return solution, engines.simulator.run(strategy, MARKET_SETS[market], solution)


def test_both_engines_name_their_build(engines):
    assert engines.optimizer.version and engines.simulator.version
    assert engines.contract_version == "0.1.0"


def test_the_optimizer_answers_for_the_version_and_strategy_it_was_given(engines):
    solution, _ = solve_and_run(engines)
    assert (solution.strategy_id, solution.version_id) == ("s-contract", "v-contract")
    assert solution.yearly, "a strategy has yearly cashflows"
    assert solution.objective == current_plan().optimizer_objective


def test_sensitivities_name_real_levers_and_dimensions(engines):
    solution, _ = solve_and_run(engines)
    for sensitivity in solution.sensitivities:
        assert sensitivity.lever in LEVERS
        assert sensitivity.dimension in DIMENSIONS


def test_the_simulator_returns_all_seven_figures_in_range(engines):
    _, result = solve_and_run(engines)
    assert result.strategy_id == "s-contract"
    figures = result.figures.model_dump()
    assert set(figures) == DIMENSIONS
    for name in SHARES:
        assert 0.0 <= figures[name] <= 1.0, name
    assert figures["sustainable_spending"] >= 0 and figures["median_net_to_heirs"] >= 0
    assert 0.0 <= result.unfunded_rate <= 1.0


def test_the_current_plan_simulates_without_a_solution(engines):
    v = version()
    as_is = Strategy(strategy_id="s-as-is", version_id=v.version_id, model=v.model, optimized=False)
    result = engines.simulator.run(as_is, MARKET_SETS["loop-v0"], None)
    assert result.strategy_id == "s-as-is"


def test_the_same_inputs_give_the_same_figures(engines):
    first = solve_and_run(engines)
    second = solve_and_run(engines)
    assert first == second


def test_what_the_engine_cannot_represent_raises_cannot_represent(engines):
    with pytest.raises(CannotRepresent):
        solve_and_run(engines, constraints=("no_such_preset_constraint",))
