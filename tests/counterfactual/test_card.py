"""C1. The counterfactual card. Covers experiment Z2: the three runs add up."""

import pytest

from analyst_agent.counterfactual import (
    RegretInvariantError,
    Workbench,
    counterfactual_card,
    regret_matrix,
)
from analyst_agent.counterfactual.toy import ToyOptimizer, conversion, toy_workbench
from analyst_agent.placeholders import LEVEL_METRICS


@pytest.fixture(scope="module")
def bench():
    return toy_workbench(paths=1_000)


def _sign(row):
    return 1.0 if row.better == "higher" else -1.0


def test_damage_plus_recovered_is_the_total_change(bench):
    # Z2, oriented: harm plus gain is the total change in the measure's good direction.
    card = counterfactual_card(bench, "higher_later_rate")
    for row in (card.optimizer, *card.simulated):
        total = _sign(row) * (row.adapted - row.recommended)
        assert row.recovered - row.damage == pytest.approx(total)


def test_card_matches_the_worked_example(bench):
    card = counterfactual_card(bench, "higher_later_rate")
    assert card.hypothetical
    assert card.optimizer_carry == "commit_and_recourse:1"
    # The toy simulator spends the full schedule: its rows say so.
    assert card.simulated_carry == "schedule"
    assert card.optimizer.recommended == pytest.approx(391_500)
    assert card.optimizer.exposed == pytest.approx(367_000)
    assert card.optimizer.adapted == pytest.approx(376_000)
    assert card.optimizer.damage == pytest.approx(24_500)
    assert card.optimizer.recovered == card.regret == pytest.approx(9_000)
    assert not card.regret_within_gap
    assert card.first_year_change == {"conversion": 150_000.0}
    assert len(card.run_ids) == 6


def test_the_card_reports_level_metrics_only(bench):
    card = counterfactual_card(bench, "higher_later_rate")
    assert tuple(row.name for row in card.simulated) == LEVEL_METRICS


def test_regret_on_the_card_is_the_matrix_cell(bench):
    card = counterfactual_card(bench, "lower_later_rate")
    layer = regret_matrix(bench, ("base", "lower_later_rate")).optimizer
    assert card.regret == pytest.approx(layer.values[0, 1])


def test_adapting_helps_on_the_same_draws(bench):
    card = counterfactual_card(bench, "higher_later_rate")
    comparison = card.success_comparison
    assert comparison.only_a > comparison.only_b
    success = next(r for r in card.simulated if r.name == "probability_of_success")
    assert success.damage > 0 < success.recovered
    assert comparison.mean_difference == pytest.approx(success.recovered)


def test_damage_is_harm_for_a_lower_is_better_metric(bench):
    card = counterfactual_card(bench, "higher_later_rate")
    severity = next(r for r in card.simulated if r.name == "shortfall_severity")
    assert severity.better == "lower"
    # A rise in a lower-is-better metric is harm: damage takes its sign.
    assert severity.damage == pytest.approx(severity.exposed - severity.recommended)
    assert severity.recovered == pytest.approx(severity.exposed - severity.adapted)


def test_a_simulator_only_scenario_has_damage_and_nothing_to_recover(bench):
    # Lower returns do not move the toy optimum, so re-planning recovers nothing.
    card = counterfactual_card(bench, "lower_returns")
    assert card.regret == 0.0 and card.regret_within_gap
    success = next(r for r in card.simulated if r.name == "probability_of_success")
    assert success.damage > 0
    assert success.recovered == 0.0


def test_the_draw_mode_can_be_the_scenario(bench):
    card = counterfactual_card(bench, "resampled_history")
    success = next(r for r in card.simulated if r.name == "probability_of_success")
    assert success.exposed != success.recommended
    assert card.regret == 0.0


def test_a_second_card_reuses_every_run(bench):
    counterfactual_card(bench, "higher_later_rate")
    before = bench.store.misses
    counterfactual_card(bench, "higher_later_rate")
    assert bench.store.misses == before


def test_the_card_explains_the_strategy_it_is_given(bench):
    # The run's own strategy, not the card's re-solve: here, converting nothing.
    nothing = conversion(0.0, "Run's strategy", "recommended")
    card = counterfactual_card(bench, "higher_later_rate", recommended=nothing)
    assert card.optimizer.recommended == pytest.approx(385_000)  # 500k at 23%
    assert card.regret == pytest.approx(26_000)  # the matrix cell for no conversion
    assert card.first_year_change == {"conversion": 300_000.0}


def test_a_heuristic_optimizer_is_flagged_not_stopped():
    # An optimizer that is not exact (Owl's loop) can be beaten by a strategy it did not
    # find. The regret is then zero, not inside the gap, and the card says so.
    class Heuristic(ToyOptimizer):
        exact = False

        def resolve_under(self, scenario):
            result = super().resolve_under(scenario)
            if scenario.scenario_id != "higher_later_rate":
                return result
            return type(result)(**{**result.__dict__, "objective_value": 350_000.0})

    bench = toy_workbench(paths=200)
    bench = Workbench(Heuristic(), bench.simulator, bench.library, bench.bank, bench.store)
    card = counterfactual_card(bench, "higher_later_rate")
    assert card.regret == 0.0 and not card.regret_within_gap
    assert len(card.flags) == 1 and "not exact" in card.flags[0]
    # The same cell in the matrix, with other rows and columns around it, agrees.
    report = regret_matrix(bench, ("base", "higher_later_rate", "lower_later_rate"))
    row = report.optimizer.rows.index("Recommended")
    assert report.optimizer.values[row, 1] == card.regret


def test_a_beaten_cell_is_flagged_once_on_the_base_card():
    # The base card checks the recommendation against the base optimum twice (as the
    # recommended run and as the exposed run); the flag is given once, as in the matrix.
    class Heuristic(ToyOptimizer):
        exact = False

        def _best(self, later_rate):
            return 0.0  # its "optimum" converts nothing

    bench = toy_workbench(paths=200)
    bench = Workbench(Heuristic(), bench.simulator, bench.library, bench.bank, bench.store)
    better = conversion(150_000.0, "Better", "recommended")
    flags = counterfactual_card(bench, "base", recommended=better).flags
    assert len(flags) == 1 and "'base', 'Better'" in flags[0]


def test_the_card_stops_where_the_matrix_stops():
    class BrokenHigh(ToyOptimizer):
        def resolve_under(self, scenario):
            result = super().resolve_under(scenario)
            if scenario.scenario_id != "higher_later_rate":
                return result
            return type(result)(**{**result.__dict__, "objective_value": 350_000.0})

    bench = toy_workbench(paths=200)
    bench = Workbench(BrokenHigh(), bench.simulator, bench.library, bench.bank, bench.store)
    with pytest.raises(RegretInvariantError):
        counterfactual_card(bench, "higher_later_rate")
