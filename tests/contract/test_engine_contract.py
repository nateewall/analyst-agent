"""The engine contract, run against whatever ANALYST_AGENT_ENGINES selects.

These tests name no figures, so they pass unchanged on the stub and on the supplied
engines. Run them against the engine package with a plan in its schema:

    ANALYST_AGENT_ENGINES=your_pkg.analyst:engines \\
    ANALYST_AGENT_CONTRACT_PLAN=path/to/plan.json \\
    uv run pytest tests/contract
"""

import pytest

from analyst_agent.bootstrap import build_engines
from analyst_agent.engines import CannotRepresent
from analyst_agent.placeholders import METRICS, MarketSet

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


@pytest.mark.parametrize("optimized", [False, True], ids=["base", "optimized"])
def test_yearly_rows_cover_the_plan_years_whatever_the_market_set(
    engines, settings, contract_plan, market, optimized
):
    # Optional since contract 0.4.0: a simulator that gives the plan's years on its mean
    # path gives one row a year from the first, and the same rows on any market set.
    solution = engines.optimizer.optimize(contract_plan, "s-contract") if optimized else None
    result = engines.simulator.simulate(contract_plan, solution, market)
    other = MarketSet(f"{market.name}-other", market.paths, market.seed + 1, market.used_by)
    assert engines.simulator.simulate(contract_plan, solution, other).yearly == result.yearly
    # Also from engines built afresh by the same factory, so rows an engine kept from an
    # earlier simulation cannot stand in for the ones the other market set gives.
    fresh = build_engines(settings)
    again = fresh.optimizer.optimize(contract_plan, "s-contract") if optimized else None
    assert fresh.simulator.simulate(contract_plan, again, other).yearly == result.yearly
    assert [year.plan_year for year in result.yearly] == list(range(len(result.yearly)))
    assert len({year.year - year.plan_year for year in result.yearly}) <= 1  # consecutive


@pytest.mark.parametrize("optimized", [False, True], ids=["base", "optimized"])
def test_path_outcomes_and_the_estate_agree_with_the_figures(
    engines, contract_plan, market, optimized
):
    # Optional since contract 0.5.0: a simulator that reports what each path did gives
    # one entry a path of the market set, with no cut on a path never short and a cut of
    # at most all of the need on one that is; the estate before heirs' tax is the last
    # row's balances, and what heirs keep is no more. That the outcomes reproduce the
    # metrics is by the definitions each simulator states, so it is tested per engine
    # (for Owl, tests/test_paths.py), not here.
    solution = engines.optimizer.optimize(contract_plan, "s-contract") if optimized else None
    result = engines.simulator.simulate(contract_plan, solution, market)
    paths = result.paths
    if paths is not None:
        assert len(paths.first_short_plan_year) == len(paths.shortfall) == market.paths
        for year, cut in zip(paths.first_short_plan_year, paths.shortfall, strict=True):
            assert (cut == 0.0) if year is None else (0.0 < cut <= 1.0 and year >= 0)
        assert 0 <= paths.stress_paths <= market.paths
        for funded in paths.stress_funded.values():
            assert len(funded) == paths.stress_paths
    if result.estate is not None and result.yearly:
        last = result.yearly[-1]
        held = last.taxable_balance + last.tax_deferred_balance
        held += last.roth_balance + last.hsa_balance
        assert result.estate.before_heirs_tax == round(held, 2)
        assert result.estate.after_heirs_tax <= result.estate.before_heirs_tax
    for year in result.yearly:
        if year.funded and year.funded_within_tolerance is not None:
            assert year.funded_within_tolerance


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
