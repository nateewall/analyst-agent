"""C1. The counterfactual card. Covers experiment Z2: the three runs add up."""

import pytest

from counterfactual import counterfactual_card, regret_matrix
from counterfactual.toy import toy_workbench


@pytest.fixture(scope="module")
def bench():
    return toy_workbench(paths=1_000)


def test_damage_plus_recovered_is_the_total_change(bench):
    card = counterfactual_card(bench, "higher_later_rate")
    for row in (card.optimizer, *card.simulated):
        assert row.damage + row.recovered == pytest.approx(row.adapted - row.base)


def test_card_matches_the_worked_example(bench):
    card = counterfactual_card(bench, "higher_later_rate")
    assert card.hypothetical
    assert card.carry == "commit_and_recourse:1"
    assert card.optimizer.base == pytest.approx(391_500)
    assert card.optimizer.exposed == pytest.approx(367_000)
    assert card.optimizer.adapted == pytest.approx(376_000)
    assert card.regret == pytest.approx(9_000) and not card.regret_within_gap
    assert card.first_year_change == {"conversion": 150_000.0}
    assert len(card.run_ids) == 6


def test_regret_on_the_card_is_the_matrix_cell(bench):
    card = counterfactual_card(bench, "lower_later_rate")
    layer = regret_matrix(bench, ("base", "lower_later_rate")).optimizer
    assert card.regret == pytest.approx(layer.values[0, 1])


def test_adapting_helps_on_the_same_draws(bench):
    card = counterfactual_card(bench, "higher_later_rate")
    comparison = card.success_comparison
    assert comparison.only_a > comparison.only_b
    success = next(r for r in card.simulated if r.name == "probability_of_success")
    assert success.damage < 0 < success.recovered
    assert comparison.mean_difference == pytest.approx(success.recovered)


def test_a_simulator_only_scenario_has_damage_and_nothing_to_recover(bench):
    # Lower returns do not move the toy optimum, so re-planning recovers nothing.
    card = counterfactual_card(bench, "lower_returns")
    assert card.regret == 0.0 and card.regret_within_gap
    success = next(r for r in card.simulated if r.name == "probability_of_success")
    assert success.damage < 0
    assert success.recovered == 0.0


def test_the_draw_mode_can_be_the_scenario(bench):
    card = counterfactual_card(bench, "resampled_history")
    success = next(r for r in card.simulated if r.name == "probability_of_success")
    assert success.exposed != success.base
    assert card.regret == 0.0


def test_a_second_card_reuses_every_run(bench):
    counterfactual_card(bench, "higher_later_rate")
    before = bench.store.misses
    counterfactual_card(bench, "higher_later_rate")
    assert bench.store.misses == before
