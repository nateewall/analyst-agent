"""C2. The regret matrix. Covers experiment X5 and the playbook's worked example."""

import numpy as np
import pytest

from analyst_agent.counterfactual import (
    Assumption,
    Change,
    FixedEvaluation,
    MatrixTooLarge,
    RegretInvariantError,
    Scenario,
    ScenarioError,
    ScenarioLibrary,
    SolveFailed,
    SolveResult,
    Workbench,
    optimizer_regret,
    regret_matrix,
)
from analyst_agent.counterfactual.toy import ToyOptimizer, conversion, toy_workbench
from analyst_agent.placeholders import LEVEL_METRICS

SCENARIOS = ("base", "lower_later_rate", "higher_later_rate")
EXTRA = (
    conversion(0.0, "No conversion", "current"),
    conversion(500_000.0, "Convert everything"),
)


@pytest.fixture(scope="module")
def report():
    return regret_matrix(toy_workbench(paths=1_000), SCENARIOS, EXTRA)


def test_worked_example_matches_the_playbook(report):
    # Columns: later rate 23% (base), 15%, 30%. Regret in dollars.
    expected = {
        "Recommended": (0, 7_000, 9_000),
        "Best under lower_later_rate": (1_000, 0, 17_000),
        "Best under higher_later_rate": (1_500, 20_500, 0),
        "No conversion": (6_500, 1_500, 26_000),
        "Convert everything": (19_500, 54_500, 4_000),
    }
    layer = report.optimizer
    assert layer.rows == tuple(expected)
    assert layer.columns == SCENARIOS
    assert np.allclose(layer.values, np.array(list(expected.values())))
    assert np.allclose(layer.max_regret, [9_000, 17_000, 20_500, 26_000, 54_500])
    assert layer.lowest_max_regret() == "Recommended"
    assert layer.expected_regret is None


def test_optimizer_layer_invariants(report):
    # Experiment X5: no negative cell, and zero for an optimum in its own column.
    layer = report.optimizer
    assert (layer.values >= 0).all()
    assert layer.values[0, 0] == layer.values[1, 1] == layer.values[2, 2] == 0
    assert (layer.values.min(axis=0) == 0).all()


def test_adding_a_row_changes_no_other_cell(report):
    bigger = regret_matrix(
        toy_workbench(paths=1_000), SCENARIOS, (*EXTRA, conversion(200_000.0, "Another"))
    )
    assert np.allclose(bigger.optimizer.values[:5], report.optimizer.values)
    assert bigger.optimizer.rows[:5] == report.optimizer.rows


def test_equal_strategies_are_listed_once():
    # Lower returns do not move the toy optimum, so it adds no row.
    report = regret_matrix(toy_workbench(paths=200), ("base", "lower_returns"))
    assert report.optimizer.rows == ("Recommended",)
    assert np.allclose(report.optimizer.values, 0)


def test_simulated_layer_uses_the_best_strategy_tested(report):
    # Level metrics only: the stress metrics would duplicate library scenarios.
    assert tuple(report.simulated) == LEVEL_METRICS
    for layer in report.simulated.values():
        assert layer.carry == "schedule"
        assert layer.reference == "best strategy tested"
        assert (layer.values >= 0).all()
        assert (layer.values.min(axis=0) == 0).all()
        assert all("is not the best simulated strategy" in flag for flag in layer.flags)


def test_every_cell_traces_to_a_run(report):
    assert len(report.run_ids) == len(set(report.run_ids))
    # 3 solves, 15 fixed evaluations, 15 simulations.
    assert len(report.run_ids) == 33
    assert report.optimizer.carry == "commit_and_recourse:1"


def test_a_cell_that_beats_the_optimum_stops_the_tool():
    class Broken(ToyOptimizer):
        def _best(self, later_rate):
            return 0.0  # claims no conversion is optimal

    bench = toy_workbench(paths=200)
    bench = Workbench(Broken(), bench.simulator, bench.library, bench.bank, bench.store)
    with pytest.raises(RegretInvariantError):
        regret_matrix(bench, SCENARIOS, (conversion(150_000.0, "Better"),))


def test_a_heuristic_optimizer_beaten_by_a_strategy_is_flagged_not_stopped():
    class Heuristic(ToyOptimizer):
        exact = False

        def _best(self, later_rate):
            return 0.0  # its "optimum" converts nothing

    bench = toy_workbench(paths=200)
    bench = Workbench(Heuristic(), bench.simulator, bench.library, bench.bank, bench.store)
    better = conversion(150_000.0, "Better")
    report = regret_matrix(bench, SCENARIOS, (better,))
    layer = report.optimizer
    assert (layer.values >= 0).all()
    assert layer.reference == "scenario optimum"  # never re-based on a row
    assert layer.flags and all("not exact" in flag for flag in layer.flags)
    # Zero, outside the gap, wherever it beat the optimum; ordinary regret elsewhere.
    beaten = [
        j for j, c in enumerate(SCENARIOS) if any(f"{c!r}, 'Better'" in f for f in layer.flags)
    ]
    assert beaten and all(layer.values[layer.rows.index("Better"), j] == 0 for j in beaten)
    # A cell depends only on its own two runs: fewer columns change no shared cell.
    fewer = regret_matrix(bench, SCENARIOS[:2], (better,)).optimizer
    shared = [layer.rows.index(label) for label in fewer.rows]
    assert np.array_equal(layer.values[shared, :2], fewer.values)


