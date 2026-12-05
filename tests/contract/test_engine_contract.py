"""The engine contract, run against whatever ANALYST_AGENT_ENGINES selects.

These tests name no figures, so they pass unchanged on the stub and on the supplied
engines. Run them against the engine package with a plan in its schema:

    ANALYST_AGENT_ENGINES=your_pkg.analyst:engines \\
    ANALYST_AGENT_CONTRACT_PLAN=path/to/plan.json \\
    uv run pytest tests/contract
"""

import pytest

from analyst_agent.engines import CannotRepresent
from analyst_agent.placeholders import METRICS

SHARES = [name for name, spec in METRICS.items() if spec.unit in ("percent", "points")]


def test_both_engines_name_their_build(engines):
    assert engines.optimizer.version and engines.simulator.version
    assert engines.contract_version


def test_the_optimizer_answers_for_the_plan_and_strategy_it_was_given(engines, contract_plan):
    solution = engines.optimizer.optimize(contract_plan, "s-contract")
    assert (solution.plan_id, solution.strategy_id) == (contract_plan.plan_id, "s-contract")
    assert solution.yearly, "a strategy has yearly cashflows"
    # The strategy itself, one value per plan year, so a scenario can carry it.
    assert solution.decisions, "OptimizeResult.decisions names the strategy's decisions"
    lengths = {len(values) for values in solution.decisions.values()}
    assert len(lengths) == 1, "every decision covers the same plan years"


@pytest.mark.parametrize("optimized", [False, True], ids=["base", "optimized"])
def test_the_simulator_returns_every_metric_in_range(engines, contract_plan, market, optimized):
    solution = engines.optimizer.optimize(contract_plan, "s-contract") if optimized else None
    result = engines.simulator.simulate(contract_plan, solution, market)
    assert result.plan_id == contract_plan.plan_id
    assert result.strategy_id == (solution.strategy_id if solution else None)
    assert set(METRICS) <= set(result.metrics)
    for name in SHARES:
        assert -1.0 <= result.metrics[name] <= 1.0, name
    assert 0.0 <= result.metrics["probability_of_success"] <= 1.0
    assert 0.0 <= result.unfunded_rate <= 1.0


def test_the_same_inputs_give_the_same_figures(engines, contract_plan, market):
    def once():
        solution = engines.optimizer.optimize(contract_plan, "s-contract")
        return solution, engines.simulator.simulate(contract_plan, solution, market)

    assert once() == once()


def test_a_plan_the_engine_cannot_read_raises_cannot_represent(engines, contract_plan, market):
    unreadable = contract_plan.model_copy(update={"body": {}})
    with pytest.raises(CannotRepresent):
        engines.optimizer.optimize(unreadable, "s-contract")
    with pytest.raises(CannotRepresent):
        engines.simulator.simulate(unreadable, None, market)
