"""G1 to G3 over gurobipy, on the toy conversion model. Skipped without gurobipy.

Run it with ``uv run --group gurobi pytest tests/counterfactual/test_gurobi_engine.py``
(``uv sync --group gurobi`` alone would remove the other groups, Owl among them). The
model is small enough for the size-limited license that ships with gurobipy.
"""

import pytest

gp = pytest.importorskip("gurobipy")
from gurobipy import GRB  # noqa: E402

from analyst_agent.counterfactual import Carry, StrategyForm  # noqa: E402
from analyst_agent.counterfactual.gurobi_engine import AssumptionEffect, GurobiOptimizer  # noqa: E402
from analyst_agent.counterfactual.toy import BALANCE, TIERS, ToyOptimizer, conversion, toy_library  # noqa: E402


class ConversionBuilder:
    """The toy conversion decision as a Gurobi model."""

    version = "toy-conversion-0.1"
    sense = "max"
    unfunded_penalty = 10.0

    def __init__(self, with_sos: bool = False) -> None:
        self.with_sos = with_sos

    def build(self, assumptions):
        rate = assumptions["later_tax_rate"]
        model = gp.Model("conversion")
        model.Params.OutputFlag = 0
        tiers = [
            model.addVar(lb=0.0, ub=room, name=f"tier_{i}") for i, (room, _) in enumerate(TIERS)
        ]
        total = model.addVar(lb=0.0, name="conversion")
        unfunded = model.addVar(lb=0.0, name="unfunded")
        model.addConstr(gp.quicksum(tiers) + unfunded == total, name="conversion_is_funded")
        if self.with_sos:
            # Two idle variables in an SOS1 set: enough to make Gurobi treat it as a MIP.
            idle = [model.addVar(lb=0.0, ub=1.0, name=f"idle_{i}") for i in range(2)]
            model.addSOS(GRB.SOS_TYPE1, idle)
        model.setObjective(
            gp.quicksum((rate - TIERS[i][1]) * var for i, var in enumerate(tiers))
            + BALANCE * (1 - rate)
            - self.unfunded_penalty * unfunded,
            GRB.MAXIMIZE,
        )
        model.update()
        return model

    def decision_vars(self, model):
        return {"conversion": [model.getVarByName("conversion")]}

    def unfunded_vars(self, model):
        return [model.getVarByName("unfunded")]

    def assumption_effects(self, model):
        tiers = [model.getVarByName(f"tier_{i}") for i in range(len(TIERS))]
        return {
            "later_tax_rate": AssumptionEffect(
                objective=[(var, 1.0) for var in tiers], objective_constant=-BALANCE
            )
        }


@pytest.mark.parametrize("with_sos", [False, True])
def test_gurobi_matches_the_closed_form(with_sos):
    library = toy_library()
    engine, toy = GurobiOptimizer(ConversionBuilder(with_sos)), ToyOptimizer()
    for scenario_id in ("base", "lower_later_rate", "higher_later_rate"):
        scenario = library.resolve(scenario_id)
        solved, expected = engine.resolve_under(scenario), toy.resolve_under(scenario)
        assert solved.objective_value == pytest.approx(expected.objective_value)
        assert solved.strategy.decisions["conversion"][0] == pytest.approx(
            expected.strategy.decisions["conversion"][0]
        )
        assert solved.gap == pytest.approx(0.0, abs=1e-9)
        (row,) = engine.sensitivities(scenario)
        assert row.marginal_value == pytest.approx(toy.sensitivities(scenario)[0].marginal_value)


def test_fixed_evaluation_matches_and_measures_unfunded():
    library = toy_library()
    engine, toy = GurobiOptimizer(ConversionBuilder()), ToyOptimizer()
    schedule = Carry(StrategyForm.SCHEDULE)
    for amount in (0.0, 150_000.0, 500_000.0, 600_000.0):
        for scenario_id in ("base", "higher_later_rate"):
            scenario = library.resolve(scenario_id)
            strategy = conversion(amount, "x")
            got = engine.evaluate_fixed(strategy, scenario, schedule)
            want = toy.evaluate_fixed(strategy, scenario, schedule)
            # G2 reports the penalized objective, the same basis as G1, so an optimum
            # evaluated in its own scenario gives the optimum back. The toy does not
            # penalize, so the penalty on its unfunded dollars is added here.
            penalty = ConversionBuilder.unfunded_penalty * want.unfunded
            assert got.objective_value == pytest.approx(want.objective_value - penalty)
            assert got.unfunded == pytest.approx(want.unfunded)


def test_an_optimum_evaluated_in_its_own_scenario_has_no_regret():
    # Experiment X2 on Gurobi: G1 and G2 on the same basis.
    library = toy_library()
    engine = GurobiOptimizer(ConversionBuilder(with_sos=True))
    for scenario_id in ("base", "lower_later_rate", "higher_later_rate"):
        scenario = library.resolve(scenario_id)
        optimum = engine.resolve_under(scenario)
        own = engine.evaluate_fixed(optimum.strategy, scenario, Carry(StrategyForm.SCHEDULE))
        assert own.objective_value == pytest.approx(optimum.objective_value)


def test_a_strategy_carried_as_a_rule_is_refused():
    # Only a simulator carries a strategy as a rule; this optimizer fixes decisions by year.
    engine = GurobiOptimizer(ConversionBuilder())
    scenario = toy_library().resolve("base")
    with pytest.raises(ValueError, match="cannot carry a rule"):
        engine.evaluate_fixed(conversion(100_000.0, "x"), scenario, Carry(StrategyForm.RULE))
