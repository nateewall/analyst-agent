"""Part 9's stage-0 check, on whatever engines ANALYST_AGENT_ENGINES selects.

When the configured engines support scenarios (Engines.counterfactual), their base
scenario must reproduce the single run exactly: the same strategy under the base
assumptions, on the same market set, gives the single run's figures, and the
optimum evaluated with its own strategy shows no regret. Skipped for engines that
do not support scenarios, such as the stub.
"""

import pytest

from analyst_agent.counterfactual import (
    BASE,
    evaluate_fixed,
    optimizer_regret,
    resolve_under,
    simulate_under,
    strategy_from_optimize,
    workbench_for,
)


@pytest.fixture(scope="module")
def bench(engines, contract_plan, market):
    if engines.counterfactual is None:
        pytest.skip(f"engines {engines.version} do not support scenarios")
    return workbench_for(engines, contract_plan, market)


@pytest.fixture(scope="module")
def solution(engines, contract_plan):
    return engines.optimizer.optimize(contract_plan, "s-contract")


def test_the_base_scenario_reproduces_the_single_run_simulation(
    bench, engines, contract_plan, market, solution
):
    single = engines.simulator.simulate(contract_plan, solution, market)
    counterfactual, _ = simulate_under(bench, strategy_from_optimize(solution), BASE)
    assert dict(counterfactual.figures) == dict(single.metrics)


def test_the_run_strategy_shows_no_regret_under_the_base_assumptions(bench, solution):
    optimum, _ = resolve_under(bench, BASE)
    own, _ = evaluate_fixed(bench, strategy_from_optimize(solution), BASE)
    regret, _ = optimizer_regret(
        optimum, own, bench.optimizer.sense, label="run strategy", scenario_id=BASE
    )
    assert regret == 0.0


def test_the_library_scenarios_resolve_with_known_assumptions(bench):
    library = bench.library
    for scenario_id in library.ids():
        resolved = library.resolve(scenario_id)
        assert set(resolved.assumptions) == set(resolved.base)