def test_a_cell_that_cannot_be_evaluated_stops_the_tool():
    class Stuck(ToyOptimizer):
        def evaluate_fixed(self, strategy, scenario, carry):
            result = super().evaluate_fixed(strategy, scenario, carry)
            changed = {"feasible": False, "objective_value": float("nan")}
            return type(result)(**{**result.__dict__, **changed})

    bench = toy_workbench(paths=200)
    bench = Workbench(Stuck(), bench.simulator, bench.library, bench.bank, bench.store)
    with pytest.raises(SolveFailed):
        regret_matrix(bench, SCENARIOS)


def test_cells_inside_the_solver_gap_are_reported_as_zero():
    class Loose(ToyOptimizer):
        def resolve_under(self, scenario):
            result = super().resolve_under(scenario)
            return type(result)(**{**result.__dict__, "gap": 5e-3})

    bench = toy_workbench(paths=200)
    bench = Workbench(Loose(), bench.simulator, bench.library, bench.bank, bench.store)
    values = regret_matrix(bench, SCENARIOS).optimizer.values
    # 1,000 and 1,500 are inside a 0.5% gap on about 390,000; 7,000 and more are not.
    assert values[1, 0] == values[2, 0] == 0
    assert values[0, 1] == pytest.approx(7_000)


def test_each_gap_is_read_against_its_own_objective():
    # A $100 floor is a large relative gap on a small objective (the Owl adapter
    # reports max(0.1%, $100 / value) on a bequest). Scaled by a much larger optimum it
    # would hide real regret.
    optimum = SolveResult("base", conversion(0.0, "Optimum"), 20_000.0, "optimal", 0.005)
    near_zero = FixedEvaluation("base", 50.0, 0.0, True, 100 / 50)
    assert optimizer_regret(optimum, near_zero, "max", label="x", scenario_id="base") == (
        pytest.approx(19_950.0),
        False,
    )
    # Inside the two gaps together ($100 on the optimum, $100 on the cell): zero.
    close = FixedEvaluation("base", 19_850.0, 0.0, True, 100 / 19_850)
    assert optimizer_regret(optimum, close, "max", label="x", scenario_id="base") == (0.0, True)
    # Both values are uncertain, so a cell above the optimum by less than the two gaps
    # together is not a violation.
    above = FixedEvaluation("base", 20_150.0, 0.0, True, 100 / 20_150)
    assert optimizer_regret(optimum, above, "max", label="x", scenario_id="base") == (0.0, True)


def test_matrix_size_is_capped():
    with pytest.raises(MatrixTooLarge):
        regret_matrix(toy_workbench(paths=200), SCENARIOS, EXTRA, max_cells=10)


def test_expected_regret_needs_probabilities():
    library = ScenarioLibrary(
        "p0",
        [
            Assumption("later_tax_rate", 0.23, "objective_bound_rhs", "law"),
            Assumption("expected_return", 0.05, "coefficient", "cma"),
            Assumption("volatility", 0.12, None, "cma"),
            Assumption("spending", 20_000.0, "objective_bound_rhs", "client"),
        ],
        [
            Scenario("low", "p0", "15%", (Change("later_tax_rate", 0.15),), probability=0.25),
            Scenario("high", "p0", "30%", (Change("later_tax_rate", 0.30),), probability=0.25),
        ],
        base_probability=0.5,
    )
    bench = toy_workbench(paths=200)
    bench = Workbench(bench.optimizer, bench.simulator, library, bench.bank, bench.store)
    layer = regret_matrix(bench, ("base", "low", "high")).optimizer
    # Recommended: 0, 7,000 and 9,000 at weights 0.5, 0.25 and 0.25.
    assert layer.expected_regret[0] == pytest.approx(4_000)


def _probability_bench():
    library = ScenarioLibrary(
        "p0",
        [
            Assumption("later_tax_rate", 0.23, "objective_bound_rhs", "law"),
            Assumption("expected_return", 0.05, "coefficient", "cma"),
            Assumption("volatility", 0.12, None, "cma"),
            Assumption("spending", 20_000.0, "objective_bound_rhs", "client"),
        ],
        [
            Scenario("low", "p0", "15%", (Change("later_tax_rate", 0.15),), probability=0.25),
            Scenario("high", "p0", "30%", (Change("later_tax_rate", 0.30),), probability=0.25),
        ],
        base_probability=0.5,
    )
    bench = toy_workbench(paths=200)
    return Workbench(bench.optimizer, bench.simulator, library, bench.bank, bench.store)


def test_a_subset_of_a_weighted_library_reports_maximum_regret_only():
    report = regret_matrix(_probability_bench(), ("base", "high"))
    assert report.optimizer.expected_regret is None
    assert any("do not sum to one" in flag for flag in report.flags)


def test_a_column_listed_twice_or_unknown_fails_before_any_solve():
    bench = toy_workbench(paths=200)
    with pytest.raises(ScenarioError, match="listed twice"):
        regret_matrix(bench, ("base", "base"))
    with pytest.raises(ScenarioError, match="not in the library"):
        regret_matrix(bench, ("base", "nowhere"))
    assert bench.store.misses == 0


def test_the_cap_is_checked_before_any_solve():
    bench = toy_workbench(paths=200)
    with pytest.raises(MatrixTooLarge):
        regret_matrix(bench, SCENARIOS, EXTRA, max_cells=10)
    assert bench.store.misses == 0


def test_the_run_recommendation_leads_the_rows():
    nothing = conversion(0.0, "Run's strategy", "recommended")
    report = regret_matrix(toy_workbench(paths=200), SCENARIOS, recommended=nothing)
    assert report.optimizer.rows[0] == "Run's strategy"
    assert np.allclose(report.optimizer.values[0], (6_500, 1_500, 26_000))
